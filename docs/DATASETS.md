# Private dataset catalog

The tailnet storage host holds research material under ~/VolleyAI-backups/artifacts/datasets. SSH to that host and run the following to see live progress.

    cd ~/VolleyAI-backups/artifacts/datasets
    python3 dataset-status.py
    cat activity*.log sportsmot/*.log

Archives remain separate from approved match recordings. Treat .part and .extracting paths as incomplete. Inspect inventory JSON for completed archives. The ZIP extractor checks CRC during extraction and rejects encrypted entries, links and parent paths. The SportsMOT extractor compares the entire TAR with the published SHA-256, selects sequences named in volleyball.txt and skips nonregular entries. Never execute third-party pickle files. Keep original attribution, licensing and privacy records. No dataset here is approved automatically for commercial use, cloud processing or model training.

## Retrieved and checked

| Path relative to storage root | Evidence and use | Source |
|---|---|---|
| rally/rally_dataset.extracted | 11,532 JPEGs, two directories, rally and non_rally. Publisher SHA-256 matched. Card declares Apache 2.0. Split by original match. | [GYdevy rally dataset](https://huggingface.co/datasets/GYdevy/volleyball_rally_no_rally/tree/25a955193a1d84ef1c52abb21da142533b833cfb) |
| ball/data.extracted | 548 images with matching YOLO label files | [Ball detection v1](https://www.kaggle.com/datasets/pythonistasamurai/volleyball-ball-object-detection-dataset) |
| players/data.extracted | 184 images with matching referee and two-team label files | [Player detection v1](https://www.kaggle.com/datasets/pythonistasamurai/volleyball-players-and-referee-object-detection) |
| court/data.extracted | 862 images with matching four-keypoint label files | [Court regression v1](https://www.kaggle.com/datasets/pythonistasamurai/volleyball-court-key-points-regression-dataset) |
| extension/ball.extracted | 4,832 text files including documentation. Credit Perez et al. | [Volleyball dataset update 4](https://github.com/mostafa-saad/deep-activity-rec#dataset) |
| extension/tracks.extracted | 4,831 text files including documentation. Credit Sendo and Ukita. | [Volleyball dataset update 3](https://github.com/mostafa-saad/deep-activity-rec#dataset) |
| scouting | PM06.dvw and example_data.dvw plus package license and checksums. Use for scouting parser tests. | [OpenVolley examples](https://github.com/openvolley/datavolley/tree/c796c349299f5aca24830078ee82867dd374fe8f/inst/extdata) |

For the three image sets the Kaggle metadata lists CC BY-SA 4.0 while the packaged Roboflow YAML lists CC BY 4.0. Resolve rights to underlying footage and annotations before reuse. Expect adjacent-frame leakage in image-level splits. Check label completeness manually.

## Large transfers

- [SportsMOT](https://huggingface.co/datasets/MCG-NJU/SportsMOT/tree/1b0b418ea611a8e934f1e773313e719e4fa1265e) is CC BY-NC 4.0. Keep it for noncommercial research only. The original train, val and test archives include multiple sports. Only volleyball sequences are unpacked. Evaluation footage may lack public ground truth.
- [Group activity recognition v1](https://www.kaggle.com/datasets/sherif31/group-activity-recognition-volleyball) is a mirror of the [Ibrahim et al. collection](https://github.com/mostafa-saad/deep-activity-rec). The uploader's CC0 designation does not establish permissions for underlying broadcast footage. Verify alignment with the extension files before joining IDs. The duplicate Kaggle mirror was skipped.

## Access gaps

- The [VNL-STES data link](https://hoangqnguyen.github.io/stes/) returned HTTP 403. Its event timestamps would be useful for spotting. Obtain access from the authors.
- The [SSDT-LSTM archive](https://zenodo.org/records/19483957) is stored under pose/data.zip. The published MD5 matched but the CSVs are encrypted. Obtain an authorized password from the publisher.
- The optional older Dlib tracks returned a Google Drive quota page and the Faster R-CNN outputs returned a scan warning. Neither response was accepted as data.

These downloads do not supply fully reviewed fixed-camera matches in VolleyAI's label schema. Do not treat unlabeled windows as background. Review dataset-specific splits, time bases, consent and event definitions before writing adapters. See TRAINING.md for the required schema.

## Completion audit, 2026-12-28

All ten expected archive inventories are present. The three SportsMOT splits have 15 training, 15 validation and 50 test volleyball sequences. The combined IDs exactly match the 80-entry publisher list. The activity ZIP passed extraction CRC checks and yielded 212,795 files.

Run python3 index-volleyball.py in the private dataset directory to regenerate activity/index.jsonl and activity/coverage.json. All 4,830 center frames across the eight group categories have matching image, ball, manual tracking, person detection and action detection paths. The combined archive supplied the detection files missing from the direct Drive download. Path coverage does not establish annotation correctness. No pickle was loaded. The VNL link still returns HTTP 403. The Zenodo archive still needs an authorized password.
