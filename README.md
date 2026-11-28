# ComfyUI-FootAnchoredPoseScale (3-Node Pose Tracker & Foot-Anchored Scaler)

A 3-node, AusBoss-styled ComfyUI VFX suite for **persistent multi-person pose tracking**, **color-coded ID preview** (just like `SAM3_VideoTrack → SAM3_TrackPreview → SAM3_TrackToMask`), and **foot-anchored pose & synced mask scaling** with zero extra AI model downloads.

## Nodes Included
1. **`PoseTrackAssignIDs`**: Converts frame-by-frame `DWPreprocessor` (`POSE_KEYPOINT`) into cached `POSE_TRACK_DATA` with persistent IDs (`0, 1, 2...`) using OKS joint distance + BBox IoU + scale consistency + optional torso HSV color Re-ID + optimal 1-to-1 assignment + occlusion patience.
2. **`PoseTrackPreview`**: Renders color-coded skeletons, bounding boxes, and readable `ID 0` / `ID 1` / `ID 2` badges directly over your source video (plus `track_summary` text for `AUSBOSS_NODES_ShowText`).
3. **`FootAnchoredPoseAndMaskScale`**: Selects the exact person by `person_indices` (e.g., `"1"` or `"0, 1"`) or clip-wide `auto_mask` vote, scales ONLY that character around their temporally-smoothed planted foot (`max(y_LAnkle, y_RAnkle)`), re-renders crisp native OpenPose RGB (`only_target` or `keep_unscaled`), and outputs the synced `Dilate(M_orig ∪ Warp(M_orig)) \ M_occluder` mask.

## Install
### Option 1: Git Clone (Recommended)
```bash
cd ComfyUI/custom_nodes
git clone https://github.com/dhhs05/ComfyUI-FootAnchoredPoseScale.git
```

### Option 2: Manual Copy
Copy the `ComfyUI-FootAnchoredPoseScale` folder into `ComfyUI/custom_nodes/`.

Restart ComfyUI — no extra `pip install` required (uses built-in `torch`, `numpy`, and `cv2`).

## Recommended Wiring
```text
DWPreprocessor (slot 1: POSE_KEYPOINT) ──► PoseTrackAssignIDs (+ optional source video)
                                               ├──► PoseTrackPreview (+ source video) ──► PreviewAnimation
                                               └──► FootAnchoredPoseAndMaskScale (person_indices = "1")
                                                        ├── scaled_pose_image  ──► MiniMaxH3ReferenceToVideo (ref_video_0)
                                                        └── scaled_regen_mask  ──► MVEx_SubjectCrop (masks)
```
