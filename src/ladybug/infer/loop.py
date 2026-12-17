# 文件：src/ladybug/infer/loop.py
# 作用：预测的主循环。输入从哪来（单张图 / 文件夹 / 视频 / 摄像头）统统交给 frame_source，这里只写一个循环：
#       读帧 → 预处理 → 推理 → 记一行 →（可选）画图、弹窗、存图。每一段都计时。

import logging
from collections import Counter
from collections.abc import Callable
from pathlib import Path
from typing import Any

import cv2

from ladybug.common.perf import FPSMeter, StageTimer
from ladybug.common.recorder import CSVRecorder
from ladybug.frame_source import SourceConfig, SourceType, create_frame_source
from ladybug.infer.draw import draw_result, save_image
from ladybug.infer.predictor import Predictor

__all__ = ["predict_source"]

logger = logging.getLogger(__name__)
WINDOW = "ladybug predict"


def predict_source(
    source: str | SourceConfig,
    predictor: Predictor,
    out: Path,
    *,
    lookup: Callable | None = None,
    stride: int = 1,
    threaded: bool = False,
    show: bool = False,
    save_images: bool = False,
) -> dict[str, Any]:
    rows, perf, fps, counts = CSVRecorder(out / "predictions.csv"), StageTimer(), FPSMeter(), Counter()
    checked: dict[str, list[int]] = {}  # 所属的份 → [对了几张, 一共几张]（只统计查得到真实类别的）
    with create_frame_source(
        source,
        stride=stride,
        threaded=threaded,
    ) as frames_in:
        wait_ms = 0 if frames_in.get_source_type() == SourceType.IMAGE else 1  # 单张图等按键，其余连续播放
        frames = iter(frames_in)
        while True:
            with perf.stage("读帧"):
                frame = next(frames, None)
            if frame is None:
                break
            with perf.stage("预处理"):
                x = predictor.preprocess(frame.image)
            with perf.stage("推理"):
                result = predictor.decode(predictor.infer(x))
            fps.tick()
            counts[result["code"]] += 1
            name = frame.info.filename or ""  # 摄像头、网络流没有文件名
            truth = lookup(name) if lookup else None
            rows.append(
                {
                    "source": frame.info.source,
                    "filename": name,
                    "frame_index": frame.info.frame_index,
                    "pred": result["code"],
                    "name": result["name"],
                    "prob": round(result["prob"], 4),
                    "true": truth[0] if truth else "",
                    "split": truth[1] if truth else "",
                }
            )
            if truth:
                tally = checked.setdefault(truth[1], [0, 0])
                tally[0] += int(truth[0] == result["code"])
                tally[1] += 1
            if frame.info.total_frames == 1:
                logger.info(f"{name}: {result['code']}（{result['name']}）概率 {result['prob']:.4f}")
            if (show or save_images) and _show(frame, result, fps.fps, out, show, save_images, wait_ms, perf):
                break
    if show:
        cv2.destroyAllWindows()
    perf.log_table(logger, "推理分段耗时")
    return {
        "frames": sum(counts.values()),
        "counts": dict(counts),
        "checked": checked,
        "fps": round(fps.fps, 1),
        "perf": perf.summary(),
    }


def _show(frame, result, fps, out, show, save_images, wait_ms, perf) -> bool:
    """画图、存图、弹窗。返回 True 表示用户按了 q / Esc 要退出。"""
    with perf.stage("画图"):
        shown = draw_result(frame.image.copy(), result, fps)  # frame_source 零拷贝交出图片，先复制再画
    if save_images:
        stem = Path(frame.info.filename).stem if frame.info.filename else "frame"
        save_image(out / "images" / f"{frame.info.frame_index:06d}_{stem}.jpg", shown)
    if show:
        cv2.imshow(WINDOW, shown)
        return (cv2.waitKey(wait_ms) & 0xFF) in (ord("q"), 27)
    return False
