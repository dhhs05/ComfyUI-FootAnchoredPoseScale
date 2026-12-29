# -*- coding: utf-8 -*-
"""GNMBodyVolumetricGuide node for ComfyUI-FootAnchoredPoseScale v2.0.

Renders true 3D volumetric Target-Physique Normal, Depth, Half-Lambert, STMap UV,
and hardware Z-buffered 14-Zone Anatomical Masks using Google's Apache-2.0
GNM Body v4.0 (37,105 vertices, 61 skeletal proportions, 100 zero-joint-shift
soft-tissue modes, 88-joint procedural swing-twist rig, ground-planted at y = 0).

Zero TensorFlow/JAX/Mitsuba dependencies; 0 MB idle CUDA VRAM.
"""
from __future__ import annotations

import json
import math
import re
import time
from typing import Any, Dict, List, Optional, Tuple

import cv2
import numpy as np
import torch

from .gnm_body_bridge import (
    ALL_14_ZONES,
    _rodrigues_np,
    build_physique_identity,
    eval_gnm_body_np,
    load_gnm_body_data,
    render_gnm_body_sequence_gl,
    retarget_coco18_to_gnm_body_rotations,
)
from .nodes import _parse_indices, _person_bbox_and_center, _to_pixels


def _parse_zone_list(zones_str: str) -> List[str]:
    s = str(zones_str or "").strip().lower()
    if not s or s == "none":
        return []
    if s in ("all", "*"):
        return list(ALL_14_ZONES)
    out: List[str] = []
    for tok in re.split(r"[\s,;]+", s):
        if tok in ALL_14_ZONES and tok not in out:
            out.append(tok)
    return out


def _select_target_person(
    people: List[Dict[str, Any]],
    width: int,
    height: int,
    selection_mode: str,
    person_indices: str,
    target_mask_2d: Optional[np.ndarray] = None,
) -> Optional[Dict[str, Any]]:
    if not people:
        return None
    if selection_mode == "auto_mask" and target_mask_2d is not None:
        mh, mw = target_mask_2d.shape[:2]
        best_p, best_score = None, -1.0
        for p in people:
            pts, _ = _to_pixels(p.get("pose_keypoints_2d") or [], width, height)
            hits, total = 0.0, 0.0
            for x, y, c in pts:
                if c < 0.15:
                    continue
                mx = int(np.clip(round(x * mw / max(1, width)), 0, mw - 1))
                my = int(np.clip(round(y * mh / max(1, height)), 0, mh - 1))
                hits += float(target_mask_2d[my, mx]) * c
                total += c
            sc = hits / max(total, 1e-6)
            if sc > best_score:
                best_score, best_p = sc, p
        if best_p is not None and best_score > 0.05:
            return best_p

    # Match by persistent track_id or index
    avail = [int(p.get("track_id", i)) for i, p in enumerate(people)]
    wanted = _parse_indices(person_indices, avail)
    if wanted:
        for i, p in enumerate(people):
            tid = int(p.get("track_id", i))
            if tid in wanted:
                return p
    return people[0]


def _apply_custom_rotations(
    R_loc: np.ndarray,
    custom_rotations_json: str,
) -> np.ndarray:
    txt = str(custom_rotations_json or "").strip()
    if not txt:
        return R_loc
    try:
        spec = json.loads(txt)
    except Exception:
        return R_loc
    if not isinstance(spec, dict):
        return R_loc
    data = load_gnm_body_data()
    jmap = data["jname_to_idx"]
    out = R_loc.copy()
    for jname, rv in spec.items():
        if jname in jmap and isinstance(rv, (list, tuple)) and len(rv) == 3:
            rv_np = np.asarray([float(rv[0]), float(rv[1]), float(rv[2])], dtype=np.float32)
            out[jmap[jname]] = _rodrigues_np(rv_np) @ out[jmap[jname]]
    return out


class GNMBodyVolumetricGuide:
    """True 3D volumetric Target-Physique guide & Z-buffered 14-zone masker powered by Google GNM Body v4.0."""

    CATEGORY = "Pose Track & Scale"
    FUNCTION = "render_body_guide"
    SEARCH_ALIASES = [
        "gnm body",
        "3d physique",
        "volumetric guide",
        "3d normal depth",
        "turntable sheet",
        "14 zone 3d mask",
        "z buffer occlusion",
    ]
    DESCRIPTION = (
        "Renders true 3D volumetric Target-Physique Normal, Depth, Half-Lambert clay, "
        "Float32 STMap UV, and hardware Z-buffered 14-Zone Anatomical Masks using Google's "
        "Apache-2.0 GNM Body v4.0 (37,105 vertices, 88-joint procedural swing-twist rig, "
        "ground-planted at y = 0). Supports pose-tracked video alignment, 4-view reference "
        "turntable sheets (0/90/180/270 deg), and 360-degree smooth orbit passes. "
        "Unselected foreground limbs crossing over selected torso zones are automatically "
        "carved out in true 3D via the GPU Z-buffer (0 MB idle VRAM)."
    )

    RETURN_TYPES = ("IMAGE", "IMAGE", "IMAGE", "IMAGE", "MASK", "MASK", "STRING")
    RETURN_NAMES = (
        "normal_map",
        "depth_map",
        "half_lambert_drive",
        "stmap_uv",
        "selected_zone_mask",
        "excluded_zone_mask",
        "gnm_body_summary",
    )
    OUTPUT_TOOLTIPS = (
        "Camera-space 3D surface normal map of the scaled & physique-morphed GNM Body (float32 RGB in [0, 1]).",
        "Normalized 3D metric depth map of the GNM Body (brighter = closer to camera; float32 RGB).",
        "Smooth Half-Lambert 3D clay render of the Target-Physique body (ideal for Wan 2.2 / VACE / ControlNet conditioning).",
        "Full-body Float32 STMap UV pass (R=U, G=V, B=valid) ready for FrameMaskEditor v3.8 UV-Lock or Nuke STMap.",
        "True 3D hardware Z-buffered mask of the selected anatomical zones — foreground unselected limbs (e.g. hands/forearms crossing the chest) are automatically carved out cleanly.",
        "True 3D hardware Z-buffered holdout mask of all visible unselected body zones.",
        "JSON summary reporting render mode, ground-planted scale factor, physique parameters, active 14-zone list, vertex count, and GPU render timing.",
    )

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "render_mode": (
                    ["match_pose_track", "turntable_4view_sheet", "turntable_360_orbit"],
                    {
                        "default": "match_pose_track",
                        "tooltip": (
                            "match_pose_track: Retargets the 3D GNM Body per frame onto the tracked actor in pose_keypoint with feet planted on the floor.\n"
                            "turntable_4view_sheet: Generates a single 4-panel Front / Left / Back / Right studio reference sheet (0/90/180/270 deg) for LoRA or multi-view character conditioning.\n"
                            "turntable_360_orbit: Renders a smooth 360-degree spinning turntable sequence of orbit_frames frames."
                        ),
                    },
                ),
                "selection_mode": (
                    ["track_id", "auto_mask"],
                    {
                        "default": "track_id",
                        "tooltip": "Select the tracked actor by persistent Track ID from PoseTrackAssignIDs or automatically by maximum overlap with optional target_mask.",
                    },
                ),
                "person_indices": (
                    "STRING",
                    {
                        "default": "0",
                        "tooltip": "Track ID (e.g. '0') of the target actor when selection_mode = track_id.",
                    },
                ),
                "scale_factor": (
                    "FLOAT",
                    {
                        "default": 1.00,
                        "min": 0.50,
                        "max": 2.00,
                        "step": 0.01,
                        "tooltip": "Ground-planted stature/height scale factor (1.00x = neutral, 1.15x = +15% taller). Feet stay strictly locked on y = 0 with zero floating or floor sink.",
                    },
                ),
                "shoulder_width": (
                    "FLOAT",
                    {
                        "default": 0.00,
                        "min": -2.00,
                        "max": 2.00,
                        "step": 0.05,
                        "tooltip": "Per-bone GNM skeletal shoulder width scale (skel_left/right_shoulder). Positive broadens the shoulder frame; negative narrows it.",
                    },
                ),
                "torso_v_taper": (
                    "FLOAT",
                    {
                        "default": 0.00,
                        "min": -2.00,
                        "max": 2.00,
                        "step": 0.05,
                        "tooltip": "Zero-joint-shift soft-tissue V-taper (body_* basis). Positive widens upper chest/lats and tightens waist without moving any skeleton joint.",
                    },
                ),
                "arm_thickness": (
                    "FLOAT",
                    {
                        "default": 0.00,
                        "min": -2.00,
                        "max": 2.00,
                        "step": 0.05,
                        "tooltip": "Zero-joint-shift soft-tissue arm bulk (body_* basis). Negative produces leaner athletic arms; positive adds upper-arm and forearm fullness.",
                    },
                ),
                "body_build_pc1": (
                    "FLOAT",
                    {
                        "default": 0.00,
                        "min": -3.00,
                        "max": 3.00,
                        "step": 0.05,
                        "tooltip": "Primary GNM soft-tissue build component (body_000). Adjusts overall body mass/slenderness while keeping joint centers fixed.",
                    },
                ),
                "body_build_pc2": (
                    "FLOAT",
                    {
                        "default": 0.00,
                        "min": -3.00,
                        "max": 3.00,
                        "step": 0.05,
                        "tooltip": "Secondary GNM soft-tissue proportion component (body_001) controlling upper/lower mass distribution.",
                    },
                ),
                "leg_length": (
                    "FLOAT",
                    {
                        "default": 0.00,
                        "min": -2.00,
                        "max": 2.00,
                        "step": 0.05,
                        "tooltip": "Per-bone GNM skeletal leg proportion (skel_left/right_knee & foot). Positive lengthens legs relative to torso.",
                    },
                ),
                "selected_zones": (
                    "STRING",
                    {
                        "default": "chest,abs,l_upper_arm,r_upper_arm",
                        "tooltip": (
                            "Comma-separated anatomical zones included in selected_zone_mask "
                            "(head, neck, chest, abs, l_upper_arm, r_upper_arm, l_forearm, r_forearm, "
                            "l_hand, r_hand, l_thigh, r_thigh, l_calf, r_calf). Click zones on the interactive 14-zone SVG body-map."
                        ),
                    },
                ),
                "orbit_frames": (
                    "INT",
                    {
                        "default": 16,
                        "min": 4,
                        "max": 120,
                        "step": 1,
                        "tooltip": "Number of frames rendered around a full 360-degree turn when render_mode = turntable_360_orbit.",
                    },
                ),
                "camera_fov_deg": (
                    "FLOAT",
                    {
                        "default": 42.0,
                        "min": 20.0,
                        "max": 85.0,
                        "step": 1.0,
                        "tooltip": "Virtual camera vertical field of view in degrees used for turntable framing and fallback camera projection.",
                    },
                ),
                "match_input_resolution": (
                    "BOOLEAN",
                    {
                        "default": True,
                        "tooltip": "When enabled in match_pose_track mode, automatically match the resolution of wired images or pose_keypoint.",
                    },
                ),
                "output_width": (
                    "INT",
                    {
                        "default": 1024,
                        "min": 256,
                        "max": 4096,
                        "step": 8,
                        "tooltip": "Output canvas width in pixels (used for turntable modes or when match_input_resolution is off).",
                    },
                ),
                "output_height": (
                    "INT",
                    {
                        "default": 1024,
                        "min": 256,
                        "max": 4096,
                        "step": 8,
                        "tooltip": "Output canvas height in pixels (used for turntable modes or when match_input_resolution is off).",
                    },
                ),
            },
            "optional": {
                "pose_keypoint": (
                    "POSE_KEYPOINT",
                    {
                        "tooltip": "Tracked POSE_KEYPOINT list from PoseTrackAssignIDs, FootAnchoredPoseAndMaskScale, or DWPose.",
                    },
                ),
                "images": (
                    "IMAGE",
                    {
                        "tooltip": "Optional source video/image batch used to inherit resolution and frame count cleanly.",
                    },
                ),
                "target_mask": (
                    "MASK",
                    {
                        "tooltip": "Optional target actor mask used to auto-select the actor when selection_mode = auto_mask.",
                    },
                ),
                "custom_rotations_json": (
                    "STRING",
                    {
                        "default": "",
                        "multiline": False,
                        "tooltip": "Optional JSON dict mapping GNM joint names to [rx, ry, rz] axis-angle rotations in radians (e.g. for explicit foreground arm poses or external 3D mocap).",
                    },
                ),
            },
        }

    def render_body_guide(
        self,
        render_mode: str = "match_pose_track",
        selection_mode: str = "track_id",
        person_indices: str = "0",
        scale_factor: float = 1.0,
        shoulder_width: float = 0.0,
        torso_v_taper: float = 0.0,
        arm_thickness: float = 0.0,
        body_build_pc1: float = 0.0,
        body_build_pc2: float = 0.0,
        leg_length: float = 0.0,
        selected_zones: str = "chest,abs,l_upper_arm,r_upper_arm",
        orbit_frames: int = 16,
        camera_fov_deg: float = 42.0,
        match_input_resolution: bool = True,
        output_width: int = 1024,
        output_height: int = 1024,
        pose_keypoint=None,
        images=None,
        target_mask=None,
        custom_rotations_json: str = "",
    ):
        t0 = time.perf_counter()
        zones = _parse_zone_list(selected_zones)
        identity = build_physique_identity(
            shoulder_width=float(shoulder_width),
            torso_v_taper=float(torso_v_taper),
            arm_thickness=float(arm_thickness),
            body_build_pc1=float(body_build_pc1),
            body_build_pc2=float(body_build_pc2),
            leg_length=float(leg_length),
        )
        sc = float(np.clip(scale_factor, 0.50, 2.00))
        fov_rad = math.radians(float(np.clip(camera_fov_deg, 20.0, 85.0)))

        # Resolve target canvas resolution
        W, H = int(output_width), int(output_height)
        if render_mode == "match_pose_track" and match_input_resolution:
            if images is not None and hasattr(images, "shape") and len(images.shape) >= 3:
                H = int(images.shape[-3])
                W = int(images.shape[-2])
            elif isinstance(pose_keypoint, list) and pose_keypoint:
                f0 = pose_keypoint[0] or {}
                cw = int(f0.get("canvas_width") or 0)
                ch = int(f0.get("canvas_height") or 0)
                if cw >= 64 and ch >= 64:
                    W, H = cw, ch

        W = max(128, W)
        H = max(128, H)
        base_R = np.repeat(np.eye(3, dtype=np.float32)[None], 64, axis=0)
        base_R = _apply_custom_rotations(base_R, custom_rotations_json)

        if render_mode == "turntable_4view_sheet":
            # Render 4 individual orthographic-like perspective panels (Front, Left 90, Back 180, Right 270)
            # and tile them cleanly into a 1-frame 4-across sheet [1, H, W, 3]
            tile_w = max(128, W // 4)
            tile_h = H
            focal_px = 0.5 * tile_h / math.tan(0.5 * fov_rad)
            # Frame a 1.72m tall x 1.55m wide A-pose body comfortably inside every vertical tile (zero hand clipping!)
            body_h_ref = 1.72 * max(1.0, sc)
            body_w_ref = 1.52 * max(1.0, sc)
            cam_z_v = float((body_h_ref * 1.18) / (2.0 * math.tan(0.5 * fov_rad)))
            cam_z_h = float((body_w_ref * 1.06) * focal_px / float(tile_w))
            cam_z = max(cam_z_v, cam_z_h)
            floor_y = -0.44 * body_h_ref * 1.05
            yaws = [0.0, 90.0, 180.0, 270.0]
            verts_4: List[np.ndarray] = []
            for yaw in yaws:
                v, _ = eval_gnm_body_np(
                    identity=identity,
                    rotations_world_64=base_R,
                    scale_factor=sc,
                    global_yaw_deg=yaw,
                    global_translation=np.array([0.0, floor_y, 0.0], dtype=np.float32),
                )
                verts_4.append(v)
            res4 = render_gnm_body_sequence_gl(
                verts_list=verts_4,
                image_hw=(tile_h, tile_w),
                focal_px=focal_px,
                selected_zones=zones,
                cam_z_list=[cam_z] * 4,
            )

            def _stitch4_img(arr4: np.ndarray) -> np.ndarray:
                cat = np.concatenate([arr4[i] for i in range(4)], axis=1)
                if cat.shape[1] != W:
                    cat = cv2.resize(cat, (W, H), interpolation=cv2.INTER_LINEAR)
                return cat[None, ...]

            def _stitch4_msk(arr4: np.ndarray) -> np.ndarray:
                cat = np.concatenate([arr4[i] for i in range(4)], axis=1)
                if cat.shape[1] != W:
                    cat = cv2.resize(cat, (W, H), interpolation=cv2.INTER_LINEAR)
                return cat[None, ...]

            rendered = {
                "normal_map": _stitch4_img(res4["normal_map"]),
                "depth_map": _stitch4_img(res4["depth_map"]),
                "half_lambert_drive": _stitch4_img(res4["half_lambert_drive"]),
                "stmap_uv": _stitch4_img(res4["stmap_uv"]),
                "selected_zone_mask": _stitch4_msk(res4["selected_zone_mask"]),
                "excluded_zone_mask": _stitch4_msk(res4["excluded_zone_mask"]),
            }
            n_frames = 1

        elif render_mode == "turntable_360_orbit":
            n_frames = max(4, int(orbit_frames))
            focal_px = 0.5 * H / math.tan(0.5 * fov_rad)
            body_h_ref = 1.72 * max(1.0, sc)
            cam_z = float((body_h_ref * 1.18) / (2.0 * math.tan(0.5 * fov_rad)))
            floor_y = -0.44 * body_h_ref * 1.05
            verts_seq: List[np.ndarray] = []
            for fi in range(n_frames):
                yaw = 360.0 * fi / float(n_frames)
                v, _ = eval_gnm_body_np(
                    identity=identity,
                    rotations_world_64=base_R,
                    scale_factor=sc,
                    global_yaw_deg=yaw,
                    global_translation=np.array([0.0, floor_y, 0.0], dtype=np.float32),
                )
                verts_seq.append(v)
            rendered = render_gnm_body_sequence_gl(
                verts_list=verts_seq,
                image_hw=(H, W),
                focal_px=focal_px,
                selected_zones=zones,
                cam_z_list=[cam_z] * n_frames,
            )

        else:
            # match_pose_track (gracefully renders front-facing planted A-pose if pose_keypoint is omitted!)
            kps_list = pose_keypoint if isinstance(pose_keypoint, list) and len(pose_keypoint) > 0 else []
            if kps_list:
                n_frames = len(kps_list)
            elif images is not None and hasattr(images, "shape") and images.ndim == 4:
                n_frames = int(images.shape[0])
            else:
                n_frames = 1

            verts_seq = []
            cam_zs: List[float] = []
            focal_px = 0.5 * H / math.tan(0.5 * fov_rad)
            has_custom = bool(str(custom_rotations_json or "").strip())

            for ti in range(n_frames):
                person = None
                fw, fh = W, H
                if kps_list:
                    fd = kps_list[min(ti, len(kps_list) - 1)] or {}
                    fw = int(fd.get("canvas_width") or W)
                    fh = int(fd.get("canvas_height") or H)
                    tm2d = None
                    if target_mask is not None:
                        tm_t = target_mask[min(ti, target_mask.shape[0] - 1)] if target_mask.ndim == 3 else target_mask
                        tm2d = tm_t.detach().cpu().numpy()
                    person = _select_target_person(
                        fd.get("people") or [],
                        fw,
                        fh,
                        selection_mode,
                        person_indices,
                        tm2d,
                    )

                if person is not None:
                    pts_px, _ = _to_pixels(person.get("pose_keypoints_2d") or [], fw, fh)
                    # Rescale keypoints to output (W, H) if canvas differs
                    if fw != W or fh != H:
                        sx, sy = float(W) / max(1, fw), float(H) / max(1, fh)
                        pts_px = [(x * sx, y * sy, c) for (x, y, c) in pts_px]
                    R_loc, g_trans, z_cam, f_est = retarget_coco18_to_gnm_body_rotations(
                        coco18_px=pts_px,
                        image_wh=(W, H),
                        identity=identity,
                        scale_factor=sc,
                    )
                    if has_custom:
                        R_loc = _apply_custom_rotations(R_loc, custom_rotations_json)
                    focal_px = f_est
                    v, _ = eval_gnm_body_np(
                        identity=identity,
                        rotations_world_64=R_loc,
                        scale_factor=sc,
                        global_yaw_deg=0.0,
                        global_translation=g_trans,
                    )
                    verts_seq.append(v)
                    cam_zs.append(z_cam)
                else:
                    body_h_ref = 1.72 * max(1.0, sc)
                    z_cam = float((body_h_ref * 1.18) / (2.0 * math.tan(0.5 * fov_rad)))
                    floor_y = -0.44 * body_h_ref * 1.05
                    v, _ = eval_gnm_body_np(
                        identity=identity,
                        rotations_world_64=base_R,
                        scale_factor=sc,
                        global_yaw_deg=0.0,
                        global_translation=np.array([0.0, floor_y, 0.0], dtype=np.float32),
                    )
                    verts_seq.append(v)
                    cam_zs.append(z_cam)

            rendered = render_gnm_body_sequence_gl(
                verts_list=verts_seq,
                image_hw=(H, W),
                focal_px=focal_px,
                selected_zones=zones,
                cam_z_list=cam_zs,
            )

        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        summary = json.dumps(
            {
                "node": "GNMBodyVolumetricGuide",
                "model": "Google GNM Body v4.0 (Apache-2.0, 37,105 verts, 88-joint swing-twist rig)",
                "render_mode": render_mode,
                "frames": int(n_frames),
                "resolution": [int(W), int(H)],
                "scale_factor": round(sc, 3),
                "physique": {
                    "shoulder_width": round(float(shoulder_width), 3),
                    "torso_v_taper": round(float(torso_v_taper), 3),
                    "arm_thickness": round(float(arm_thickness), 3),
                    "body_build_pc1": round(float(body_build_pc1), 3),
                    "body_build_pc2": round(float(body_build_pc2), 3),
                    "leg_length": round(float(leg_length), 3),
                },
                "selected_zones": zones,
                "z_buffered_3d_occlusion": True,
                "render_time_ms": round(elapsed_ms, 1),
            },
            indent=2,
        )

        return (
            torch.from_numpy(np.ascontiguousarray(rendered["normal_map"], dtype=np.float32)),
            torch.from_numpy(np.ascontiguousarray(rendered["depth_map"], dtype=np.float32)),
            torch.from_numpy(np.ascontiguousarray(rendered["half_lambert_drive"], dtype=np.float32)),
            torch.from_numpy(np.ascontiguousarray(rendered["stmap_uv"], dtype=np.float32)),
            torch.from_numpy(np.ascontiguousarray(rendered["selected_zone_mask"], dtype=np.float32)),
            torch.from_numpy(np.ascontiguousarray(rendered["excluded_zone_mask"], dtype=np.float32)),
            summary,
        )


GNM_BODY_CLASS_MAPPINGS = {
    "GNMBodyVolumetricGuide": GNMBodyVolumetricGuide,
}

GNM_BODY_DISPLAY_NAME_MAPPINGS = {
    "GNMBodyVolumetricGuide": "GNM 3D Body Volumetric Guide (Physique & 14-Zone)",
}
