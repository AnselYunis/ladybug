# 文件：src/ladybug/infer/cli.py
# 作用：预测的命令行。uv run ladybug predict …（等价于 uv run python -m ladybug.infer …）
#
#   uv run ladybug predict --source data/raw/Dataset/Calvia quatuordecimguttata --show    单张图，弹窗显示
#   uv run ladybug predict --source data/raw/Dataset --stride 10        文件夹，每 10 张取 1 张
#   uv run ladybug predict --source D:/videos/field.mp4 --show          视频
#   uv run ladybug predict --source 0 --show                            0 号摄像头（q 或 Esc 退出）
#   uv run ladybug predict --source 0 --camera-backend msmf --camera-fps 60 --show   摄像头调后端与帧率
#   可选：--ckpt runs/train/<编号>/best.pt（不写用最近一次的）  --save-images  --threaded
#
# 产物（runs/predict/<运行编号>/）：predictions.csv  perf.csv  summary.yaml  images/（--save-images 时）

import argparse
import sys
from pathlib import Path

from ladybug.common.recorder import CSVRecorder
from ladybug.common.run_dir import start_run
from ladybug.common.yaml_io import dump_yaml
from ladybug.data.config import get_dataset
from ladybug.frame_source import CAMERA_BACKENDS, CAMERA_CODECS, CameraConfig
from ladybug.infer.loop import predict_source
from ladybug.infer.predictor import Predictor
from ladybug.infer.truth import TruthLookup
from ladybug.model_io import find_latest_checkpoint, read_checkpoint
from ladybug.train.dataset import load_training_data
from ladybug.train.env import describe_device, pick_device

__all__ = ["main"]


def _build_source(
    source: str, *, backend: str | None, fps: int | None, codec: str | None, width: int | None, height: int | None
) -> str | CameraConfig:
    """把 --source 和 5 个 --camera-* 参数变成交给 create_frame_source 的东西。

    纯数字（和 frame_source 里 camera.py 的字符串规则一致：isascii() and isdigit()）
    → CameraConfig，只带上显式设置（非 None）的字段；其余输入原样返回字符串。
    """
    if source.isascii() and source.isdigit():
        overrides = {
            k: v
            for k, v in {"backend": backend, "fps": fps, "codec": codec, "width": width, "height": height}.items()
            if v is not None
        }
        return CameraConfig(camera_id=int(source), **overrides)
    return source


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="ladybug predict", description="用训练好的模型做预测")
    p.add_argument("--source", required=True, help="图片 / 文件夹 / 视频路径，或摄像头编号如 0")
    p.add_argument("--ckpt", default=None, help="best.pt 路径；不写就用最近一次训练的")
    p.add_argument("--device", default="auto")
    p.add_argument("--stride", type=int, default=1, help="每隔几帧取一帧（摄像头不支持）")
    p.add_argument("--show", action="store_true", help="弹窗显示结果")
    p.add_argument("--save-images", action="store_true", help="把画好结果的图存下来")
    p.add_argument("--threaded", action="store_true", help="后台线程读帧（摄像头、网络流推荐）")
    p.add_argument(
        "--camera-backend",
        default=None,
        choices=CAMERA_BACKENDS,
        help="摄像头后端（auto/msmf/dshow/v4l2）；只对摄像头生效",
    )
    p.add_argument("--camera-fps", type=int, default=None, help="摄像头帧率；只对摄像头生效")
    p.add_argument("--camera-codec", default=None, choices=CAMERA_CODECS, help="摄像头编码；要高帧率用 MJPG")
    p.add_argument("--camera-width", type=int, default=None, help="摄像头分辨率宽；只对摄像头生效")
    p.add_argument("--camera-height", type=int, default=None, help="摄像头分辨率高；只对摄像头生效")
    args = p.parse_args(argv)

    try:
        source = _build_source(
            args.source,
            backend=args.camera_backend,
            fps=args.camera_fps,
            codec=args.camera_codec,
            width=args.camera_width,
            height=args.camera_height,
        )
    except ValueError as e:
        p.error(str(e))  # argparse 干净退出（exit code 2），不建 run 目录

    ckpt_path = Path(args.ckpt) if args.ckpt else find_latest_checkpoint()
    ckpt = read_checkpoint(ckpt_path)
    run, logger = start_run("predict", model=ckpt["model_name"], dataset=ckpt["data"]["dataset"])
    if not isinstance(source, CameraConfig) and any(
        v is not None
        for v in (args.camera_backend, args.camera_fps, args.camera_codec, args.camera_width, args.camera_height)
    ):
        logger.warning("--camera-* 只对摄像头生效，已忽略")
    logger.info(f"输入源: {args.source} | 模型包 {ckpt['meta']['train_run']}")
    try:
        device = pick_device(args.device)
        logger.info(f"设备 {describe_device(device)}")
        lookup = _lookup(ckpt, args.source, logger)
        result = predict_source(
            source,
            Predictor(ckpt, device),
            run.dir,
            lookup=lookup,
            stride=args.stride,
            threaded=args.threaded,
            show=args.show,
            save_images=args.save_images,
        )
    except Exception:
        logger.exception("预测失败")
        raise
    CSVRecorder(run.file("perf.csv")).extend(result["perf"])
    logger.info(f"共处理 {result['frames']} 帧，各类数量：{result['counts']}")
    for split, (right, total) in result["checked"].items():
        logger.info(f"按快照核对 · {split}：{right}/{total} 正确（{right / total:.2%}）")
    dump_yaml(
        run.file("summary.yaml"),
        {"source": args.source, "model": ckpt["model_name"], "train_run": ckpt["meta"]["train_run"], **result},
    )
    return 0


def _lookup(ckpt: dict, source: str, logger):
    """能查到快照就顺手核对；查不到（产物过期、换了数据……）也不影响预测本身。"""
    try:
        data = load_training_data(get_dataset(ckpt["data"]["dataset"]))
    except Exception as e:
        logger.info(f"不核对真实类别：{e}")
        return None
    return TruthLookup(data.snapshot, source)


if __name__ == "__main__":
    sys.exit(main())
