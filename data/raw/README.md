# Coccinellidae Species Image Dataset: 10 Species with Three Image Types

## 1. Dataset Overview

The **Coccinellidae Species Image Dataset** is an image dataset containing 2,500 original images representing 10 species of the family Coccinellidae (ladybird beetles).

The dataset was collaboratively collected and organized to support research and experimentation in computer vision, deep learning, and image classification.

Each species is represented by three image types:

- **Close-up:** Images showing specimens at relatively close range.
- **Far:** Images showing specimens from a greater distance.
- **Sketch:** Sketch-style images of the specimens.

The dataset contains original collected images and does not include the augmented images generated during the associated research experiments.

## 2. Dataset Creators

This dataset was collaboratively collected and prepared by:

1. **Riolan Pratama**
2. **David Thimotius Rarung**

Both contributors participated in the collection and preparation of the dataset.

## 3. Data Source and License Information

The images were collected from [iNaturalist](https://www.inaturalist.org/).

During the data collection process, the CC0 photo license filter was selected to retrieve photographs designated as CC0 (Creative Commons Zero).

CC0 is a public domain dedication that allows materials to be freely used and redistributed to the extent permitted by applicable law.

Source platform: https://www.inaturalist.org/

Users are encouraged to acknowledge iNaturalist and the original image contributors when using this dataset.

## 4. Dataset Statistics

The dataset consists of 10 species, with 250 images per species.

| Image Type | Images per Species | Total Images |
| ---------- | -----------------: | -----------: |
| Close-up   |                100 |        1,000 |
| Far        |                100 |        1,000 |
| Sketch     |                 50 |          500 |
| **Total**  |            **250** |    **2,500** |

### Species Distribution

| No. | Species Name                       |  Close-up |       Far |  Sketch |     Total |
| --: | ---------------------------------- | --------: | --------: | ------: | --------: |
|   1 | Calvia quatuordecimguttata         |       100 |       100 |      50 |       250 |
|   2 | Cheilomenes sexmaculata            |       100 |       100 |      50 |       250 |
|   3 | Coccinella septempunctata          |       100 |       100 |      50 |       250 |
|   4 | Coccinella transversalis           |       100 |       100 |      50 |       250 |
|   5 | Exochomus quadripustulatus         |       100 |       100 |      50 |       250 |
|   6 | Henosepilachna vigintioctopunctata |       100 |       100 |      50 |       250 |
|   7 | Hippodamia variegata               |       100 |       100 |      50 |       250 |
|   8 | Propylea quatuordecimpunctata      |       100 |       100 |      50 |       250 |
|   9 | Psyllobora vigintimaculata         |       100 |       100 |      50 |       250 |
|  10 | Tytthaspis sedecimpunctata         |       100 |       100 |      50 |       250 |
|     | **Total**                          | **1,000** | **1,000** | **500** | **2,500** |

## 5. Directory Structure

The dataset is organized by species, with three image-type subdirectories for each species.

```text
Coccinellidae-Species-Dataset/
│
├── README.md
├── metadata.csv
│
└── Dataset/
    ├── Calvia quatuordecimguttata/
    │   ├── Calvia quatuordecimguttata_Closeup/
    │   ├── Calvia quatuordecimguttata_Far/
    │   └── Calvia quatuordecimguttata_Sketch/
    │
    ├── Cheilomenes sexmaculata/
    │   ├── Cheilomenes sexmaculata_Closeup/
    │   ├── Cheilomenes sexmaculata_Far/
    │   └── Cheilomenes sexmaculata_Sketch/
    │
    └── ... (8 additional species)
```

Each species directory contains three subdirectories corresponding to the image types.

## 6. Metadata Description

The `metadata.csv` file provides information about each image in the dataset.

The metadata contains the following columns:

| Column        | Description                               |
| ------------- | ----------------------------------------- |
| filename      | Original image filename                   |
| relative_path | Relative path to the image file           |
| species       | Scientific name of the species            |
| image_type    | Image category (Close-up, Far, or Sketch) |

The metadata file can be used to identify, organize, and retrieve images based on their species and image types.

## 7. Potential Applications

This dataset may support research and experimentation in:

- Coccinellidae species image classification.
- Computer vision.
- Deep learning.
- Transfer learning.
- Image recognition.
- Comparative analysis of different image types.

## 8. Acknowledgments

The dataset creators acknowledge iNaturalist and the photographers who made their photographs available under the CC0 license.

## 9. Disclaimer

This dataset was independently collected and organized for research purposes.

The species labels and image categories reflect the dataset creators' collection and organization process. Users are encouraged to verify taxonomic information when using the dataset for further scientific research.
