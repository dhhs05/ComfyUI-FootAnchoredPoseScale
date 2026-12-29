# ComfyUI-FootAnchoredPoseScale (v2.0.0 — 7-Node Pose Tracker, Scaler, Sectional Body Masking & GNM 3D Body Suite)

A 7-node, **Void Carbon & Smoked Crimson** (**Nodes 2.0 / Vue.js compatible**) ComfyUI VFX suite for **persistent multi-person pose tracking**, **color-coded ID preview**, **foot-anchored pose & synced mask scaling**, **elbow-anchored limb splitting**, **14-zone full-body sectional masking**, **zero-click auto best-frame SeC-4B point seeding**, and **Apache-2.0 Google GNM v4.0 3D volumetric body conditioning** — with interactive SVG controls, zero-waste auto-sizing, 100% hover tooltips, automatic low-RAM wired-output optimization, and `0 MB` idle CUDA VRAM.

## Latest in v2.0.0
- **Node 7 — `GNMBodyVolumetricGuide` (`gnm_body_bridge.py`, `nodes_gnm_body.py`):** Powered by Apache-2.0 `gnm_body.npz` (`37,105` vertices, 88-joint procedural swing-twist LBS rig preventing candy-wrapper collapse, strictly ground-planted at `y = 0`).
  - **Decoupled Target-Physique Sculpting:** Combine `61` bone-aligned `skel_*` proportions (`shoulder_width`, `leg_length`) with `100` zero-joint-shift soft-tissue `body_*` controls (`torso_v_taper`, `arm_thickness`, `body_build`) and ground-planted height scaling (`0.50–2.00×`).
  - **3 Render Modes & 7 Outputs:** Supports `match_pose_track`, `turntable_4view_sheet` (`0° / 90° / 180° / 270°`), and `turntable_360_orbit`, outputting Float32 `normal_map`, `depth_map`, `half_lambert_drive`, full-body `stmap_uv` (compatible with `FrameMaskEditor v3.8` `🌐 UV-Lock`), and **hardware Z-buffered 14-zone `selected_zone_mask` / `excluded_zone_mask`** automatically carving out foreground limbs in true 3D.
- **Zero-Waste Auto-Sizing & 100% Hover Tooltips:** Tight non-widget slot sizing across all 7 node cards.

## Previous Release (v1.3.2)
- **Void Carbon & Smoked Crimson Signature Theme + Nodes 2.0 (Vue.js Frontend) Compatibility:** Restyled all 6 node cards & Body-Map SVG UI to the signature IPS/VA-tuned **Void Carbon & Smoked Crimson** palette (`#261419` / `#100f11` / `#0b0a0c` / `#070608` / `#b85364`), plus hardened `safeWidgets()` guards, `addDOMWidget` / `addCustomWidget` + `removeWidget()`, `getBounding()` auto-sizing, and bidirectional `widget.setValue()` Subgraph Parameter Panel sync.

## Previous Release (v1.3.0)
- **Automatic Low-RAM Wired-Output Optimization (−75% to −92% RAM):** Nodes 3 (`FootAnchoredPoseAndMaskScale`), 4 (`AnatomicalLimbSplitMask`), and 5 (`AnatomicalBodyZoneMask`) automatically inspect ComfyUI's live `PROMPT` graph + JS-synced `wired_outputs` (Reroute/bypass/`SetNode→GetNode`/mute aware) to skip allocating and rendering unwired heavy buffers (`debug_overlay`, `excluded_mask`, `joint_seam_band_mask`, `elbow_seam_band_mask`, `scaled_pose_image`). Plugging in a preview later auto-invalidates `IS_CHANGED`.
- **Zero-Spike Pre-Allocation & Frame Streaming Across All 6 Nodes:** Replaced `list.append` + `np.stack` with pre-allocated `np.empty` arrays across Nodes 2–5, switched all 5 `images`-consuming nodes to single-frame streaming (`PoseToSectionalPoints` now decodes only 1 frame instead of the entire video — **−99% RAM**), and eliminated redundant `.astype(np.float32)` mask copies.

## Nodes Included
1. **`PoseTrackAssignIDs`** *(Pose Track Assign IDs)*: Converts frame-by-frame `DWPreprocessor` (`POSE_KEYPOINT`) into cached `POSE_TRACK_DATA` with persistent IDs (`0, 1, 2...`) using OKS joint distance + BBox IoU + scale consistency + optional torso HSV color Re-ID + optimal 1-to-1 assignment + occlusion patience.
2. **`PoseTrackPreview`** *(Pose Track Preview)*: Renders color-coded skeletons, bounding boxes, and readable `ID 0` / `ID 1` / `ID 2` badges over your source video (plus `track_summary` text for `ShowText`).
3. **`FootAnchoredPoseAndMaskScale`** *(Foot-Anchored Pose & Mask Scale)*: Selects the target person by `person_indices` or clip-wide `auto_mask` vote, scales ONLY that character around their temporally smoothed planted foot (`max(y_LAnkle, y_RAnkle)`), supports double-click custom scale (`0.00` = no-scale passthrough + occluder subtraction, up to `5.00×`), `mask_anchor` (`mask_center` / `mask_bottom` / `pose_anchor`), `mask_mode` (`replace_scaled` / `union_regen`), and post-dilation `occluder_mask` subtraction.
4. **`AnatomicalLimbSplitMask`** *(Anatomical Limb Split Mask (Elbow))*: Splits an arm or full-body mask dynamically at the temporally smoothed **elbow angle-bisector crease plane** into `upper_arm_mask`, `forearm_mask`, `elbow_seam_band_mask`, and a color-coded `debug_overlay`. Uses bone-capsule disambiguation (handles tightly curled/bent arms without slicing torso or opposite limbs), axial **cosine overlap feathering** (`16–32 px` eliminates elbow seams), and two scope modes (`keep_in_upper` exact partition of unity for full-body masks, or `arms_only` for isolated bicep-peak headroom expansion).
5. **`AnatomicalBodyZoneMask`** *(Anatomical Body Zone Mask (14-Zone))*: Partitions any full-body mask across **14 anatomical zones** (`head`, `neck`, `chest`, `abs`, `l/r_upper_arm`, `l/r_forearm`, `l/r_hand`, `l/r_thigh`, `l/r_calf`) using an **interactive clickable Body-Map SVG** with 1-click presets (`Torso + Biceps`, `Upper Body`, `Biceps Only`, `No Head / Hands`, `All 14 Zones`). Features capped interior SDF softmax partitioning (`selected_mask + excluded_mask == body_mask`), **21-point convex-hull hand masking + Foreground Hand/Limb Occlusion Guard (`occluding_limb_guard`)** so interacting hands/forearms in front of chest/abs are cleanly carved out, **occluded-wrist forearm fallback** (handles arm guards/sleeves), an adaptive **Surface Filter (`all_pixels` | `bare_skin_only` | `clothing_gear_only`)** with `skin_tolerance` (auto-calibrated from live-lit face/neck skin to separate bare skin from arm guards or garments), optional external `occluder_mask`, and localized **`upper_arm_extra_px`** (`Bicep Extra`) for curled-bicep peak headroom.
6. **`PoseToSectionalPoints`** *(Pose to Sectional Points (SeC-4B Auto-Seed))*: Zero-click auto-seeder for **`SeCVideoSegmentation` (`SeC-4B`)**. Click zones on a 3-state Body-Map SVG (`Left-Click`: **Positive `+` → Negative `−` → Off**; `Right-Click`: toggle **Negative `−`**) with built-in **`auto_negative_mode`** (`adjacent_zones` default — automatically highlights and places red `−` repellers on immediate neighboring zones, joint boundary creases, and nearby other people so SeC-4B doesn't bleed into chest/torso/hands; or `all_unselected` / `manual_only`). In `auto_best_uncrossed` mode, scans the entire clip and picks the cleanest `best_frame_idx`, drops conflicting negative points closer than `min_clearance_px`, and outputs SeC-ready `positive_points` JSON, `negative_points` JSON, KJNodes `bbox`, `best_frame_idx`, and an annotated `preview_frame`.
7. **`GNMBodyVolumetricGuide`** *(GNM Body 3D Volumetric Guide)*: Renders target-physique 3D Normal, Depth, Half-Lambert clay, Full-Body STMap UV, and hardware Z-buffered 14-zone occlusion masks via Apache-2.0 `gnm_body.npz` (`ComfyUI/models/gnm/gnm_body.npz`) in `match_pose_track`, `turntable_4view_sheet`, or `turntable_360_orbit` modes.

## Install
### Option 1: Git Clone
```bash
cd ComfyUI/custom_nodes
git clone https://github.com/dhhs05/ComfyUI-FootAnchoredPoseScale.git
```

### Option 2: Local Dev Copy
Copy `ComfyUI-FootAnchoredPoseScale` into `ComfyUI/custom_nodes/` and restart ComfyUI — no extra `pip install` required (uses built-in `torch`, `numpy`, and `cv2`).

## Recommended Wiring
```text
DWPreprocessor (slot 1: POSE_KEYPOINT) ──► PoseTrackAssignIDs (+ optional source video)
                                               ├──► PoseTrackPreview (+ source video) ──► PreviewAnimation
                                               ├──► FootAnchoredPoseAndMaskScale (person_indices = "0")
                                               │        ├── scaled_pose_image  ──► MiniMaxH3ReferenceToVideo (ref_video_0)
                                               │        └── scaled_regen_mask  ──► MVEx_SubjectCrop (masks)
                                               ├──► AnatomicalLimbSplitMask (+ arm_or_body_mask)
                                               │        ├── upper_arm_mask       ──► Bicep/Torso pass
                                               │        ├── forearm_mask         ──► Holdout / separate forearm+hand pass
                                               │        └── elbow_seam_band_mask ──► Elbow seam QC / blend
                                               ├──► AnatomicalBodyZoneMask (+ full body_mask)
                                               │        ├── selected_mask        ──► Chosen zones (+ Bicep Extra headroom)
                                               │        ├── excluded_mask        ──► Exact complement holdout mask
                                               │        └── joint_seam_band_mask ──► Soft joint-boundary QC
                                               └──► PoseToSectionalPoints (+ source video)
                                                        ├── positive_points  ──► SeCVideoSegmentation.positive_points
                                                        ├── negative_points  ──► SeCVideoSegmentation.negative_points
                                                        ├── bbox             ──► SeCVideoSegmentation.bbox (optional)
                                                        ├── best_frame_idx   ──► SeCVideoSegmentation.annotation_frame_idx
                                                        └── preview_frame    ──► PreviewImage
                                                        (Tip: set SeCVideoSegmentation tracking_direction = "bidirectional"!)
```
