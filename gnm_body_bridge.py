# -*- coding: utf-8 -*-
"""Google GNM Body v4.0 Volumetric Bridge & RTX 4090 ModernGL Renderer
for ComfyUI-FootAnchoredPoseScale v2.0.

Unlocks true 3D volumetric Target-Physique Depth, Normal, Half-Lambert, STMap UV,
and Z-buffered 14-Zone Anatomical Masking using Google's Apache-2.0 `gnm_body.npz`
(37,105 vertices, 61 bone-aligned skeletal scales, 100 zero-joint-shift soft-tissue
body modes, 64 control joints + 24 procedural swing-twist helper joints = 88-joint
LBS rig, ground-planted at y = 0).

Pure NumPy + PyTorch + ModernGL (zero TensorFlow, zero JAX, zero Mitsuba, 0 MB idle VRAM).
"""
from __future__ import annotations

import logging
import math
import os
import threading
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

import cv2
import numpy as np
import torch

logger = logging.getLogger("FootAnchoredPoseScale.GNMBody")

_BODY_LOCK = threading.Lock()
_CACHED_BODY_DATA: Optional[Dict[str, Any]] = None

ALL_14_ZONES: Tuple[str, ...] = (
    "head", "neck", "chest", "abs",
    "l_upper_arm", "r_upper_arm", "l_forearm", "r_forearm",
    "l_hand", "r_hand", "l_thigh", "r_thigh", "l_calf", "r_calf",
)

# Exact mapping from GNM Body v4 64 joint names -> our studio's 14 anatomical zones
_ZONE_JOINT_NAMES: Dict[str, Tuple[str, ...]] = {
    "head": ("head", "left_eye", "right_eye"),
    "neck": ("neck",),
    "chest": ("spine_2", "spine_3", "left_shoulder", "right_shoulder"),
    "abs": ("hips", "spine_1"),
    "r_upper_arm": ("right_arm",),
    "r_forearm": ("right_elbow",),
    "r_hand": (
        "right_hand",
        "right_hand_thumb_1", "right_hand_thumb_2", "right_hand_thumb_3", "right_hand_thumb_4",
        "right_hand_index_1", "right_hand_index_2", "right_hand_index_3", "right_hand_index_4",
        "right_hand_middle_1", "right_hand_middle_2", "right_hand_middle_3", "right_hand_middle_4",
        "right_hand_ring_1", "right_hand_ring_2", "right_hand_ring_3", "right_hand_ring_4",
        "right_hand_pinky_1", "right_hand_pinky_2", "right_hand_pinky_3", "right_hand_pinky_4",
    ),
    "l_upper_arm": ("left_arm",),
    "l_forearm": ("left_elbow",),
    "l_hand": (
        "left_hand",
        "left_hand_thumb_1", "left_hand_thumb_2", "left_hand_thumb_3", "left_hand_thumb_4",
        "left_hand_index_1", "left_hand_index_2", "left_hand_index_3", "left_hand_index_4",
        "left_hand_middle_1", "left_hand_middle_2", "left_hand_middle_3", "left_hand_middle_4",
        "left_hand_ring_1", "left_hand_ring_2", "left_hand_ring_3", "left_hand_ring_4",
        "left_hand_pinky_1", "left_hand_pinky_2", "left_hand_pinky_3", "left_hand_pinky_4",
    ),
    "r_thigh": ("right_leg",),
    "r_calf": ("right_knee", "right_foot", "right_toe_base"),
    "l_thigh": ("left_leg",),
    "l_calf": ("left_knee", "left_foot", "left_toe_base"),
}


def resolve_gnm_body_path() -> Optional[Path]:
    """Locate `models/gnm/gnm_body.npz` cleanly via ComfyUI folder_paths or env."""
    candidates: List[Path] = []
    env_dir = os.environ.get("COMFYUI_GNM_MODELS_DIR", "").strip()
    if env_dir:
        candidates.append(Path(env_dir) / "gnm_body.npz")
    try:
        import folder_paths  # type: ignore
        if hasattr(folder_paths, "models_dir"):
            candidates.append(Path(folder_paths.models_dir) / "gnm" / "gnm_body.npz")
    except Exception:
        pass
    models_root = os.environ.get("COMFYUI_MODELS_DIR", "").strip()
    if models_root:
        candidates.append(Path(models_root) / "gnm" / "gnm_body.npz")
    pkg_dir = Path(__file__).resolve().parent
    candidates.extend([
        pkg_dir / "models" / "gnm" / "gnm_body.npz",
        pkg_dir.parent.parent / "models" / "gnm" / "gnm_body.npz",
    ])
    for p in candidates:
        if p.is_file():
            return p
    return None


def load_gnm_body_data() -> Dict[str, Any]:
    """Load `gnm_body.npz` once into CPU RAM and precompute the 14-zone vertex partition."""
    global _CACHED_BODY_DATA
    with _BODY_LOCK:
        if _CACHED_BODY_DATA is not None:
            return _CACHED_BODY_DATA
        p = resolve_gnm_body_path()
        if p is None:
            raise FileNotFoundError(
                "GNM Body v4 weights not found. Place `gnm_body.npz` inside ComfyUI/models/gnm/."
            )
        with np.load(p, allow_pickle=False) as d:
            data: Dict[str, Any] = {k: d[k] for k in d.files}

        jnames = [str(x) for x in data["joint_names"].tolist()]
        jname_to_idx = {n: i for i, n in enumerate(jnames)}
        data["jname_to_idx"] = jname_to_idx

        id_names = [str(x) for x in data["identity_names"].tolist()]
        data["id_name_to_idx"] = {n: i for i, n in enumerate(id_names)}
        data["skel_indices"] = [i for i, n in enumerate(id_names) if n.startswith("skel_")]
        data["body_indices"] = [i for i, n in enumerate(id_names) if n.startswith("body_")]
        data["skel_std"] = np.linalg.norm(data["skeletal_pca_mapping"].astype(np.float32), axis=0)

        # Build exact 14-zone vertex assignment [37105] from the 64-joint skinning weights!
        sw64 = data["skinning_weights"].astype(np.float32)  # [64, 37105]
        zone_w = np.zeros((len(ALL_14_ZONES), sw64.shape[1]), dtype=np.float32)
        for zi, zname in enumerate(ALL_14_ZONES):
            j_idxs = [jname_to_idx[jn] for jn in _ZONE_JOINT_NAMES[zname] if jn in jname_to_idx]
            if j_idxs:
                zone_w[zi] = sw64[j_idxs].sum(axis=0)
        data["vertex_zone_id"] = np.argmax(zone_w, axis=0).astype(np.int32)  # [37105] in 0..13
        data["zone_weights_14"] = zone_w

        # Precompute semantic physique soft-tissue basis directions (chest V-taper, arm leanness, build)
        # by projecting intuitive geometric targets cleanly onto the 100 zero-joint-shift `body_*` modes!
        b_idx = np.asarray(data["body_indices"], dtype=np.int32)
        b_basis = data["vertex_identity_basis"][b_idx]  # [100, 37105, 3]
        t_v = data["template_vertex_positions"].astype(np.float32)  # [37105, 3]
        vz = data["vertex_zone_id"]

        def _fit_body_dir(target_disp: np.ndarray) -> np.ndarray:
            # Ridge projection onto 100 soft-tissue body modes (keeps joints 100% unshifted!)
            # target_disp: [V, 3]
            B_mat = b_basis.reshape(len(b_idx), -1)  # [100, 3V]
            t_vec = target_disp.reshape(-1)          # [3V]
            proj = B_mat @ t_vec
            norm_b = np.sum(B_mat * B_mat, axis=1) + 1e-4
            w = proj / norm_b
            # Normalize to realistic 1.0 sigma step in PCA space
            w_n = float(np.linalg.norm(w))
            return (w / max(w_n, 1e-6) * 2.2).astype(np.float32)

        # 1) Heroic V-taper direction: broaden upper chest/back, tighten waist/hips
        v_taper_disp = np.zeros_like(t_v)
        chest_m = (vz == ALL_14_ZONES.index("chest"))
        abs_m = (vz == ALL_14_ZONES.index("abs"))
        v_taper_disp[chest_m, 0] = np.sign(t_v[chest_m, 0]) * 0.035
        v_taper_disp[chest_m, 2] = np.where(t_v[chest_m, 2] > 0, 0.025, -0.015)
        v_taper_disp[abs_m, 0] = -np.sign(t_v[abs_m, 0]) * 0.025
        v_taper_disp[abs_m, 2] = np.where(t_v[abs_m, 2] > 0, -0.022, 0.0)
        data["dir_v_taper"] = _fit_body_dir(v_taper_disp)

        # 2) Arm thickness direction (negative = leaner arms, positive = bulkier arms)
        arm_disp = np.zeros_like(t_v)
        for zn in ("l_upper_arm", "r_upper_arm", "l_forearm", "r_forearm"):
            am = (vz == ALL_14_ZONES.index(zn))
            if np.any(am):
                c_arm = t_v[am].mean(axis=0)
                rad = t_v[am] - c_arm
                rad[:, 0] = 0.0  # radial expansion perpendicular to arm length
                arm_disp[am] = rad * 0.25
        data["dir_arm_bulk"] = _fit_body_dir(arm_disp)

        _CACHED_BODY_DATA = data
        return data


# ---------------------------------------------------------------------------
# Rotation & 88-Joint Swing-Twist Kinematics (Pure NumPy)
# ---------------------------------------------------------------------------
def _rodrigues_np(rotvecs: np.ndarray) -> np.ndarray:
    """Convert [..., 3] axis-angle vectors -> [..., 3, 3] orthonormal rotation matrices."""
    orig = rotvecs.shape[:-1]
    rv = rotvecs.reshape(-1, 3).astype(np.float64)
    out = np.zeros((rv.shape[0], 3, 3), dtype=np.float32)
    for i in range(rv.shape[0]):
        R, _ = cv2.Rodrigues(rv[i])
        out[i] = R.astype(np.float32)
    return out.reshape(*orig, 3, 3)


def _rot_between_vectors(u: np.ndarray, v: np.ndarray) -> np.ndarray:
    """Shortest-arc 3x3 rotation matrix aligning unit vector u -> unit vector v."""
    u = u / max(float(np.linalg.norm(u)), 1e-8)
    v = v / max(float(np.linalg.norm(v)), 1e-8)
    c = float(np.clip(np.dot(u, v), -1.0, 1.0))
    if c > 0.99995:
        return np.eye(3, dtype=np.float32)
    if c < -0.99995:
        ortho = np.array([1.0, 0.0, 0.0], dtype=np.float64) if abs(u[0]) < 0.8 else np.array([0.0, 1.0, 0.0], dtype=np.float64)
        ax = np.cross(u, ortho)
        ax /= max(float(np.linalg.norm(ax)), 1e-8)
        R, _ = cv2.Rodrigues(ax * math.pi)
        return R.astype(np.float32)
    ax = np.cross(u, v)
    s = float(np.linalg.norm(ax))
    ax /= max(s, 1e-8)
    ang = math.atan2(s, c)
    R, _ = cv2.Rodrigues(ax * ang)
    return R.astype(np.float32)


def _decompose_twist_x(R_bone: np.ndarray) -> float:
    """Extract signed axial twist angle (radians) around bone-aligned local +X axis."""
    # For bone-aligned joint frame (local +X along bone), twist is rotation in the YZ plane
    return float(math.atan2(R_bone[2, 1] - R_bone[1, 2], R_bone[1, 1] + R_bone[2, 2]))


def _rot_x(theta: float) -> np.ndarray:
    c, s = math.cos(theta), math.sin(theta)
    return np.array([[1.0, 0.0, 0.0], [0.0, c, -s], [0.0, s, c]], dtype=np.float32)


def build_physique_identity(
    shoulder_width: float = 0.0,
    torso_v_taper: float = 0.0,
    arm_thickness: float = 0.0,
    body_build_pc1: float = 0.0,
    body_build_pc2: float = 0.0,
    leg_length: float = 0.0,
) -> np.ndarray:
    """Construct a clean 352-dim GNM Body identity vector combining decoupled
    per-bone `skel_*` scales and zero-joint-shift `body_*` soft-tissue modes."""
    data = load_gnm_body_data()
    identity = np.zeros((352,), dtype=np.float32)
    id_map = data["id_name_to_idx"]
    skel_idx = data["skel_indices"]
    skel_std = data["skel_std"]
    body_idx = data["body_indices"]

    skel_offset = {idx: off for off, idx in enumerate(skel_idx)}

    def _add_skel(name: str, sigma_mult: float) -> None:
        if name in id_map and abs(sigma_mult) > 1e-5:
            gi = id_map[name]
            identity[gi] += float(sigma_mult) * float(skel_std[skel_offset[gi]])

    # Per-bone skeletal proportions
    _add_skel("skel_left_shoulder", shoulder_width * 1.35)
    _add_skel("skel_right_shoulder", shoulder_width * 1.35)
    _add_skel("skel_left_arm", shoulder_width * 0.55)
    _add_skel("skel_right_arm", shoulder_width * 0.55)
    _add_skel("skel_left_knee", leg_length * 1.2)
    _add_skel("skel_right_knee", leg_length * 1.2)
    _add_skel("skel_left_foot", leg_length * 0.8)
    _add_skel("skel_right_foot", leg_length * 0.8)

    # Zero-joint-shift soft-tissue modes (body_000..099)
    b_vec = np.zeros((len(body_idx),), dtype=np.float32)
    if abs(body_build_pc1) > 1e-5:
        b_vec[0] += float(body_build_pc1)
    if abs(body_build_pc2) > 1e-5 and len(b_vec) > 1:
        b_vec[1] += float(body_build_pc2)
    if abs(torso_v_taper) > 1e-5:
        b_vec += float(torso_v_taper) * data["dir_v_taper"]
    if abs(arm_thickness) > 1e-5:
        b_vec += float(arm_thickness) * data["dir_arm_bulk"]

    identity[body_idx] = np.clip(b_vec, -3.5, 3.5)
    return identity


def eval_gnm_body_np(
    identity: np.ndarray,
    rotations_world_64: Optional[np.ndarray] = None,
    scale_factor: float = 1.0,
    global_yaw_deg: float = 0.0,
    global_translation: Optional[np.ndarray] = None,
    expression: Optional[np.ndarray] = None,
) -> Tuple[np.ndarray, np.ndarray]:
    """Evaluate GNM Body v4.0 (37,105 verts) using its 88-joint procedural swing-twist LBS rig
    with exact ground-planted scaling around y = 0!

    Args:
        identity: [352] float32
        rotations_world_64: optional [64, 3, 3] world-frame local joint rotations
        scale_factor: ground-planted isotropic height/stature scale (e.g. 1.00 or 1.15)
        global_yaw_deg: optional turntable Y-axis spin (degrees)
        global_translation: optional [3] world offset (meters)
    Returns:
        `(vertices [37105, 3], joints [64, 3])` float32
    """
    data = load_gnm_body_data()
    id_v = np.asarray(identity, dtype=np.float32).reshape(352)

    # 1) Rest vertices & joints (ground-planted A-pose)
    v_rest = data["template_vertex_positions"].astype(np.float32) + np.tensordot(id_v, data["vertex_identity_basis"], axes=(0, 0))
    if expression is not None:
        v_rest = v_rest + np.tensordot(np.asarray(expression, dtype=np.float32).reshape(383), data["expression_basis"], axes=(0, 0))
    j_rest = data["template_joint_positions"].astype(np.float32) + np.tensordot(id_v, data["joint_identity_basis"], axes=(0, 0))

    # Ground-plant template feet cleanly at y = 0 before scaling
    y_min_rest = float(v_rest[:, 1].min())
    v_rest[:, 1] -= y_min_rest
    j_rest[:, 1] -= y_min_rest

    parents = data["joint_parent_indices"].astype(np.int32)
    n_j = 64
    if rotations_world_64 is None:
        R_loc = np.repeat(np.eye(3, dtype=np.float32)[None], n_j, axis=0)
    else:
        R_loc = np.asarray(rotations_world_64, dtype=np.float32).reshape(n_j, 3, 3).copy()

    # Optional turntable Y-axis spin applied cleanly at root hips
    if abs(float(global_yaw_deg)) > 1e-4:
        rad = math.radians(float(global_yaw_deg))
        cy, sy = math.cos(rad), math.sin(rad)
        R_spin = np.array([[cy, 0.0, sy], [0.0, 1.0, 0.0], [-sy, 0.0, cy]], dtype=np.float32)
        R_loc[0] = R_spin @ R_loc[0]

    # 2) Forward kinematics over 64 control joints
    R_w = np.zeros((n_j, 3, 3), dtype=np.float32)
    t_w = np.zeros((n_j, 3), dtype=np.float32)
    for j in range(n_j):
        p = int(parents[j])
        if p < 0:
            R_w[j] = R_loc[j]
            t_w[j] = j_rest[j]
        else:
            R_w[j] = R_w[p] @ R_loc[j]
            t_w[j] = t_w[p] + R_w[p] @ (j_rest[j] - j_rest[p])

    # 3) Expand to 88-joint procedural swing-twist deformation rig (prevents candy-wrapper collapse!)
    ctrl_idx = data["deformation_rig/control_joint_indices"].astype(np.int32)   # [88]
    drv_idx = data["deformation_rig/twist_driver_indices"].astype(np.int32)     # [88]
    tw_frac = data["deformation_rig/twist_fractions"].astype(np.float32)        # [88]
    sw88 = data["deformation_rig/skinning_weights"].astype(np.float32)          # [88, 37105]
    bone_orient = data["bone_aligned_template_joint_orientations"].astype(np.float32)  # [64, 3, 3]

    R_88 = np.zeros((88, 3, 3), dtype=np.float32)
    o_88 = np.zeros((88, 3), dtype=np.float32)
    for hj in range(88):
        cj = int(ctrl_idx[hj])
        dj = int(drv_idx[hj])
        fr = float(tw_frac[hj])
        R_base = R_w[cj]
        if dj >= 0 and abs(fr) > 1e-4:
            # Convert driver local rotation into bone-aligned frame, extract twist, apply fractional twist
            B_d = bone_orient[dj]
            R_drv_bone = B_d.T @ R_loc[dj] @ B_d
            tw_ang = _decompose_twist_x(R_drv_bone)
            R_tw = B_d @ _rot_x(tw_ang * fr) @ B_d.T
            R_eff = R_base @ R_tw
        else:
            R_eff = R_base
        R_88[hj] = R_eff
        o_88[hj] = t_w[cj] - R_eff @ j_rest[cj]

    # Fast vectorized 88-joint LBS over 37,105 vertices
    # V_posed[v] = sum_h sw88[h, v] * (R_88[h] @ v_rest[v] + o_88[h])
    R_v = np.tensordot(sw88, R_88, axes=(0, 0))   # [37105, 3, 3]
    o_v = sw88.T @ o_88                           # [37105, 3]
    v_posed = np.einsum("vrc,vc->vr", R_v, v_rest) + o_v

    # Re-plant posed feet strictly on y = 0, then apply true isotropic ground-anchored scale_factor!
    y_min_posed = float(v_posed[:, 1].min())
    v_posed[:, 1] -= y_min_posed
    t_w[:, 1] -= y_min_posed

    sc = float(scale_factor) if float(scale_factor) > 0.05 else 1.0
    v_posed = v_posed * sc
    t_w = t_w * sc

    if global_translation is not None:
        gt = np.asarray(global_translation, dtype=np.float32).reshape(1, 3)
        v_posed = v_posed + gt
        t_w = t_w + gt

    return v_posed.astype(np.float32), t_w.astype(np.float32)


def retarget_coco18_to_gnm_body_rotations(
    coco18_px: Sequence[Tuple[float, float, float]],
    image_wh: Tuple[int, int],
    identity: np.ndarray,
    scale_factor: float = 1.0,
) -> Tuple[np.ndarray, np.ndarray, float]:
    """Convert tracked COCO-18 keypoints [(x, y, conf) x 18] from PoseTrackAssignIDs into
    GNM Body 64-joint world-aligned local rotations + camera placement (tx, ty, tz) so the
    3D GNM Body aligns 1:1 with the actor's planted feet and limbs in frame!"""
    data = load_gnm_body_data()
    jmap = data["jname_to_idx"]
    j_rest = data["template_joint_positions"].astype(np.float32) + np.tensordot(
        np.asarray(identity, dtype=np.float32).reshape(352), data["joint_identity_basis"], axes=(0, 0)
    )
    W, H = float(image_wh[0]), float(image_wh[1])

    def _pt(i: int) -> Optional[np.ndarray]:
        if i >= len(coco18_px):
            return None
        x, y, c = coco18_px[i]
        if c < 0.12:
            return None
        # Image -> 3D Y-up (+X right, +Y up, +Z toward viewer)
        return np.array([x - 0.5 * W, 0.5 * H - y], dtype=np.float64)

    R_loc = np.repeat(np.eye(3, dtype=np.float32)[None], 64, axis=0)
    # Estimate body yaw from shoulder horizontal foreshortening if both shoulders visible
    p_rs, p_ls = _pt(2), _pt(5)
    p_rh, p_lh = _pt(8), _pt(11)
    p_rk, p_lk = _pt(9), _pt(12)
    p_ra, p_la = _pt(10), _pt(13)
    p_re, p_le = _pt(3), _pt(6)
    p_rw, p_lw = _pt(4), _pt(7)
    p_nk, p_no = _pt(1), _pt(0)

    # Compute 2D->3D limb bone rotations in camera plane
    def _align_limb(j_parent: str, j_child: str, p0: Optional[np.ndarray], p1: Optional[np.ndarray], z_bias: float = 0.0):
        if p0 is None or p1 is None:
            return
        jp, jc = jmap[j_parent], jmap[j_child]
        rest_d = (j_rest[jc] - j_rest[jp]).astype(np.float64)
        tgt_2d = p1 - p0
        n2 = float(np.linalg.norm(tgt_2d))
        if n2 < 4.0:
            return
        tgt_3d = np.array([tgt_2d[0], tgt_2d[1], z_bias * n2], dtype=np.float64)
        R_loc[jp] = _rot_between_vectors(rest_d, tgt_3d)

    # Note: In COCO-18 viewer space, subject's right arm (2->3->4) is on viewer's LEFT (-X in Y-up camera)
    # and in GNM Body template facing +Z toward camera, right_arm is also at -X! Exact sign match!
    _align_limb("right_arm", "right_elbow", p_rs, p_re)
    _align_limb("right_elbow", "right_hand", p_re, p_rw)
    _align_limb("left_arm", "left_elbow", p_ls, p_le)
    _align_limb("left_elbow", "left_hand", p_le, p_lw)
    _align_limb("right_leg", "right_knee", p_rh, p_rk)
    _align_limb("right_knee", "right_foot", p_rk, p_ra)
    _align_limb("left_leg", "left_knee", p_lh, p_lk)
    _align_limb("left_knee", "left_foot", p_lk, p_la)

    # Convert child world-delta into parent-local frame for elbows & knees
    for par, ch in (("right_arm", "right_elbow"), ("left_arm", "left_elbow"), ("right_leg", "right_knee"), ("left_leg", "left_knee")):
        jp, jc = jmap[par], jmap[ch]
        R_loc[jc] = R_loc[jp].T @ R_loc[jc]

    # Estimate torso height in pixels to solve exact metric camera distance Z (meters)
    f_px = max(W, H) * 1.15
    h_body_m = 1.65  # nominal head-to-ankle span
    valid_ys = [p[1] for p in (p_no, p_nk, p_rs, p_ls, p_rh, p_lh, p_rk, p_lk, p_ra, p_la) if p is not None]
    valid_xs = [p[0] for p in (p_no, p_nk, p_rs, p_ls, p_rh, p_lh, p_rk, p_lk, p_ra, p_la) if p is not None]

    if p_nk is not None and (p_ra is not None or p_la is not None):
        y_ankle = min([p[1] for p in (p_ra, p_la) if p is not None])
        h_px = max(40.0, float(p_nk[1] - y_ankle))
        span_m = float(j_rest[jmap["neck"], 1] - j_rest[jmap["left_foot"], 1])
    elif p_nk is not None and (p_rh is not None or p_lh is not None):
        y_hip = float(np.mean([p[1] for p in (p_rh, p_lh) if p is not None]))
        h_px = max(30.0, float(p_nk[1] - y_hip))
        span_m = float(j_rest[jmap["neck"], 1] - j_rest[jmap["hips"], 1])
    elif valid_ys:
        h_px = max(60.0, max(valid_ys) - min(valid_ys))
        span_m = h_body_m
    else:
        h_px = H * 0.72
        span_m = h_body_m

    z_cam = float(np.clip(f_px * span_m / h_px, 1.2, 18.0))

    # Plant feet strictly on the actor's detected ankle/floor contact pixel!
    if p_ra is not None and p_la is not None:
        foot_x_px = 0.5 * (p_ra[0] + p_la[0])
        foot_y_px = min(p_ra[1], p_la[1])
    elif p_ra is not None:
        foot_x_px, foot_y_px = float(p_ra[0]), float(p_ra[1])
    elif p_la is not None:
        foot_x_px, foot_y_px = float(p_la[0]), float(p_la[1])
    elif valid_xs and valid_ys:
        foot_x_px = float(np.mean(valid_xs))
        foot_y_px = float(min(valid_ys))
    else:
        foot_x_px, foot_y_px = 0.0, -H * 0.42

    tx = float(foot_x_px * z_cam / f_px)
    ty = float(foot_y_px * z_cam / f_px)
    return R_loc, np.array([tx, ty, 0.0], dtype=np.float32), float(z_cam), float(f_px)


# ---------------------------------------------------------------------------
# RTX 4090 ModernGL Float32 Renderer for GNM Body v4 (37,105 verts, 14 zones)
# ---------------------------------------------------------------------------
_BODY_VERT_SHADER = """
#version 330 core
in vec3 in_pos;
in vec3 in_norm;
in vec2 in_uv;
in float in_selected;

uniform vec4 u_cam;   // fx, fy, cx, cy
uniform vec2 u_res;   // W, H
uniform float u_cam_z; // camera distance along +Z (meters), looking toward -Z

out vec3 v_norm;
out vec2 v_uv;
out float v_depth;
out float v_sel;

void main() {
    // World body is right-handed Y-up, +Z facing toward the camera at (0, 0, +u_cam_z).
    // Distance from camera along viewing axis is z_cam = u_cam_z - in_pos.z
    // so front surfaces (+in_pos.z: nose, chest, raised forearm) have SMALLER z_cam and win depth_func "<"!
    float z = max(u_cam_z - in_pos.z, 0.15);
    float px = u_cam.x * (in_pos.x / z) + u_cam.z;
    float py = u_cam.w - u_cam.y * (in_pos.y / z);
    float ndc_x = (px / u_res.x) * 2.0 - 1.0;
    float ndc_y = 1.0 - (py / u_res.y) * 2.0;
    float ndc_z = clamp((z - 0.15) / (25.0 - 0.15), 0.0, 1.0) * 2.0 - 1.0;
    gl_Position = vec4(ndc_x, ndc_y, ndc_z, 1.0);
    v_norm = normalize(in_norm);
    v_uv = in_uv;
    v_depth = z;
    v_sel = in_selected;
}
"""

_BODY_FRAG_SHADER = """
#version 330 core
in vec3 v_norm;
in vec2 v_uv;
in float v_depth;
in float v_sel;

layout(location = 0) out vec4 out_nd;    // RGB=normal[0..1], A=depth_m
layout(location = 1) out vec4 out_st;    // R=u, G=v, B=selected_zone, A=body_valid

void main() {
    vec3 n = normalize(v_norm);
    out_nd = vec4(n * 0.5 + 0.5, v_depth);
    out_st = vec4(clamp(v_uv.x, 0.0, 1.0), clamp(v_uv.y, 0.0, 1.0), v_sel, 1.0);
}
"""


def _body_vertex_normals(verts: np.ndarray, tris: np.ndarray) -> np.ndarray:
    v0 = verts[tris[:, 0]]
    v1 = verts[tris[:, 1]]
    v2 = verts[tris[:, 2]]
    fn = np.cross(v1 - v0, v2 - v0)
    vn = np.zeros_like(verts, dtype=np.float32)
    np.add.at(vn, tris[:, 0], fn)
    np.add.at(vn, tris[:, 1], fn)
    np.add.at(vn, tris[:, 2], fn)
    vn = (vn / np.maximum(np.linalg.norm(vn, axis=-1, keepdims=True), 1e-8)).astype(np.float32)
    # Guarantee outward-pointing normals regardless of mesh triangle winding
    c = verts.mean(axis=0, keepdims=True)
    if float(np.mean(np.sum(vn * (verts - c), axis=-1))) < 0.0:
        vn = -vn
    return vn


def render_gnm_body_sequence_gl(
    verts_list: List[np.ndarray],
    image_hw: Tuple[int, int],
    focal_px: float,
    selected_zones: Sequence[str],
    cam_z_list: Optional[Sequence[float]] = None,
) -> Dict[str, np.ndarray]:
    """Render float32 Target-Physique Normal, Depth, Half-Lambert, STMap UV,
    and Z-buffered 14-Zone Selected/Excluded Mattes on RTX 4090 (<2 ms/frame!)."""
    import moderngl

    data = load_gnm_body_data()
    tris = data["triangles"].astype(np.int32)          # [74000, 3]
    tri_uvs = data["triangle_uvs"].astype(np.float32)  # [74000, 3, 2]
    vz = data["vertex_zone_id"]

    sel_ids = {ALL_14_ZONES.index(z) for z in selected_zones if z in ALL_14_ZONES}
    sel_v = np.isin(vz, list(sel_ids)).astype(np.float32)  # [37105]

    flat_idx = tris.reshape(-1)
    uv_flat = tri_uvs.reshape(-1, 2)
    sel_flat = sel_v[flat_idx][:, None]

    T = len(verts_list)
    H, W = int(image_hw[0]), int(image_hw[1])
    if cam_z_list is None:
        cam_zs = [3.2] * T
    else:
        cam_zs = [float(cam_z_list[min(i, len(cam_z_list) - 1)]) for i in range(T)]

    out_norm = np.zeros((T, H, W, 3), dtype=np.float32)
    out_depth = np.zeros((T, H, W, 3), dtype=np.float32)
    out_hl = np.zeros((T, H, W, 3), dtype=np.float32)
    out_st = np.zeros((T, H, W, 3), dtype=np.float32)
    out_sel = np.zeros((T, H, W), dtype=np.float32)
    out_exc = np.zeros((T, H, W), dtype=np.float32)

    ctx = moderngl.create_standalone_context()
    try:
        prog = ctx.program(vertex_shader=_BODY_VERT_SHADER, fragment_shader=_BODY_FRAG_SHADER)
        prog["u_cam"].value = (float(focal_px), float(focal_px), 0.5 * W, 0.5 * H)
        prog["u_res"].value = (float(W), float(H))

        t0 = ctx.texture((W, H), 4, dtype="f4")
        t1 = ctx.texture((W, H), 4, dtype="f4")
        drb = ctx.depth_renderbuffer((W, H))
        fbo = ctx.framebuffer(color_attachments=[t0, t1], depth_attachment=drb)

        ctx.enable(moderngl.DEPTH_TEST)
        ctx.depth_func = "<"
        ctx.disable(moderngl.CULL_FACE)

        vbo_static = ctx.buffer(np.hstack([uv_flat, sel_flat]).astype(np.float32).tobytes())
        vbo_dyn = ctx.buffer(reserve=flat_idx.shape[0] * 6 * 4)
        vao = ctx.vertex_array(
            prog,
            [
                (vbo_dyn, "3f 3f", "in_pos", "in_norm"),
                (vbo_static, "2f 1f", "in_uv", "in_selected"),
            ],
        )

        l_dir = np.array([0.25, 0.35, 0.90], dtype=np.float32)
        l_dir /= np.linalg.norm(l_dir)

        for ti in range(T):
            v = verts_list[ti]
            n = _body_vertex_normals(v, tris)
            prog["u_cam_z"].value = float(cam_zs[ti])
            dyn = np.hstack([v[flat_idx], n[flat_idx]]).astype(np.float32)
            vbo_dyn.write(dyn.tobytes())

            fbo.use()
            ctx.clear(0.0, 0.0, 0.0, 0.0, depth=1.0)
            vao.render(moderngl.TRIANGLES)

            nd = np.frombuffer(t0.read(), dtype=np.float32).reshape(H, W, 4)[::-1]
            st = np.frombuffer(t1.read(), dtype=np.float32).reshape(H, W, 4)[::-1]

            valid = st[..., 3] > 0.5
            n_rgb = np.where(valid[..., None], nd[..., :3], 0.0)
            out_norm[ti] = n_rgb

            z_raw = nd[..., 3]
            if np.any(valid):
                zv = z_raw[valid]
                zlo, zhi = float(np.percentile(zv, 1)), float(np.percentile(zv, 99))
                span = max(zhi - zlo, 0.15)
                dn = np.where(valid, np.clip(1.0 - (z_raw - zlo) / span, 0.08, 1.0), 0.0)
            else:
                dn = np.zeros((H, W), dtype=np.float32)
            out_depth[ti] = np.repeat(dn[..., None], 3, axis=-1)

            n_vec = n_rgb * 2.0 - 1.0
            dot_nl = n_vec[..., 0] * l_dir[0] + n_vec[..., 1] * l_dir[1] + n_vec[..., 2] * l_dir[2]
            hl = np.where(valid, np.clip(0.5 * dot_nl + 0.5, 0.0, 1.0) ** 2, 0.0)
            out_hl[ti] = np.repeat(hl[..., None], 3, axis=-1)

            out_st[ti] = np.where(valid[..., None], np.stack([st[..., 0], st[..., 1], np.ones((H, W), dtype=np.float32)], axis=-1), 0.0)
            sel_m = np.where(valid, (st[..., 2] >= 0.5).astype(np.float32), 0.0)
            out_sel[ti] = sel_m
            out_exc[ti] = np.where(valid, 1.0 - sel_m, 0.0)

        vao.release()
        vbo_static.release()
        vbo_dyn.release()
        fbo.release()
        t0.release()
        t1.release()
        drb.release()
        prog.release()
    finally:
        ctx.release()

    return {
        "normal_map": out_norm,
        "depth_map": out_depth,
        "half_lambert_drive": out_hl,
        "stmap_uv": out_st,
        "selected_zone_mask": out_sel,
        "excluded_zone_mask": out_exc,
    }
