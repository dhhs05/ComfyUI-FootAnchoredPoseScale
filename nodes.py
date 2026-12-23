import copy
import json
import math
import re
import cv2
import numpy as np
import torch

try:
    from scipy.optimize import linear_sum_assignment as _scipy_lsa
except Exception:
    _scipy_lsa = None


def _img_frame_u8(images, t: int, target_w: int = None, target_h: int = None):
    """Extract a single frame [H, W, 3] uint8 from a ComfyUI IMAGE tensor without copying the whole clip."""
    if images is None:
        return None
    if images.ndim == 3:
        frame_t = images[:, :, :3]
    else:
        ti = max(0, min(int(t), int(images.shape[0]) - 1))
        frame_t = images[ti, :, :, :3]
    arr = frame_t.detach().cpu().numpy()
    u8 = np.clip(arr * 255.0, 0.0, 255.0).astype(np.uint8)
    if target_w is not None and target_h is not None and (u8.shape[1] != target_w or u8.shape[0] != target_h):
        u8 = cv2.resize(u8, (int(target_w), int(target_h)), interpolation=cv2.INTER_AREA)
    return u8


def _resolve_active_output_slots(unique_id, prompt, wired_outputs: str, num_slots: int) -> set:
    """Resolve active downstream output slot indices from ComfyUI's PROMPT graph or JS-synced wired_outputs."""
    all_slots = set(range(num_slots))
    if isinstance(prompt, dict) and len(prompt) > 0 and unique_id is not None:
        uid_str = str(unique_id)
        found = set()
        for node_def in prompt.values():
            if not isinstance(node_def, dict):
                continue
            ins = node_def.get("inputs")
            if not isinstance(ins, dict):
                continue
            for val in ins.values():
                if isinstance(val, (list, tuple)) and len(val) >= 2 and str(val[0]) == uid_str:
                    try:
                        slot = int(val[1])
                    except (TypeError, ValueError):
                        continue
                    if 0 <= slot < num_slots:
                        found.add(slot)
        return found
    s = str(wired_outputs or "").strip().lower()
    if not s:
        return all_slots
    if s == "all":
        return all_slots
    if s == "none":
        return set()
    parsed = set()
    for tok in re.split(r"[\s,;]+", s):
        if not tok:
            continue
        try:
            idx = int(tok)
        except ValueError:
            continue
        if 0 <= idx < num_slots:
            parsed.add(idx)
    return parsed


# Standard OpenPose COCO-18 limb connections (0-indexed) and RGB colors (matches controlnet_aux)
LIMB_SEQ = [
    (1, 2), (1, 5), (2, 3), (3, 4), (5, 6), (6, 7),
    (1, 8), (8, 9), (9, 10), (1, 11), (11, 12), (12, 13),
    (1, 0), (0, 14), (14, 16), (0, 15), (15, 17),
]

LIMB_COLORS = [
    (255, 0, 0), (255, 85, 0), (255, 170, 0), (255, 255, 0),
    (170, 255, 0), (85, 255, 0), (0, 255, 0), (0, 255, 85),
    (0, 255, 170), (0, 255, 255), (0, 170, 255), (0, 85, 255),
    (0, 0, 255), (85, 0, 255), (170, 0, 255), (255, 0, 255),
    (255, 0, 170), (255, 0, 85),
]

HAND_EDGES = [
    (0, 1), (1, 2), (2, 3), (3, 4),
    (0, 5), (5, 6), (6, 7), (7, 8),
    (0, 9), (9, 10), (10, 11), (11, 12),
    (0, 13), (13, 14), (14, 15), (15, 16),
    (0, 17), (17, 18), (18, 19), (19, 20),
]

# High-contrast track preview colors (RGB) & names
TRACK_PALETTE = [
    ((45, 212, 191), "Cyan"),
    ((251, 146, 60), "Orange"),
    ((163, 230, 53), "Lime"),
    ((232, 121, 249), "Magenta"),
    ((250, 204, 21), "Yellow"),
    ((56, 189, 248), "Sky"),
    ((248, 113, 113), "Coral"),
    ((167, 139, 250), "Violet"),
    ((52, 211, 153), "Mint"),
    ((244, 114, 182), "Pink"),
    ((129, 140, 248), "Indigo"),
    ((253, 186, 116), "Peach"),
]

TORSO_JOINT_IDS = {1, 2, 5, 8, 11}


# ---------------------------------------------------------------------------
# Shared Keypoint, Geometry & Assignment Helpers
# ---------------------------------------------------------------------------

def _is_normalized(kps, width, height):
    if not kps or width <= 2 or height <= 2:
        return False
    xs = [kps[i] for i in range(0, len(kps) - 2, 3) if kps[i + 2] > 0.05]
    ys = [kps[i + 1] for i in range(0, len(kps) - 2, 3) if kps[i + 2] > 0.05]
    if not xs:
        return False
    return max(max(abs(v) for v in xs), max(abs(v) for v in ys)) <= 2.0


def _to_pixels(kps, width, height):
    if not kps:
        return [], False
    norm = _is_normalized(kps, width, height)
    out = []
    for i in range(0, len(kps) - 2, 3):
        x, y, c = float(kps[i]), float(kps[i + 1]), float(kps[i + 2])
        if norm:
            x *= width
            y *= height
        out.append((x, y, c))
    return out, norm


def _from_pixels(pts, width, height, norm):
    flat = []
    inv_w = (1.0 / width) if (norm and width > 0) else 1.0
    inv_h = (1.0 / height) if (norm and height > 0) else 1.0
    for x, y, c in pts:
        flat.extend([float(x * inv_w), float(y * inv_h), float(c)])
    return flat


def _hsv_to_rgb_255(h_norm):
    hsv = np.uint8([[[int((h_norm % 1.0) * 179), 255, 255]]])
    rgb = cv2.cvtColor(hsv, cv2.COLOR_HSV2RGB)[0, 0]
    return int(rgb[0]), int(rgb[1]), int(rgb[2])


def _person_bbox_and_center(person, width, height):
    pts, _ = _to_pixels(person.get("pose_keypoints_2d") or [], width, height)
    valid_pts = [(x, y, c, idx) for idx, (x, y, c) in enumerate(pts) if c > 0.1]
    if not valid_pts:
        return [0.0, 0.0, 0.0, 0.0], (width * 0.5, height * 0.5), 1.0, pts

    xs = [p[0] for p in valid_pts]
    ys = [p[1] for p in valid_pts]
    x1, x2 = min(xs), max(xs)
    y1, y2 = min(ys), max(ys)
    bw = max(8.0, x2 - x1)
    bh = max(8.0, y2 - y1)
    pad_x = bw * 0.12
    pad_y = bh * 0.08
    bbox = [
        max(0.0, x1 - pad_x),
        max(0.0, y1 - pad_y),
        min(float(width), x2 + pad_x),
        min(float(height), y2 + pad_y),
    ]

    torso_pts = [(p[0], p[1]) for p in valid_pts if p[3] in TORSO_JOINT_IDS]
    if torso_pts:
        cx = float(np.mean([p[0] for p in torso_pts]))
        cy = float(np.mean([p[1] for p in torso_pts]))
    else:
        cx = 0.5 * (x1 + x2)
        cy = 0.5 * (y1 + y2)

    return bbox, (cx, cy), max(bh, 16.0), pts


def _bbox_iou(b1, b2):
    ix1 = max(b1[0], b2[0])
    iy1 = max(b1[1], b2[1])
    ix2 = min(b1[2], b2[2])
    iy2 = min(b1[3], b2[3])
    iw = max(0.0, ix2 - ix1)
    ih = max(0.0, iy2 - iy1)
    inter = iw * ih
    if inter <= 0.0:
        return 0.0
    a1 = max(1.0, (b1[2] - b1[0]) * (b1[3] - b1[1]))
    a2 = max(1.0, (b2[2] - b2[0]) * (b2[3] - b2[1]))
    return float(inter / max(1e-6, a1 + a2 - inter))


def _torso_hsv_hist(img_rgb_u8, bbox, pts):
    if img_rgb_u8 is None:
        return None
    ih, iw = img_rgb_u8.shape[:2]
    torso = [(pts[i][0], pts[i][1]) for i in TORSO_JOINT_IDS if i < len(pts) and pts[i][2] > 0.1]
    if len(torso) >= 2:
        xs = [p[0] for p in torso]
        ys = [p[1] for p in torso]
        x1 = int(max(0, math.floor(min(xs))))
        x2 = int(min(iw, math.ceil(max(xs))))
        y1 = int(max(0, math.floor(min(ys))))
        y2 = int(min(ih, math.ceil(max(ys))))
    else:
        bx1, by1, bx2, by2 = bbox
        bw, bh = bx2 - bx1, by2 - by1
        x1 = int(max(0, bx1 + bw * 0.25))
        x2 = int(min(iw, bx2 - bw * 0.25))
        y1 = int(max(0, by1 + bh * 0.18))
        y2 = int(min(ih, by1 + bh * 0.58))

    if (x2 - x1) < 4 or (y2 - y1) < 4:
        return None
    crop = img_rgb_u8[y1:y2, x1:x2]
    hsv = cv2.cvtColor(crop, cv2.COLOR_RGB2HSV)
    hist = cv2.calcHist([hsv], [0, 1], None, [16, 8], [0, 180, 0, 256])
    cv2.normalize(hist, hist, alpha=1.0, norm_type=cv2.NORM_L1)
    return hist.astype(np.float32)


def _assign_linear(cost_matrix):
    """Optimal 1-to-1 assignment (uses SciPy Hungarian if available, greedy fallback otherwise)."""
    n_rows, n_cols = cost_matrix.shape
    if n_rows == 0 or n_cols == 0:
        return [], []
    if _scipy_lsa is not None:
        r, c = _scipy_lsa(cost_matrix)
        return list(r), list(c)

    # Fallback: iterative lowest-cost unique assignment
    pairs = []
    flat_idx = np.argsort(cost_matrix, axis=None)
    used_r, used_c = set(), set()
    for idx in flat_idx:
        r = int(idx // n_cols)
        c = int(idx % n_cols)
        if r not in used_r and c not in used_c:
            used_r.add(r)
            used_c.add(c)
            pairs.append((r, c))
            if len(pairs) >= min(n_rows, n_cols):
                break
    return [p[0] for p in pairs], [p[1] for p in pairs]


def _parse_indices(indices_str, available_ids):
    s = (indices_str or "").strip().lower()
    if not s:
        return set()
    if s in ("all", "*"):
        return set(available_ids)
    out = set()
    for tok in s.replace(";", ",").replace(" ", ",").split(","):
        tok = tok.strip()
        if not tok:
            continue
        if "-" in tok:
            parts = tok.split("-", 1)
            try:
                a, b = int(parts[0].strip()), int(parts[1].strip())
                for v in range(min(a, b), max(a, b) + 1):
                    out.add(v)
            except ValueError:
                continue
        else:
            try:
                out.add(int(tok))
            except ValueError:
                continue
    return out


def _mask_bbox_and_bottom(mask_2d):
    ys, xs = np.where(mask_2d > 0.35)
    if len(ys) == 0:
        return None, None
    x1, x2 = float(xs.min()), float(xs.max())
    y1, y2 = float(ys.min()), float(ys.max())
    band = ys >= (y2 - max(4.0, (y2 - y1) * 0.05))
    x_mid = float(np.mean(xs[band])) if np.any(band) else float(np.mean(xs))
    return [x1, y1, x2, y2], (x_mid, y2)


def _mask_centroid(mask_2d):
    ys, xs = np.where(mask_2d > 0.35)
    if len(ys) == 0:
        return None
    w_pix = mask_2d[ys, xs].astype(np.float64)
    w_sum = float(w_pix.sum())
    if w_sum <= 1e-6:
        return (float(np.mean(xs)), float(np.mean(ys)))
    return (float(np.sum(xs * w_pix) / w_sum), float(np.sum(ys * w_pix) / w_sum))


def _score_person_against_mask(person, mask_2d, width, height, prev_center=None):
    """4-signal VFX score: 3x torso weighting + inside fraction + bbox IoU + temporal proximity."""
    mh, mw = mask_2d.shape
    m_bbox_m, _ = _mask_bbox_and_bottom(mask_2d)
    if m_bbox_m is None:
        return -1.0, None

    sx_to_m = mw / max(1.0, float(width))
    sy_to_m = mh / max(1.0, float(height))
    m_bbox = [
        m_bbox_m[0] / max(1e-6, sx_to_m),
        m_bbox_m[1] / max(1e-6, sy_to_m),
        m_bbox_m[2] / max(1e-6, sx_to_m),
        m_bbox_m[3] / max(1e-6, sy_to_m),
    ]

    p_bbox, center, bh, pts = _person_bbox_and_center(person, width, height)
    inside_w = 0.0
    total_w = 0.0
    inside_count = 0

    for idx, (x, y, c) in enumerate(pts):
        if c <= 0.1:
            continue
        w_joint = 3.0 if idx in TORSO_JOINT_IDS else 1.0
        total_w += w_joint * c
        mx = int(round(x * sx_to_m))
        my = int(round(y * sy_to_m))
        if 0 <= mx < mw and 0 <= my < mh:
            y0, y1 = max(0, my - 2), min(mh, my + 3)
            x0, x1 = max(0, mx - 2), min(mw, mx + 3)
            if float(mask_2d[y0:y1, x0:x1].max()) > 0.35:
                inside_w += w_joint * c
                inside_count += 1

    if inside_count < 3 or total_w <= 0.0:
        return -1.0, center

    inside_ratio = inside_w / total_w
    iou = _bbox_iou(p_bbox, m_bbox)
    if inside_ratio < 0.35 or iou < 0.15:
        return -1.0, center

    score = 0.55 * inside_ratio + 0.45 * iou
    if prev_center is not None:
        dist = math.hypot(center[0] - prev_center[0], center[1] - prev_center[1])
        prox = max(0.0, 1.0 - dist / max(1.0, bh * 1.5))
        score += 0.18 * prox
    return float(score), center


def _compute_anchor(person, mask_2d, width, height, anchor_mode):
    pts, _ = _to_pixels(person.get("pose_keypoints_2d") or [], width, height) if person else ([], False)

    def valid(idx):
        return idx < len(pts) and pts[idx][2] > 0.1

    mask_anchor = None
    if mask_2d is not None:
        mh, mw = mask_2d.shape
        _, mask_bot = _mask_bbox_and_bottom(mask_2d)
        if mask_bot is not None:
            mask_anchor = (
                mask_bot[0] * (width / max(1.0, float(mw))),
                mask_bot[1] * (height / max(1.0, float(mh))),
            )

    if mask_anchor is None:
        if person is not None:
            p_bbox, center, _, _ = _person_bbox_and_center(person, width, height)
            mask_anchor = (center[0], p_bbox[3])
        else:
            mask_anchor = (width * 0.5, float(height - 1))

    if anchor_mode == "mask_bottom":
        return mask_anchor

    if anchor_mode == "virtual_torso_waist_up":
        has_neck = valid(1)
        has_rh = valid(8)
        has_lh = valid(11)
        if has_neck and (has_rh or has_lh):
            if has_rh and has_lh:
                xh = 0.5 * (pts[8][0] + pts[11][0])
                yh = 0.5 * (pts[8][1] + pts[11][1])
            elif has_rh:
                xh, yh = pts[8][0], pts[8][1]
            else:
                xh, yh = pts[11][0], pts[11][1]
            torso_h = max(10.0, yh - pts[1][1])
            return (xh, yh + 1.85 * torso_h)
        return (mask_anchor[0], float(height))

    # Default: planted_ankle (lowest/planted foot prevents bounce while walking)
    has_ra = valid(10)
    has_la = valid(13)
    if has_ra and has_la:
        xf = 0.5 * (pts[10][0] + pts[13][0])
        yf = max(pts[10][1], pts[13][1])
        return (xf, yf)
    if has_ra:
        return (pts[10][0], pts[10][1])
    if has_la:
        return (pts[13][0], pts[13][1])
    return mask_anchor


def _smooth_anchors(anchors, radius):
    n = len(anchors)
    if n <= 1 or radius <= 0:
        return anchors
    xs = np.array([a[0] for a in anchors], dtype=np.float64)
    ys = np.array([a[1] for a in anchors], dtype=np.float64)
    sigma = max(0.75, radius * 0.6)
    offsets = np.arange(-radius, radius + 1, dtype=np.float64)
    weights = np.exp(-0.5 * (offsets / sigma) ** 2)
    weights /= weights.sum()

    def _conv(arr):
        pad = np.pad(arr, (radius, radius), mode="edge")
        return np.convolve(pad, weights, mode="valid")

    sxs = _conv(xs)
    sys_ = _conv(ys)
    return [(float(sxs[i]), float(sys_[i])) for i in range(n)]


def _scale_keypoint_list(kps, xf, yf, scale, width, height):
    if not kps:
        return kps
    pts, norm = _to_pixels(kps, width, height)
    scaled = []
    for x, y, c in pts:
        if c > 0.0:
            scaled.append((xf + scale * (x - xf), yf + scale * (y - yf), c))
        else:
            scaled.append((x, y, c))
    return _from_pixels(scaled, width, height, norm)


def _remap_person_canvas(person, src_w, src_h, dst_w, dst_h):
    """Vector-remap all keypoint channels from (src_w, src_h) to (dst_w, dst_h) without raster blur."""
    if src_w == dst_w and src_h == dst_h:
        return person
    sx = float(dst_w) / max(1.0, float(src_w))
    sy = float(dst_h) / max(1.0, float(src_h))
    out = copy.deepcopy(person)
    for key in ("pose_keypoints_2d", "face_keypoints_2d", "hand_left_keypoints_2d", "hand_right_keypoints_2d"):
        kps = out.get(key)
        if not kps:
            continue
        pts, norm = _to_pixels(kps, src_w, src_h)
        remapped = [(x * sx, y * sy, c) for (x, y, c) in pts]
        out[key] = _from_pixels(remapped, dst_w, dst_h, norm)
    return out


def _render_openpose_frame(people, width, height, draw_body=True, draw_hand=True, draw_face=True):
    canvas = np.zeros((height, width, 3), dtype=np.uint8)
    stickwidth = max(2, int(round(min(width, height) / 180.0)))
    joint_r = max(2, stickwidth)

    for person in people:
        if draw_body:
            pts, _ = _to_pixels(person.get("pose_keypoints_2d") or [], width, height)
            for idx, (a, b) in enumerate(LIMB_SEQ):
                if a < len(pts) and b < len(pts) and pts[a][2] > 0.1 and pts[b][2] > 0.1:
                    x1, y1, _ = pts[a]
                    x2, y2, _ = pts[b]
                    mx, my = (x1 + x2) * 0.5, (y1 + y2) * 0.5
                    length = math.hypot(x1 - x2, y1 - y2)
                    if length < 1.0:
                        continue
                    angle = math.degrees(math.atan2(y1 - y2, x1 - x2))
                    poly = cv2.ellipse2Poly(
                        (int(round(mx)), int(round(my))),
                        (int(round(length * 0.5)), stickwidth),
                        int(round(angle)), 0, 360, 1,
                    )
                    col = LIMB_COLORS[idx % len(LIMB_COLORS)]
                    cv2.fillConvexPoly(canvas, poly, tuple(int(v * 0.6) for v in col))
            for idx, (x, y, c) in enumerate(pts):
                if c > 0.1:
                    col = LIMB_COLORS[idx % len(LIMB_COLORS)]
                    cv2.circle(canvas, (int(round(x)), int(round(y))), joint_r, col, thickness=-1)

        if draw_hand:
            for key in ("hand_left_keypoints_2d", "hand_right_keypoints_2d"):
                hpts, _ = _to_pixels(person.get(key) or [], width, height)
                if not hpts:
                    continue
                for e_idx, (a, b) in enumerate(HAND_EDGES):
                    if a < len(hpts) and b < len(hpts) and hpts[a][2] > 0.1 and hpts[b][2] > 0.1:
                        p1 = (int(round(hpts[a][0])), int(round(hpts[a][1])))
                        p2 = (int(round(hpts[b][0])), int(round(hpts[b][1])))
                        col = _hsv_to_rgb_255(e_idx / float(len(HAND_EDGES)))
                        cv2.line(canvas, p1, p2, col, max(1, stickwidth // 2))
                for x, y, c in hpts:
                    if c > 0.1:
                        cv2.circle(canvas, (int(round(x)), int(round(y))), max(2, joint_r - 1), (0, 0, 255), thickness=-1)

        if draw_face:
            fpts, _ = _to_pixels(person.get("face_keypoints_2d") or [], width, height)
            for x, y, c in fpts:
                if c > 0.1:
                    cv2.circle(canvas, (int(round(x)), int(round(y))), max(1, joint_r - 1), (255, 255, 255), thickness=-1)

    return canvas


def _format_track_summary(track_data):
    tracks = track_data.get("tracks") or {}
    if not tracks:
        return "No tracked people found."
    lines = []
    for tid in sorted(tracks.keys()):
        info = tracks[tid]
        f_list = info.get("frames") or []
        span = f"{f_list[0]}-{f_list[-1]}" if f_list else "none"
        lines.append(
            f"ID {tid} ({info.get('color_name', 'Color')}): "
            f"{len(f_list)}f [{span}] · avg h={int(round(info.get('avg_height', 0)))}px · x={int(round(info.get('avg_x', 0)))}px"
        )
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Node 1: PoseTrackAssignIDs (Multi-Person Persistent Tracker)
# ---------------------------------------------------------------------------

class PoseTrackAssignIDs:
    CATEGORY = "Pose Track & Scale"
    DESCRIPTION = (
        "Turns frame-by-frame DWPreprocessor poses into temporally consistent "
        "person tracks (ID 0, ID 1, ID 2...) so crowd or multi-actor shots "
        "never swap indices mid-clip. Matches people across frames using "
        "constant-velocity prediction, normalized skeleton joint distance, "
        "bounding-box overlap, body-height consistency, and optional torso "
        "HSV color Re-ID when source images are wired in. Survives brief "
        "occlusions up to max_lost_frames and filters stray flicker detections "
        "shorter than min_track_frames. Three ID orderings: largest_first puts "
        "the biggest foreground person at ID 0, left_to_right orders across "
        "the frame, and longest_first puts whoever stays visible longest first. "
        "Tracking runs once and caches POSE_TRACK_DATA, so changing target ID "
        "or scale downstream skips re-tracking."
    )
    SEARCH_ALIASES = [
        "pose track",
        "track pose",
        "dwpose track",
        "assign ids",
        "multi person pose",
        "pose id",
        "foot scale",
    ]

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "pose_keypoint": (
                    "POSE_KEYPOINT",
                    {
                        "tooltip": (
                            "Frame-by-frame POSE_KEYPOINT list from "
                            "DWPreprocessor (slot 1). Raw detections have "
                            "unstable person ordering; this node tracks each "
                            "person into a persistent ID."
                        )
                    },
                ),
                "max_lost_frames": (
                    "INT",
                    {
                        "default": 15,
                        "min": 0,
                        "max": 300,
                        "step": 1,
                        "tooltip": (
                            "How many frames a track stays alive while a "
                            "person is occluded or briefly missed before "
                            "closing. Higher values bridge longer crossings; "
                            "0 closes a track the first frame it disappears."
                        ),
                    },
                ),
                "min_track_frames": (
                    "INT",
                    {
                        "default": 3,
                        "min": 1,
                        "max": 120,
                        "step": 1,
                        "tooltip": (
                            "Minimum total frames a person must appear to "
                            "keep a track ID. Filters 1-2 frame false "
                            "positives and background flicker; 1 keeps every "
                            "detection."
                        ),
                    },
                ),
                "match_threshold": (
                    "FLOAT",
                    {
                        "default": 0.65,
                        "min": 0.20,
                        "max": 0.95,
                        "step": 0.05,
                        "tooltip": (
                            "Maximum matching cost (0 to 1) allowed to link "
                            "a detection to an existing track. Lower values "
                            "are stricter and avoid ID swaps when people "
                            "cross tightly; higher values stay locked through "
                            "fast camera whips or large jumps."
                        ),
                    },
                ),
                "sort_ids_by": (
                    ["largest_first", "left_to_right", "longest_first"],
                    {
                        "default": "largest_first",
                        "tooltip": (
                            "How clean IDs (0, 1, 2...) are numbered after "
                            "tracking finishes. largest_first: tallest "
                            "average skeleton is ID 0 (best for hero "
                            "foreground actors). left_to_right: ordered from "
                            "left edge to right edge. longest_first: person "
                            "on screen for the most frames is ID 0."
                        ),
                    },
                ),
                "use_color_reid": (
                    "BOOLEAN",
                    {
                        "default": True,
                        "tooltip": (
                            "When source images are connected, compares each "
                            "person's torso HSV clothing color histogram to "
                            "prevent ID swaps when two people cross paths. "
                            "Ignored when images is not wired."
                        ),
                    },
                ),
            },
            "optional": {
                "images": (
                    "IMAGE",
                    {
                        "tooltip": (
                            "Optional source video batch (same frame count as "
                            "pose_keypoint). Enables torso color Re-ID so "
                            "overlapping actors keep distinct IDs through "
                            "crossings."
                        )
                    },
                ),
            },
        }

    RETURN_TYPES = ("POSE_TRACK_DATA", "STRING")
    RETURN_NAMES = ("pose_track_data", "track_summary")
    OUTPUT_TOOLTIPS = (
        "Cached multi-person track bundle with persistent IDs and bounding boxes. Wire into Pose Track Preview and Foot-Anchored Pose & Mask Scale.",
        "Readable line-by-line summary of every tracked ID, its preview color, frame span, average height, and horizontal position.",
    )
    FUNCTION = "track_poses"

    def track_poses(
        self,
        pose_keypoint,
        max_lost_frames=15,
        min_track_frames=3,
        match_threshold=0.65,
        sort_ids_by="largest_first",
        use_color_reid=True,
        images=None,
    ):
        kps_list = copy.deepcopy(pose_keypoint) if isinstance(pose_keypoint, list) else [copy.deepcopy(pose_keypoint)]
        num_frames = len(kps_list)
        use_img = (images is not None) and bool(use_color_reid)
        img_h = int(images.shape[1] if images.ndim == 4 else images.shape[0]) if use_img else 512
        img_w = int(images.shape[2] if images.ndim == 4 else images.shape[1]) if use_img else 512

        first_dict = kps_list[0] if kps_list else {}
        canvas_w = int(first_dict.get("canvas_width") or img_w)
        canvas_h = int(first_dict.get("canvas_height") or img_h)

        active_tracks = {}  # raw_id -> state dict
        all_tracks = {}     # raw_id -> metadata accumulators
        raw_frame_assign = [[] for _ in range(num_frames)]
        next_raw_id = 0

        for t in range(num_frames):
            fdict = kps_list[t] or {}
            w = int(fdict.get("canvas_width") or canvas_w)
            h = int(fdict.get("canvas_height") or canvas_h)
            people = fdict.get("people") or []
            frame_rgb = _img_frame_u8(images, t, w, h) if use_img else None

            # Extract detection features
            dets = []
            for person in people:
                bbox, center, bh, pts = _person_bbox_and_center(person, w, h)
                hist = _torso_hsv_hist(frame_rgb, bbox, pts) if frame_rgb is not None else None
                dets.append({
                    "person": person,
                    "bbox": bbox,
                    "center": center,
                    "bh": bh,
                    "pts": pts,
                    "hist": hist,
                })

            # Expire stale tracks
            stale = [rid for rid, st in active_tracks.items() if (t - st["last_frame"]) > max_lost_frames]
            for rid in stale:
                del active_tracks[rid]

            track_ids = list(active_tracks.keys())
            matched_det_indices = set()

            if track_ids and dets:
                cost = np.full((len(track_ids), len(dets)), 1.5, dtype=np.float32)
                for r, rid in enumerate(track_ids):
                    st = active_tracks[rid]
                    dt = max(1, t - st["last_frame"])
                    vx, vy = st["vel"]
                    # Constant-velocity prediction (damped over longer occlusions)
                    damp = 0.85 ** (dt - 1)
                    pred_dx = vx * dt * damp
                    pred_dy = vy * dt * damp
                    pb = st["bbox"]
                    pred_bbox = [pb[0] + pred_dx, pb[1] + pred_dy, pb[2] + pred_dx, pb[3] + pred_dy]

                    for c_idx, det in enumerate(dets):
                        # 1. Normalized joint distance (OKS proxy)
                        dists = []
                        t_pts = st["pts"]
                        d_pts = det["pts"]
                        n_j = min(len(t_pts), len(d_pts))
                        for j in range(n_j):
                            if t_pts[j][2] > 0.1 and d_pts[j][2] > 0.1:
                                px = t_pts[j][0] + pred_dx
                                py = t_pts[j][1] + pred_dy
                                dists.append(math.hypot(d_pts[j][0] - px, d_pts[j][1] - py))
                        norm_scale = max(24.0, 0.45 * max(st["bh"], det["bh"]))
                        if dists:
                            d_oks = min(1.0, float(np.mean(dists)) / (1.5 * norm_scale))
                        else:
                            pcx, pcy = st["center"][0] + pred_dx, st["center"][1] + pred_dy
                            d_oks = min(1.0, math.hypot(det["center"][0] - pcx, det["center"][1] - pcy) / (2.0 * norm_scale))

                        # 2. BBox IoU cost
                        d_iou = 1.0 - _bbox_iou(pred_bbox, det["bbox"])

                        # 3. Scale consistency cost
                        ratio = det["bh"] / max(1.0, st["bh"])
                        d_scale = min(1.0, abs(math.log(max(1e-3, ratio))) / 0.8)

                        # 4. Optional torso HSV Re-ID cost
                        if st["hist"] is not None and det["hist"] is not None:
                            d_col = float(np.clip(cv2.compareHist(st["hist"], det["hist"], cv2.HISTCMP_BHATTACHARYYA), 0.0, 1.0))
                            total_c = 0.42 * d_oks + 0.25 * d_iou + 0.13 * d_scale + 0.20 * d_col
                        else:
                            total_c = 0.52 * d_oks + 0.30 * d_iou + 0.18 * d_scale

                        cost[r, c_idx] = total_c

                row_ind, col_ind = _assign_linear(cost)
                for r, c_idx in zip(row_ind, col_ind):
                    if cost[r, c_idx] <= match_threshold:
                        rid = track_ids[r]
                        det = dets[c_idx]
                        st = active_tracks[rid]
                        dt = max(1, t - st["last_frame"])
                        new_vx = (det["center"][0] - st["center"][0]) / float(dt)
                        new_vy = (det["center"][1] - st["center"][1]) / float(dt)
                        st["vel"] = (0.6 * st["vel"][0] + 0.4 * new_vx, 0.6 * st["vel"][1] + 0.4 * new_vy)
                        st["bbox"] = det["bbox"]
                        st["center"] = det["center"]
                        st["bh"] = det["bh"]
                        st["pts"] = det["pts"]
                        st["last_frame"] = t
                        if det["hist"] is not None:
                            st["hist"] = (0.85 * st["hist"] + 0.15 * det["hist"]) if st["hist"] is not None else det["hist"]

                        all_tracks[rid]["frames"].append(t)
                        all_tracks[rid]["heights"].append(det["bh"])
                        all_tracks[rid]["xs"].append(det["center"][0])
                        raw_frame_assign[t].append((rid, det["person"], det["bbox"]))
                        matched_det_indices.add(c_idx)

            # Spawn new tracks for unmatched detections
            for c_idx, det in enumerate(dets):
                if c_idx in matched_det_indices:
                    continue
                rid = next_raw_id
                next_raw_id += 1
                active_tracks[rid] = {
                    "bbox": det["bbox"],
                    "center": det["center"],
                    "vel": (0.0, 0.0),
                    "bh": det["bh"],
                    "pts": det["pts"],
                    "hist": det["hist"],
                    "last_frame": t,
                }
                all_tracks[rid] = {
                    "frames": [t],
                    "heights": [det["bh"]],
                    "xs": [det["center"][0]],
                }
                raw_frame_assign[t].append((rid, det["person"], det["bbox"]))

        # Filter short flicker tracks & assign clean deterministic IDs (0, 1, 2, ...)
        kept_rids = [rid for rid, info in all_tracks.items() if len(info["frames"]) >= min_track_frames]
        if not kept_rids and all_tracks:
            kept_rids = list(all_tracks.keys())

        if sort_ids_by == "left_to_right":
            kept_rids.sort(key=lambda r: float(np.mean(all_tracks[r]["xs"])))
        elif sort_ids_by == "longest_first":
            kept_rids.sort(key=lambda r: (-len(all_tracks[r]["frames"]), -float(np.mean(all_tracks[r]["heights"]))))
        else:  # largest_first
            kept_rids.sort(key=lambda r: (-float(np.mean(all_tracks[r]["heights"])), float(np.mean(all_tracks[r]["xs"]))))

        rid_to_clean = {rid: new_id for new_id, rid in enumerate(kept_rids)}

        clean_tracks = {}
        for rid, cid in rid_to_clean.items():
            info = all_tracks[rid]
            col_rgb, col_name = TRACK_PALETTE[cid % len(TRACK_PALETTE)]
            clean_tracks[cid] = {
                "id": cid,
                "color_rgb": col_rgb,
                "color_name": col_name,
                "frames": info["frames"],
                "avg_height": float(np.mean(info["heights"])),
                "avg_x": float(np.mean(info["xs"])),
            }

        clean_frames = []
        for t in range(num_frames):
            fdict = kps_list[t] or {}
            w = int(fdict.get("canvas_width") or canvas_w)
            h = int(fdict.get("canvas_height") or canvas_h)
            people_out = []
            for rid, person, bbox in raw_frame_assign[t]:
                if rid not in rid_to_clean:
                    continue
                p_copy = copy.deepcopy(person)
                p_copy["track_id"] = rid_to_clean[rid]
                p_copy["bbox"] = bbox
                people_out.append(p_copy)
            people_out.sort(key=lambda p: p["track_id"])
            clean_frames.append({"canvas_width": w, "canvas_height": h, "people": people_out})

        track_data = {
            "canvas_width": canvas_w,
            "canvas_height": canvas_h,
            "num_frames": num_frames,
            "tracks": clean_tracks,
            "frames": clean_frames,
        }
        return (track_data, _format_track_summary(track_data))


# ---------------------------------------------------------------------------
# Node 2: PoseTrackPreview (Color-Coded ID Overlay Preview like SAM3 Preview)
# ---------------------------------------------------------------------------

class PoseTrackPreview:
    CATEGORY = "Pose Track & Scale"
    DESCRIPTION = (
        "Draws color-coded skeletons, bounding boxes, and readable ID 0 / ID 1 "
        "/ ID 2 badges over your source video (or a dark canvas when images is "
        "unwired) so you can confirm which track ID belongs to which person "
        "before scaling. Toggle Skeleton, BBox, and ID Tags independently, "
        "adjust overlay Opacity, or pick one or more Highlight Track IDs to "
        "dim everyone else to 30% for fast verification. Also outputs a "
        "track_summary text readout for ShowText."
    )
    SEARCH_ALIASES = [
        "pose track preview",
        "track preview",
        "pose id preview",
        "id overlay",
        "dwpose preview",
    ]

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "pose_track_data": (
                    "POSE_TRACK_DATA",
                    {
                        "tooltip": (
                            "Tracked pose bundle from Pose Track Assign IDs."
                        )
                    },
                ),
                "opacity": (
                    "FLOAT",
                    {
                        "default": 0.75,
                        "min": 0.10,
                        "max": 1.00,
                        "step": 0.05,
                        "tooltip": (
                            "Blend strength of the colored skeleton, box, and "
                            "ID tag overlay over the background video (1.0 is "
                            "solid overlay)."
                        ),
                    },
                ),
                "show_skeleton": (
                    "BOOLEAN",
                    {
                        "default": True,
                        "tooltip": (
                            "Draw each person's body limbs and joints in "
                            "their assigned track color."
                        ),
                    },
                ),
                "show_bbox": (
                    "BOOLEAN",
                    {
                        "default": True,
                        "tooltip": (
                            "Draw a color-coded bounding rectangle around "
                            "each tracked person."
                        ),
                    },
                ),
                "show_id_label": (
                    "BOOLEAN",
                    {
                        "default": True,
                        "tooltip": (
                            "Draw a high-contrast ID badge (ID 0, ID 1, ...) "
                            "above each person's bounding box."
                        ),
                    },
                ),
                "highlight_indices": (
                    "STRING",
                    {
                        "default": "",
                        "tooltip": (
                            "Leave empty to show all tracks at full "
                            "brightness, or enter one or more IDs (e.g. '1' "
                            "or '0, 2') to emphasize those tracks and dim all "
                            "others to 30%."
                        ),
                    },
                ),
            },
            "optional": {
                "images": (
                    "IMAGE",
                    {
                        "tooltip": (
                            "Optional source video batch to draw the track "
                            "overlay onto. Without images, renders onto a "
                            "clean dark slate background."
                        )
                    },
                ),
            },
        }

    RETURN_TYPES = ("IMAGE", "STRING")
    RETURN_NAMES = ("preview_images", "track_summary")
    OUTPUT_TOOLTIPS = (
        "Preview video batch with color-coded skeletons, bounding boxes, and ID badges. Wire into PreviewAnimation.",
        "Readable list of all tracked IDs with their colors, frame counts, average heights, and x-positions. Wire into ShowText.",
    )
    FUNCTION = "render_preview"

    def render_preview(
        self,
        pose_track_data,
        opacity=0.75,
        show_skeleton=True,
        show_bbox=True,
        show_id_label=True,
        highlight_indices="",
        images=None,
    ):
        frames = pose_track_data.get("frames") or []
        tracks = pose_track_data.get("tracks") or {}
        avail_ids = list(tracks.keys())
        hl_set = _parse_indices(highlight_indices, avail_ids) if highlight_indices.strip() else set()

        if not frames:
            return (torch.zeros((1, 512, 512, 3), dtype=torch.float32), _format_track_summary(pose_track_data))

        w0 = int((frames[0] or {}).get("canvas_width") or pose_track_data.get("canvas_width", 512))
        h0 = int((frames[0] or {}).get("canvas_height") or pose_track_data.get("canvas_height", 512))
        out_arr = np.empty((len(frames), h0, w0, 3), dtype=np.float32)

        for t, fdict in enumerate(frames):
            w = int((fdict or {}).get("canvas_width") or pose_track_data.get("canvas_width", w0))
            h = int((fdict or {}).get("canvas_height") or pose_track_data.get("canvas_height", h0))
            if images is not None:
                base = _img_frame_u8(images, t, w, h)
            else:
                base = np.full((h, w, 3), (18, 24, 27), dtype=np.uint8)

            overlay = base.copy()
            stick_t = max(2, int(round(min(w, h) / 220.0)))
            font_scale = max(0.55, min(w, h) / 900.0)
            font_thick = max(1, int(round(font_scale * 2.2)))

            for person in fdict.get("people") or []:
                tid = int(person.get("track_id", 0))
                col = tracks.get(tid, {}).get("color_rgb", TRACK_PALETTE[tid % len(TRACK_PALETTE)][0])
                dimmed = bool(hl_set) and (tid not in hl_set)
                draw_col = tuple(int(c * 0.30) for c in col) if dimmed else col
                thick = max(1, stick_t - 1) if dimmed else (stick_t + 1 if hl_set else stick_t)

                bbox = person.get("bbox")
                if not bbox:
                    bbox, _, _, _ = _person_bbox_and_center(person, w, h)
                x1, y1, x2, y2 = [int(round(v)) for v in bbox]

                if show_skeleton:
                    pts, _ = _to_pixels(person.get("pose_keypoints_2d") or [], w, height=h)
                    for a, b in LIMB_SEQ:
                        if a < len(pts) and b < len(pts) and pts[a][2] > 0.1 and pts[b][2] > 0.1:
                            p1 = (int(round(pts[a][0])), int(round(pts[a][1])))
                            p2 = (int(round(pts[b][0])), int(round(pts[b][1])))
                            cv2.line(overlay, p1, p2, draw_col, thick, cv2.LINE_AA)
                    for x, y, c in pts:
                        if c > 0.1:
                            cv2.circle(overlay, (int(round(x)), int(round(y))), max(2, thick + 1), draw_col, -1, cv2.LINE_AA)

                if show_bbox:
                    cv2.rectangle(overlay, (x1, y1), (x2, y2), draw_col, max(1, thick), cv2.LINE_AA)

                if show_id_label:
                    label = f"ID {tid}"
                    (tw, th), baseline = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, font_scale, font_thick)
                    pad = 6
                    ly1 = max(0, y1 - th - pad * 2)
                    lx1 = max(0, min(w - tw - pad * 2, x1))
                    lx2 = min(w, lx1 + tw + pad * 2)
                    ly2 = min(h, ly1 + th + pad * 2)
                    cv2.rectangle(overlay, (lx1, ly1), (lx2, ly2), draw_col, -1)
                    text_col = (12, 18, 20) if not dimmed else (210, 220, 225)
                    cv2.putText(
                        overlay, label, (lx1 + pad, ly2 - pad),
                        cv2.FONT_HERSHEY_SIMPLEX, font_scale, text_col, font_thick, cv2.LINE_AA,
                    )

            blended = cv2.addWeighted(overlay, float(opacity), base, 1.0 - float(opacity), 0.0)
            if blended.shape[1] != w0 or blended.shape[0] != h0:
                blended = cv2.resize(blended, (w0, h0), interpolation=cv2.INTER_AREA)
            out_arr[t] = blended.astype(np.float32) / 255.0

        return (torch.from_numpy(out_arr), _format_track_summary(pose_track_data))


# ---------------------------------------------------------------------------
# Node 3: FootAnchoredPoseAndMaskScale (Select ID + 1.15x Planted-Foot Scale)
# ---------------------------------------------------------------------------

class FootAnchoredPoseAndMaskScale:
    CATEGORY = "Pose Track & Scale"
    DESCRIPTION = (
        "Scales a single tracked person's OpenPose skeleton and synced mask "
        "without disturbing other people in the shot. Pick the target by "
        "Track ID (e.g. '0', '1', or '0, 1') or auto_mask (clip-wide majority "
        "vote against target_mask). Choose only_target for a clean single-person "
        "skeleton, or keep_unscaled to leave other actors at 1.00x. Skeleton "
        "ground anchors: planted_ankle (lowest ankle, stops walking bounce), "
        "mask_bottom, or virtual_torso_waist_up (when legs are out of frame). "
        "Mask positioning: mask_center scales target_mask in-place on the exact "
        "face or body part it came from, mask_bottom pins the bottom edge (feet "
        "or waist) and grows upward, and pose_anchor follows the scaled "
        "skeleton 1:1. Mask mode defaults to replace_scaled (replaces the input "
        "mask cleanly with zero ghost overlap) or optional union_regen. "
        "Double-click Scale to type 0 (no-scale passthrough: keeps exact 1:1 "
        "pose & target_mask while still applying ID isolation, optional Dilate, "
        "and occluder_mask subtraction) or any custom scale up to 5.00x."
    )
    SEARCH_ALIASES = [
        "foot anchored scale",
        "pose scale",
        "height scale",
        "mask scale",
        "openpose scale",
        "scale person",
        "body scale",
    ]

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "selection_mode": (
                    ["track_id", "auto_mask"],
                    {
                        "default": "track_id",
                        "tooltip": (
                            "How the target person is chosen. track_id scales "
                            "only the ID(s) in person_indices. auto_mask runs "
                            "a clip-wide majority vote against target_mask "
                            "(3x torso-weighted overlap + bbox IoU) to pick "
                            "the matching track automatically."
                        ),
                    },
                ),
                "person_indices": (
                    "STRING",
                    {
                        "default": "0",
                        "tooltip": (
                            "Track ID(s) to select when selection_mode is "
                            "track_id. Accepts a single ID ('1'), comma list "
                            "('0, 1'), range ('0-2'), or 'all'."
                        ),
                    },
                ),
                "other_people": (
                    ["only_target", "keep_unscaled"],
                    {
                        "default": "only_target",
                        "tooltip": (
                            "What to do with non-target people in the shot. "
                            "only_target drops everyone else for a clean "
                            "single-subject pose video. keep_unscaled keeps "
                            "other actors at 1.00x while scaling only the "
                            "selected target."
                        ),
                    },
                ),
                "scale_factor": (
                    "FLOAT",
                    {
                        "default": 1.15,
                        "min": 0.00,
                        "max": 5.00,
                        "step": 0.01,
                        "tooltip": (
                            "Uniform height & body scale anchored to the "
                            "planted foot (0.00 = no scaling passthrough: "
                            "keeps exact 1:1 pose & target_mask while still "
                            "applying ID isolation, Dilate, and occluder_mask "
                            "subtraction; 1.00 = original size; 1.15 = +15% "
                            "taller). Drag 0.70x-1.60x, or double-click "
                            "anywhere on the Scale bar to type 0 or any "
                            "custom value up to 5.00x."
                        ),
                    },
                ),
                "anchor_mode": (
                    ["planted_ankle", "mask_bottom", "virtual_torso_waist_up"],
                    {
                        "default": "planted_ankle",
                        "tooltip": (
                            "Where the scaling pivot sits so feet stay "
                            "grounded. planted_ankle: midpoint X and lowest "
                            "ankle Y (best for full-body & walking shots). "
                            "mask_bottom: bottom-center of target_mask (when "
                            "ankles are occluded). virtual_torso_waist_up: "
                            "estimates floor below hips using torso height "
                            "(for waist-up / close-up shots)."
                        ),
                    },
                ),
                "temporal_smooth_radius": (
                    "INT",
                    {
                        "default": 2,
                        "min": 0,
                        "max": 24,
                        "step": 1,
                        "tooltip": (
                            "Gaussian temporal smoothing radius (in frames) "
                            "applied to the ground anchor point across the "
                            "clip to eliminate ankle detection jitter. 0 "
                            "disables smoothing; 2-4 is ideal for walking."
                        ),
                    },
                ),
                "mask_dilate_px": (
                    "INT",
                    {
                        "default": 8,
                        "min": 0,
                        "max": 256,
                        "step": 1,
                        "tooltip": (
                            "Elliptical dilation (in pixels) added around the "
                            "unioned original + scaled mask so inpainting has "
                            "clean margin around expanded shoulders, hair, "
                            "and limbs. Double-click to type up to 256px."
                        ),
                    },
                ),
                "draw_body": (
                    "BOOLEAN",
                    {
                        "default": True,
                        "tooltip": (
                            "Render the COCO-18 colored OpenPose body limbs "
                            "and joints onto scaled_pose_image."
                        ),
                    },
                ),
                "draw_hand": (
                    "BOOLEAN",
                    {
                        "default": True,
                        "tooltip": (
                            "Render the 21-point left and right hand "
                            "skeletons onto scaled_pose_image."
                        ),
                    },
                ),
                "draw_face": (
                    "BOOLEAN",
                    {
                        "default": True,
                        "tooltip": (
                            "Render the facial landmark dots onto "
                            "scaled_pose_image."
                        ),
                    },
                ),
                "mask_anchor": (
                    ["mask_center", "mask_bottom", "pose_anchor"],
                    {
                        "default": "mask_center",
                        "tooltip": (
                            "Pivot point used when scaling target_mask so it "
                            "sticks cleanly to the exact body part it came "
                            "from. mask_center: scales in-place around the "
                            "mask's own centroid (ideal for faces, torsos, "
                            "or any isolated body part). mask_bottom: pins "
                            "the mask's exact bottom edge (feet or waist) "
                            "and grows upward. pose_anchor: warps the mask "
                            "around the skeleton's ground anchor so the mask "
                            "moves up 1:1 with the scaled skeleton."
                        ),
                    },
                ),
                "mask_mode": (
                    ["replace_scaled", "union_regen"],
                    {
                        "default": "replace_scaled",
                        "tooltip": (
                            "Whether the output mask replaces or unions with "
                            "the input mask. replace_scaled: outputs ONLY "
                            "the cleanly scaled mask (replaces input mask "
                            "with no double/ghost overlap). union_regen: "
                            "combines Original U Scaled (useful for inpaint "
                            "erasure when shrinking or covering old pixels)."
                        ),
                    },
                ),
            },
            "optional": {
                "pose_track_data": (
                    "POSE_TRACK_DATA",
                    {
                        "tooltip": (
                            "Preferred input: cached tracked pose data from "
                            "Pose Track Assign IDs. Keeps person IDs locked "
                            "across the entire clip."
                        )
                    },
                ),
                "pose_keypoint": (
                    "POSE_KEYPOINT",
                    {
                        "tooltip": (
                            "Fallback raw POSE_KEYPOINT directly from "
                            "DWPreprocessor (only used when pose_track_data "
                            "is not connected)."
                        )
                    },
                ),
                "target_mask": (
                    "MASK",
                    {
                        "tooltip": (
                            "Optional subject body mask batch. Used for "
                            "auto_mask voting, mask_bottom anchoring, "
                            "generating the synced scaled_regen_mask, and "
                            "matching scaled_pose_image's exact pixel (H, W) "
                            "for MVEx_SubjectCrop."
                        )
                    },
                ),
                "occluder_mask": (
                    "MASK",
                    {
                        "tooltip": (
                            "Optional foreground occluder mask (e.g. props, "
                            "foreground actors, or unmoved garments). "
                            "Subtracted from scaled_regen_mask AFTER dilation "
                            "so protected foreground stays untouched."
                        )
                    },
                ),
                "wired_outputs": (
                    "STRING",
                    {
                        "default": "",
                        "tooltip": "Internal auto-synced active output slots used to skip rendering unwired heavy video outputs.",
                    },
                ),
            },
            "hidden": {
                "unique_id": "UNIQUE_ID",
                "prompt": "PROMPT",
            },
        }

    @classmethod
    def IS_CHANGED(cls, wired_outputs="", **kwargs):
        return str(wired_outputs or "")

    RETURN_TYPES = ("IMAGE", "POSE_KEYPOINT", "MASK")
    RETURN_NAMES = ("scaled_pose_image", "scaled_pose_keypoint", "scaled_regen_mask")
    OUTPUT_TOOLTIPS = (
        "Crisp native OpenPose RGB batch with only the selected person(s) scaled from the planted foot, vector-rendered at target_mask's exact resolution when a mask is wired.",
        "Cleaned scaled POSE_KEYPOINT list (helper tracking keys stripped) for any downstream keypoint nodes.",
        "Scaled output mask replacing target_mask (or Original U Scaled in union_regen mode), positioned by mask_anchor (mask_center, mask_bottom, or pose_anchor), optionally dilated and minus occluder_mask.",
    )
    FUNCTION = "scale_pose_and_mask"

    def scale_pose_and_mask(
        self,
        selection_mode="track_id",
        person_indices="0",
        other_people="only_target",
        scale_factor=1.15,
        anchor_mode="planted_ankle",
        temporal_smooth_radius=2,
        mask_dilate_px=8,
        draw_body=True,
        draw_hand=True,
        draw_face=True,
        mask_anchor="mask_center",
        mask_mode="replace_scaled",
        pose_track_data=None,
        pose_keypoint=None,
        target_mask=None,
        occluder_mask=None,
        wired_outputs="",
        unique_id=None,
        prompt=None,
    ):
        if pose_track_data is None and pose_keypoint is None:
            raise ValueError("Connect either 'pose_track_data' (from PoseTrackAssignIDs) or 'pose_keypoint' (from DWPreprocessor).")

        active_slots = _resolve_active_output_slots(unique_id, prompt, wired_outputs, 3)
        need_pose_img = 0 in active_slots
        need_kps = 1 in active_slots
        need_mask = 2 in active_slots

        has_track_data = pose_track_data is not None
        if has_track_data:
            kps_list = copy.deepcopy(pose_track_data.get("frames") or [])
            avail_ids = list((pose_track_data.get("tracks") or {}).keys())
        else:
            kps_list = copy.deepcopy(pose_keypoint) if isinstance(pose_keypoint, list) else [copy.deepcopy(pose_keypoint)]
            avail_ids = []

        mask_np = None
        if target_mask is not None:
            if target_mask.ndim == 2:
                target_mask = target_mask.unsqueeze(0)
            mask_np = target_mask.detach().cpu().numpy().astype(np.float32, copy=False)

        occ_np = None
        if occluder_mask is not None and need_mask:
            if occluder_mask.ndim == 2:
                occluder_mask = occluder_mask.unsqueeze(0)
            occ_np = occluder_mask.detach().cpu().numpy().astype(np.float32, copy=False)

        num_frames = max(len(kps_list), mask_np.shape[0] if mask_np is not None else 0, 1)
        first_f = kps_list[0] if kps_list else {}
        mw = mask_np.shape[2] if mask_np is not None else int(first_f.get("canvas_width") or 512)
        mh = mask_np.shape[1] if mask_np is not None else int(first_f.get("canvas_height") or 512)

        # Determine which track_ids or per-frame person indices to scale
        target_track_ids = set()
        per_frame_target_slots = [[] for _ in range(num_frames)]

        if has_track_data and selection_mode == "track_id":
            target_track_ids = _parse_indices(person_indices, avail_ids)
            for t in range(num_frames):
                people = (kps_list[min(t, len(kps_list) - 1)] or {}).get("people") or []
                per_frame_target_slots[t] = [i for i, p in enumerate(people) if int(p.get("track_id", -1)) in target_track_ids]
        elif has_track_data and selection_mode == "auto_mask" and mask_np is not None:
            # Clip-wide majority vote across all frames using 4-signal IoU score
            votes = {}
            prev_c = None
            for t in range(num_frames):
                fdict = kps_list[min(t, len(kps_list) - 1)] or {}
                w = int(fdict.get("canvas_width") or mw)
                h = int(fdict.get("canvas_height") or mh)
                m2d = mask_np[min(t, mask_np.shape[0] - 1)]
                best_tid, best_sc, best_c = None, -1.0, None
                for p in fdict.get("people") or []:
                    sc, c = _score_person_against_mask(p, m2d, w, h, prev_center=prev_c)
                    if sc > best_sc:
                        best_sc, best_tid, best_c = sc, int(p.get("track_id", -1)), c
                if best_tid is not None and best_sc > 0.0:
                    votes[best_tid] = votes.get(best_tid, 0.0) + best_sc
                    prev_c = best_c
            if votes:
                winner = max(votes.items(), key=lambda kv: kv[1])[0]
                target_track_ids = {winner}
                for t in range(num_frames):
                    people = (kps_list[min(t, len(kps_list) - 1)] or {}).get("people") or []
                    per_frame_target_slots[t] = [i for i, p in enumerate(people) if int(p.get("track_id", -1)) == winner]
        else:
            # Fallback for raw POSE_KEYPOINT without PoseTrackAssignIDs
            prev_c = None
            for t in range(num_frames):
                fdict = kps_list[min(t, len(kps_list) - 1)] or {}
                w = int(fdict.get("canvas_width") or mw)
                h = int(fdict.get("canvas_height") or mh)
                people = fdict.get("people") or []
                if mask_np is not None:
                    m2d = mask_np[min(t, mask_np.shape[0] - 1)]
                    best_i, best_sc, best_c = -1, -1.0, None
                    for i, p in enumerate(people):
                        sc, c = _score_person_against_mask(p, m2d, w, h, prev_center=prev_c)
                        if sc > best_sc:
                            best_sc, best_i, best_c = sc, i, c
                    if best_i >= 0:
                        per_frame_target_slots[t] = [best_i]
                        prev_c = best_c
                else:
                    wanted = _parse_indices(person_indices, list(range(len(people))))
                    per_frame_target_slots[t] = [i for i in range(len(people)) if i in wanted]

        # Pass 1: Compute per-frame anchors for primary target (for mask warp + smoothed scaling)
        dims = []
        raw_primary_anchors = []
        for t in range(num_frames):
            fdict = kps_list[min(t, len(kps_list) - 1)] or {}
            w = int(fdict.get("canvas_width") or mw)
            h = int(fdict.get("canvas_height") or mh)
            dims.append((w, h))
            people = fdict.get("people") or []
            m2d = mask_np[min(t, mask_np.shape[0] - 1)] if mask_np is not None else None
            primary_p = people[per_frame_target_slots[t][0]] if per_frame_target_slots[t] else None
            raw_primary_anchors.append(_compute_anchor(primary_p, m2d, w, h, anchor_mode))

        smooth_primary = _smooth_anchors(raw_primary_anchors, temporal_smooth_radius)

        # Pass 2: Scale target person(s), pre-allocate ONLY wired outputs (zero list+np.stack 2x RAM spike!)
        out_kps = []
        out_w0, out_h0 = (mw, mh) if mask_np is not None else dims[0]
        pose_arr = np.empty((num_frames, out_h0, out_w0, 3), dtype=np.float32) if need_pose_img else None
        mask_arr = np.empty((num_frames, mh, mw), dtype=np.float32) if need_mask else None
        kernel = (
            cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * mask_dilate_px + 1, 2 * mask_dilate_px + 1))
            if (need_mask and mask_dilate_px > 0)
            else None
        )

        # 0.0 acts as no-scale passthrough (exact 1:1 pose & target_mask, still runs ID isolation / Dilate / occluder subtract)
        effective_scale = 1.0 if float(scale_factor) <= 1e-5 else float(scale_factor)

        for t in range(num_frames):
            w, h = dims[t]
            xf_p, yf_p = smooth_primary[t]
            m2d = mask_np[min(t, mask_np.shape[0] - 1)] if mask_np is not None else None
            out_w, out_h = (mw, mh) if mask_np is not None else (w, h)

            if need_pose_img or need_kps:
                fdict = copy.deepcopy(kps_list[min(t, len(kps_list) - 1)] or {"canvas_width": mw, "canvas_height": mh, "people": []})
                people = fdict.get("people") or []
                target_slots = set(per_frame_target_slots[t])

                kept_people = []
                for idx, person in enumerate(people):
                    if idx in target_slots:
                        if abs(effective_scale - 1.0) >= 1e-5:
                            xf, yf = (xf_p, yf_p) if idx == per_frame_target_slots[t][0] else _compute_anchor(person, m2d, w, h, anchor_mode)
                            for key in ("pose_keypoints_2d", "face_keypoints_2d", "hand_left_keypoints_2d", "hand_right_keypoints_2d"):
                                if key in person and person[key]:
                                    person[key] = _scale_keypoint_list(person[key], xf, yf, effective_scale, w, h)
                        kept_people.append(person)
                    elif other_people == "keep_unscaled":
                        kept_people.append(person)

                # Vector-remap to target_mask dimensions (mw, mh) when a mask is connected
                # so scaled_pose_image matches MVEx_SubjectCrop's exact (H, W) with crisp lines
                render_people = [_remap_person_canvas(p, w, h, out_w, out_h) for p in kept_people]

                if need_kps:
                    clean_people = [{k: v for k, v in p.items() if k not in ("track_id", "bbox")} for p in render_people]
                    out_kps.append({"canvas_width": out_w, "canvas_height": out_h, "people": clean_people})

                if pose_arr is not None:
                    rgb = _render_openpose_frame(render_people, out_w, out_h, draw_body=draw_body, draw_hand=draw_hand, draw_face=draw_face)
                    if rgb.shape[1] != out_w0 or rgb.shape[0] != out_h0:
                        rgb = cv2.resize(rgb, (out_w0, out_h0), interpolation=cv2.INTER_AREA)
                    pose_arr[t] = rgb.astype(np.float32) / 255.0

            # Positioned affine mask warp (replaces input mask cleanly by default)
            if mask_arr is not None:
                if m2d is not None:
                    m_center = _mask_centroid(m2d)
                    _, m_bot = _mask_bbox_and_bottom(m2d)

                    if m_center is None:
                        mask_arr[t] = 0.0
                    else:
                        if mask_anchor == "mask_center":
                            xf_m, yf_m = m_center
                        elif mask_anchor == "mask_bottom":
                            xf_m, yf_m = m_bot if m_bot is not None else m_center
                        else:
                            if per_frame_target_slots[t]:
                                xf_m = xf_p * (mw / max(1.0, float(w)))
                                yf_m = yf_p * (mh / max(1.0, float(h)))
                            else:
                                xf_m, yf_m = m_bot if m_bot is not None else m_center

                        if abs(effective_scale - 1.0) < 1e-5:
                            m_scaled = m2d.copy()
                        else:
                            mat = np.array(
                                [
                                    [effective_scale, 0.0, (1.0 - effective_scale) * xf_m],
                                    [0.0, effective_scale, (1.0 - effective_scale) * yf_m],
                                ],
                                dtype=np.float32,
                            )
                            m_scaled = cv2.warpAffine(
                                m2d,
                                mat,
                                (mw, mh),
                                flags=cv2.INTER_LINEAR,
                                borderMode=cv2.BORDER_CONSTANT,
                                borderValue=0.0,
                            )
                            m_scaled = np.clip(m_scaled, 0.0, 1.0)

                        m_out = np.maximum(m2d, m_scaled) if mask_mode == "union_regen" else m_scaled
                        if kernel is not None:
                            m_out = cv2.dilate(m_out, kernel, iterations=1)
                        if occ_np is not None:
                            occ = occ_np[min(t, occ_np.shape[0] - 1)]
                            if occ.shape != (mh, mw):
                                occ = cv2.resize(occ, (mw, mh), interpolation=cv2.INTER_LINEAR)
                            m_out = np.clip(m_out - occ, 0.0, 1.0)
                        mask_arr[t] = m_out
                else:
                    mask_arr[t] = 0.0

        pose_tensor = torch.from_numpy(pose_arr) if pose_arr is not None else torch.zeros((1, 1, 1, 3), dtype=torch.float32)
        mask_tensor = torch.from_numpy(mask_arr) if mask_arr is not None else torch.zeros((1, 1, 1), dtype=torch.float32)
        return (pose_tensor, out_kps, mask_tensor)


# ---------------------------------------------------------------------------
# Node 4 Helpers: Anatomical Joint Interpolation, Bone Capsules & Bisector Split
# ---------------------------------------------------------------------------

def _smooth_joint_track(raw_pts, radius):
    """Interpolate brief missing joint dropouts and apply Gaussian temporal smoothing.
    raw_pts: list of (x, y) or None per frame.
    Returns list of (x, y) or None (None only if never observed across the entire clip).
    """
    n = len(raw_pts)
    valid_idx = [i for i, p in enumerate(raw_pts) if p is not None]
    if not valid_idx:
        return [None] * n

    xs = np.empty(n, dtype=np.float64)
    ys = np.empty(n, dtype=np.float64)
    if len(valid_idx) == 1:
        px, py = raw_pts[valid_idx[0]]
        xs[:] = px
        ys[:] = py
    else:
        v_arr = np.array(valid_idx, dtype=np.float64)
        vx = np.array([raw_pts[i][0] for i in valid_idx], dtype=np.float64)
        vy = np.array([raw_pts[i][1] for i in valid_idx], dtype=np.float64)
        t_all = np.arange(n, dtype=np.float64)
        xs = np.interp(t_all, v_arr, vx)
        ys = np.interp(t_all, v_arr, vy)

    if radius > 0 and n > 1:
        sigma = max(0.75, radius * 0.6)
        offsets = np.arange(-radius, radius + 1, dtype=np.float64)
        weights = np.exp(-0.5 * (offsets / sigma) ** 2)
        weights /= weights.sum()
        xs = np.convolve(np.pad(xs, (radius, radius), mode="edge"), weights, mode="valid")
        ys = np.convolve(np.pad(ys, (radius, radius), mode="edge"), weights, mode="valid")

    return [(float(xs[i]), float(ys[i])) for i in range(n)]


def _point_to_segment_dist(X, Y, ax, ay, bx, by):
    """Vectorized Euclidean distance from pixel grid (X, Y) to line segment AB."""
    abx = bx - ax
    aby = by - ay
    ab2 = abx * abx + aby * aby
    if ab2 < 1e-6:
        return np.hypot(X - ax, Y - ay)
    t = ((X - ax) * abx + (Y - ay) * aby) / ab2
    t = np.clip(t, 0.0, 1.0)
    px = ax + t * abx
    py = ay + t * aby
    return np.hypot(X - px, Y - py)


def _smoothstep_falloff(dist, r_inner, r_outer):
    """1.0 inside r_inner, smooth cubic falloff to 0.0 at r_outer."""
    span = max(1e-3, r_outer - r_inner)
    u = np.clip((dist - r_inner) / span, 0.0, 1.0)
    return 1.0 - (u * u * (3.0 - 2.0 * u))


def _extract_arm_joints(person, w, h, mw, mh, side_key, include_hand):
    """Extract (S, E, W, W_ext) in mask pixel coords for 'right' (2,3,4) or 'left' (5,6,7)."""
    if person is None:
        return None, None, None, None
    pts, _ = _to_pixels(person.get("pose_keypoints_2d") or [], w, h)
    sx = mw / max(1.0, float(w))
    sy = mh / max(1.0, float(h))
    si, ei, wi = (2, 3, 4) if side_key == "right" else (5, 6, 7)

    def get_pt(idx):
        if idx < len(pts) and pts[idx][2] > 0.1:
            return (pts[idx][0] * sx, pts[idx][1] * sy)
        return None

    S = get_pt(si)
    E = get_pt(ei)
    W = get_pt(wi)
    W_ext = None
    if include_hand and W is not None:
        hand_key = "hand_right_keypoints_2d" if side_key == "right" else "hand_left_keypoints_2d"
        hpts, _ = _to_pixels(person.get(hand_key) or [], w, h)
        valid_h = [(x * sx, y * sy) for (x, y, c) in hpts if c > 0.1]
        if valid_h:
            # Extend forearm capsule to the farthest valid fingertip/knuckle past the wrist
            best_pt = max(valid_h, key=lambda p: (p[0] - W[0]) ** 2 + (p[1] - W[1]) ** 2)
            if math.hypot(best_pt[0] - W[0], best_pt[1] - W[1]) > 4.0:
                W_ext = best_pt
    return S, E, W, W_ext


# ---------------------------------------------------------------------------
# Node 4: AnatomicalLimbSplitMask (Elbow Angle-Bisector Upper/Forearm Splitter)
# ---------------------------------------------------------------------------

class AnatomicalLimbSplitMask:
    CATEGORY = "Pose Track & Scale"
    DESCRIPTION = (
        "Splits an arm or full-body mask dynamically at the temporally smoothed "
        "elbow angle-bisector crease plane into upper_arm_mask (shoulder-to-elbow) "
        "and forearm_mask (elbow-to-wrist + hand), with an adjustable axial cosine "
        "overlap feather band so diffusion or compositing never shows a hard elbow "
        "seam. Uses bone-capsule disambiguation so tightly bent or curled arms split "
        "cleanly without slicing the torso or opposite limb. In keep_in_upper mode "
        "(default), feeding a full body mask keeps torso + shoulders + biceps in "
        "upper_arm_mask and isolates forearms + hands in forearm_mask with an exact "
        "partition of unity (upper + forearm == input). In arms_only mode, isolates "
        "strictly the upper arm(s) vs. forearm(s) so you can add extra bicep-peak "
        "headroom without expanding chest beads, torso, or hands."
    )
    SEARCH_ALIASES = [
        "limb split",
        "elbow split",
        "arm split mask",
        "upper arm mask",
        "forearm mask",
        "anatomical mask",
        "sectional arm",
        "bicep mask",
    ]

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "arm_or_body_mask": (
                    "MASK",
                    {
                        "tooltip": (
                            "Input arm or full-body mask batch (T, H, W) to split "
                            "at the elbow crease. Output masks match this exact "
                            "pixel resolution and frame count."
                        )
                    },
                ),
                "selection_mode": (
                    ["track_id", "auto_mask"],
                    {
                        "default": "track_id",
                        "tooltip": (
                            "How the target person is chosen when multiple people "
                            "are in frame. track_id locks onto person_indices "
                            "from PoseTrackAssignIDs; auto_mask votes clip-wide "
                            "against arm_or_body_mask."
                        ),
                    },
                ),
                "person_indices": (
                    "STRING",
                    {
                        "default": "0",
                        "tooltip": (
                            "Target Track ID when selection_mode is track_id "
                            "(e.g. '0' or '1'). Uses the primary matched person."
                        ),
                    },
                ),
                "side": (
                    ["both", "left", "right"],
                    {
                        "default": "both",
                        "tooltip": (
                            "Which anatomical arm(s) of the subject to split. "
                            "both splits left and right arms together; left or "
                            "right splits only that arm (subject's anatomical "
                            "left/right in COCO-18)."
                        ),
                    },
                ),
                "elbow_feather_px": (
                    "INT",
                    {
                        "default": 24,
                        "min": 0,
                        "max": 128,
                        "step": 1,
                        "tooltip": (
                            "Total width (in pixels) of the smooth axial cosine "
                            "overlap feather centered on the elbow crease plane. "
                            "16-32px prevents any visible lighting or skin seam "
                            "across the cubital fossa; 0 gives a hard cut."
                        ),
                    },
                ),
                "crease_shift_px": (
                    "INT",
                    {
                        "default": 0,
                        "min": -96,
                        "max": 96,
                        "step": 1,
                        "tooltip": (
                            "Shifts the elbow cut plane along the arm axis in "
                            "pixels. Negative shifts toward the shoulder (protects "
                            "more elbow/forearm); positive shifts toward the wrist "
                            "(gives more bicep/elbow headroom)."
                        ),
                    },
                ),
                "temporal_smooth_radius": (
                    "INT",
                    {
                        "default": 2,
                        "min": 0,
                        "max": 24,
                        "step": 1,
                        "tooltip": (
                            "Gaussian temporal smoothing radius (in frames) on "
                            "Shoulder, Elbow, and Wrist trajectories (2 = 5-frame "
                            "window). Eliminates raw DWPose elbow jitter so the "
                            "split crease never shimmers across frames."
                        ),
                    },
                ),
                "limb_radius_scale": (
                    "FLOAT",
                    {
                        "default": 0.45,
                        "min": 0.15,
                        "max": 1.50,
                        "step": 0.05,
                        "tooltip": (
                            "Capsule width multiplier relative to upper/forearm "
                            "bone length. Gates the elbow cut plane strictly to "
                            "the arm so it never slices across the chest, hips, "
                            "or opposite limb. Raise to 0.55-0.75 for wide "
                            "muscular arms or baggy sleeves."
                        ),
                    },
                ),
                "torso_handling": (
                    ["keep_in_upper", "arms_only"],
                    {
                        "default": "keep_in_upper",
                        "tooltip": (
                            "How non-arm pixels (torso/shoulders/neck) are routed. "
                            "keep_in_upper: keeps torso + shoulders + upper arms "
                            "in upper_arm_mask while isolating forearms/hands in "
                            "forearm_mask (upper + forearm == input mask). "
                            "arms_only: restricts both outputs strictly to arm "
                            "capsules (ideal for localized bicep-peak expansion)."
                        ),
                    },
                ),
                "include_hand_in_forearm": (
                    "BOOLEAN",
                    {
                        "default": True,
                        "tooltip": (
                            "Extends the forearm capsule past the wrist using "
                            "detected hand landmarks (or +45% bone length) so "
                            "hands, fingers, and wrist ornaments stay cleanly "
                            "attached to forearm_mask."
                        ),
                    },
                ),
            },
            "optional": {
                "pose_track_data": (
                    "POSE_TRACK_DATA",
                    {
                        "tooltip": (
                            "Preferred input: cached tracked pose data from "
                            "Pose Track Assign IDs so multi-person shots never "
                            "swap IDs mid-clip."
                        )
                    },
                ),
                "pose_keypoint": (
                    "POSE_KEYPOINT",
                    {
                        "tooltip": (
                            "Fallback raw POSE_KEYPOINT directly from "
                            "DWPreprocessor (used when pose_track_data is unwired)."
                        )
                    },
                ),
                "images": (
                    "IMAGE",
                    {
                        "tooltip": (
                            "Optional source video batch to render beneath the "
                            "color-coded debug_overlay (teal=upper, amber=forearm, "
                            "magenta=elbow bisector crease)."
                        )
                    },
                ),
                "wired_outputs": (
                    "STRING",
                    {
                        "default": "",
                        "tooltip": "Internal auto-synced active output slots used to skip rendering unwired heavy video outputs.",
                    },
                ),
            },
            "hidden": {
                "unique_id": "UNIQUE_ID",
                "prompt": "PROMPT",
            },
        }

    @classmethod
    def IS_CHANGED(cls, wired_outputs="", **kwargs):
        return str(wired_outputs or "")

    RETURN_TYPES = ("MASK", "MASK", "MASK", "IMAGE")
    RETURN_NAMES = ("upper_arm_mask", "forearm_mask", "elbow_seam_band_mask", "debug_overlay")
    OUTPUT_TOOLTIPS = (
        "Upper arm (shoulder-to-elbow) mask — includes torso/shoulders in keep_in_upper mode, or strictly upper arm(s) in arms_only mode.",
        "Forearm (elbow-to-wrist + optional hand) mask with smooth axial cosine feathering across the elbow crease.",
        "Smooth overlap feather band peaking at 1.0 along the elbow crease line (useful for localized seam blending or QC).",
        "Diagnostic preview showing upper_arm_mask (teal), forearm_mask (amber), elbow seam band & bisector line (magenta), and smoothed S/E/W skeleton joints.",
    )
    FUNCTION = "split_limb_mask"

    def split_limb_mask(
        self,
        arm_or_body_mask,
        selection_mode="track_id",
        person_indices="0",
        side="both",
        elbow_feather_px=24,
        crease_shift_px=0,
        temporal_smooth_radius=2,
        limb_radius_scale=0.45,
        torso_handling="keep_in_upper",
        include_hand_in_forearm=True,
        pose_track_data=None,
        pose_keypoint=None,
        images=None,
        wired_outputs="",
        unique_id=None,
        prompt=None,
    ):
        if pose_track_data is None and pose_keypoint is None:
            raise ValueError("Connect either 'pose_track_data' (from PoseTrackAssignIDs) or 'pose_keypoint' (from DWPreprocessor).")

        active_slots = _resolve_active_output_slots(unique_id, prompt, wired_outputs, 4)
        need_upper = 0 in active_slots
        need_fore = 1 in active_slots
        need_seam = 2 in active_slots
        need_debug = 3 in active_slots

        if arm_or_body_mask.ndim == 2:
            arm_or_body_mask = arm_or_body_mask.unsqueeze(0)
        mask_np = arm_or_body_mask.detach().cpu().numpy().astype(np.float32, copy=False)
        num_frames, mh, mw = mask_np.shape

        has_track_data = pose_track_data is not None
        if has_track_data:
            kps_list = copy.deepcopy(pose_track_data.get("frames") or [])
            avail_ids = list((pose_track_data.get("tracks") or {}).keys())
        else:
            kps_list = copy.deepcopy(pose_keypoint) if isinstance(pose_keypoint, list) else [copy.deepcopy(pose_keypoint)]
            avail_ids = []

        # 1. Resolve target person per frame (identical robust matching to FootAnchoredPoseAndMaskScale)
        per_frame_person = [None] * num_frames
        if has_track_data and selection_mode == "track_id":
            wanted = _parse_indices(person_indices, avail_ids)
            for t in range(num_frames):
                people = (kps_list[min(t, len(kps_list) - 1)] or {}).get("people") or []
                for p in people:
                    if int(p.get("track_id", -1)) in wanted:
                        per_frame_person[t] = p
                        break
        elif has_track_data and selection_mode == "auto_mask":
            votes = {}
            prev_c = None
            for t in range(num_frames):
                fdict = kps_list[min(t, len(kps_list) - 1)] or {}
                w = int(fdict.get("canvas_width") or mw)
                h = int(fdict.get("canvas_height") or mh)
                best_tid, best_sc, best_c = None, -1.0, None
                for p in fdict.get("people") or []:
                    sc, c = _score_person_against_mask(p, mask_np[t], w, h, prev_center=prev_c)
                    if sc > best_sc:
                        best_sc, best_tid, best_c = sc, int(p.get("track_id", -1)), c
                if best_tid is not None and best_sc > 0.0:
                    votes[best_tid] = votes.get(best_tid, 0.0) + best_sc
                    prev_c = best_c
            if votes:
                winner = max(votes.items(), key=lambda kv: kv[1])[0]
                for t in range(num_frames):
                    people = (kps_list[min(t, len(kps_list) - 1)] or {}).get("people") or []
                    for p in people:
                        if int(p.get("track_id", -1)) == winner:
                            per_frame_person[t] = p
                            break
        else:
            prev_c = None
            for t in range(num_frames):
                fdict = kps_list[min(t, len(kps_list) - 1)] or {}
                w = int(fdict.get("canvas_width") or mw)
                h = int(fdict.get("canvas_height") or mh)
                people = fdict.get("people") or []
                best_p, best_sc, best_c = None, -1.0, None
                for p in people:
                    sc, c = _score_person_against_mask(p, mask_np[t], w, h, prev_center=prev_c)
                    if sc > best_sc:
                        best_sc, best_p, best_c = sc, p, c
                if best_p is not None:
                    per_frame_person[t] = best_p
                    prev_c = best_c

        # 2. Extract & temporally smooth Shoulder (S), Elbow (E), Wrist (W), Hand tip (W_ext)
        sides = ["right", "left"] if side == "both" else [side]
        smooth_arms = {}
        for sk in sides:
            raw_S, raw_E, raw_W, raw_H = [], [], [], []
            for t in range(num_frames):
                fdict = kps_list[min(t, len(kps_list) - 1)] or {}
                w = int(fdict.get("canvas_width") or mw)
                h = int(fdict.get("canvas_height") or mh)
                S, E, W, H = _extract_arm_joints(per_frame_person[t], w, h, mw, mh, sk, bool(include_hand_in_forearm))
                raw_S.append(S)
                raw_E.append(E)
                raw_W.append(W)
                raw_H.append(H)
            smooth_arms[sk] = (
                _smooth_joint_track(raw_S, int(temporal_smooth_radius)),
                _smooth_joint_track(raw_E, int(temporal_smooth_radius)),
                _smooth_joint_track(raw_W, int(temporal_smooth_radius)),
                _smooth_joint_track(raw_H, int(temporal_smooth_radius)),
            )

        # 3. Per-frame angle-bisector crease split — pre-allocate ONLY wired outputs (zero 2x RAM spike!)
        upper_arr = np.empty((num_frames, mh, mw), dtype=np.float32) if need_upper else None
        fore_arr = np.empty((num_frames, mh, mw), dtype=np.float32) if need_fore else None
        seam_arr = np.empty((num_frames, mh, mw), dtype=np.float32) if need_seam else None
        debug_arr = np.empty((num_frames, mh, mw, 3), dtype=np.float32) if need_debug else None

        feather = float(max(0, int(elbow_feather_px)))
        half_f = feather * 0.5
        shift = float(crease_shift_px)
        rad_scale = float(limb_radius_scale)
        teal = np.array([0.18, 0.83, 0.75], dtype=np.float32)
        amber = np.array([0.98, 0.57, 0.24], dtype=np.float32)
        magenta = np.array([0.91, 0.47, 0.98], dtype=np.float32)

        for t in range(num_frames):
            m2d = np.clip(mask_np[t], 0.0, 1.0)
            w_fore_all = np.zeros((mh, mw), dtype=np.float32)
            w_upper_all = np.zeros((mh, mw), dtype=np.float32)
            w_seam_all = np.zeros((mh, mw), dtype=np.float32)
            debug_arms = []

            # Tight active bounding box of the mask for 5-10x faster vectorized CPU math
            ys_nz, xs_nz = np.where(m2d > 1e-3)
            has_mask = len(ys_nz) > 0
            if has_mask:
                my0, my1 = int(ys_nz.min()), int(ys_nz.max()) + 1
                mx0, mx1 = int(xs_nz.min()), int(xs_nz.max()) + 1

            for sk in sides:
                S = smooth_arms[sk][0][t]
                E = smooth_arms[sk][1][t]
                W = smooth_arms[sk][2][t]
                H = smooth_arms[sk][3][t]
                if S is None or E is None or W is None:
                    continue

                u_dx, u_dy = S[0] - E[0], S[1] - E[1]
                v_dx, v_dy = W[0] - E[0], W[1] - E[1]
                len_u = math.hypot(u_dx, u_dy)
                len_v = math.hypot(v_dx, v_dy)
                if len_u < 3.0 or len_v < 3.0:
                    continue

                ux, uy = u_dx / len_u, u_dy / len_u
                vx, vy = v_dx / len_v, v_dy / len_v

                # Forearm + hand endpoint
                if include_hand_in_forearm:
                    if H is not None:
                        wex, wey = H[0], H[1]
                    else:
                        ext_len = 0.45 * len_v
                        wex, wey = W[0] + vx * ext_len, W[1] + vy * ext_len
                else:
                    wex, wey = W[0], W[1]

                # Angle-bisector crease normal pointing from upper arm -> forearm
                ndx, ndy = vx - ux, vy - uy
                n_len = math.hypot(ndx, ndy)
                has_plane = n_len > 1e-3
                nx, ny = (ndx / n_len, ndy / n_len) if has_plane else (vx, vy)
                cos_bend = ux * vx + uy * vy  # -1=straight, 0=90deg, +1=folded flat
                beta = float(np.clip((cos_bend - 0.15) / 0.55, 0.0, 1.0)) if has_plane else 1.0

                r_arm = max(18.0, rad_scale * max(len_u, len_v))
                r_outer = r_arm * 1.28

                debug_arms.append((sk, S, E, W, (wex, wey), (nx, ny), r_arm))
                if not has_mask:
                    continue

                # Intersect arm capsule ROI with active mask bbox
                pad = int(math.ceil(r_outer + half_f + abs(shift) + 6.0))
                ax0 = max(mx0, int(math.floor(min(S[0], E[0], W[0], wex))) - pad)
                ax1 = min(mx1, int(math.ceil(max(S[0], E[0], W[0], wex))) + pad)
                ay0 = max(my0, int(math.floor(min(S[1], E[1], W[1], wey))) - pad)
                ay1 = min(my1, int(math.ceil(max(S[1], E[1], W[1], wey))) + pad)
                if ax1 <= ax0 or ay1 <= ay0:
                    continue

                X = np.arange(ax0, ax1, dtype=np.float32)[None, :]
                Y = np.arange(ay0, ay1, dtype=np.float32)[:, None]

                d_upper = _point_to_segment_dist(X, Y, S[0], S[1], E[0], E[1])
                d_fore = _point_to_segment_dist(X, Y, E[0], E[1], wex, wey)

                s_cap = (d_upper - d_fore) - shift
                if has_plane:
                    s_plane = ((X - E[0]) * nx + (Y - E[1]) * ny) - shift
                    s_val = (1.0 - beta) * s_plane + beta * s_cap
                else:
                    s_val = s_cap

                if feather > 0.5:
                    u_t = np.clip((s_val + half_f) / feather, 0.0, 1.0)
                    w_ax = 0.5 * (1.0 - np.cos(np.pi * u_t)).astype(np.float32)
                    seam_raw = (4.0 * w_ax * (1.0 - w_ax)).astype(np.float32)
                else:
                    w_ax = (s_val >= 0.0).astype(np.float32)
                    seam_raw = np.exp(-((s_val / 3.0) ** 2)).astype(np.float32)

                g_fore = _smoothstep_falloff(d_fore, r_arm, r_outer).astype(np.float32)
                g_upper = _smoothstep_falloff(d_upper, r_arm, r_outer).astype(np.float32)
                g_elbow = _smoothstep_falloff(np.minimum(d_upper, d_fore), r_arm, r_outer).astype(np.float32)

                wf_roi = w_ax * g_fore
                wu_roi = (1.0 - w_ax) * g_upper
                ws_roi = seam_raw * g_elbow

                w_fore_all[ay0:ay1, ax0:ax1] = np.maximum(w_fore_all[ay0:ay1, ax0:ax1], wf_roi)
                w_upper_all[ay0:ay1, ax0:ax1] = np.maximum(w_upper_all[ay0:ay1, ax0:ax1], wu_roi)
                w_seam_all[ay0:ay1, ax0:ax1] = np.maximum(w_seam_all[ay0:ay1, ax0:ax1], ws_roi)

            if torso_handling == "arms_only":
                fore_m = np.clip(m2d * w_fore_all, 0.0, 1.0)
                upper_m = np.clip(m2d * w_upper_all, 0.0, 1.0)
            else:  # keep_in_upper (exact partition of unity: upper + fore == m2d)
                fore_m = np.clip(m2d * w_fore_all, 0.0, 1.0)
                upper_m = np.clip(m2d * (1.0 - w_fore_all), 0.0, 1.0)

            seam_m = np.clip(m2d * w_seam_all, 0.0, 1.0)
            if upper_arr is not None:
                upper_arr[t] = upper_m
            if fore_arr is not None:
                fore_arr[t] = fore_m
            if seam_arr is not None:
                seam_arr[t] = seam_m

            # Build diagnostic debug_overlay ONLY when Slot 3 is wired downstream
            if debug_arr is not None:
                if images is not None:
                    base = _img_frame_u8(images, t, mw, mh)
                    dbg = base.astype(np.float32) / 255.0
                else:
                    dbg = np.full((mh, mw, 3), (18 / 255.0, 24 / 255.0, 27 / 255.0), dtype=np.float32)

                a_u = (upper_m * 0.42)[:, :, None]
                dbg = dbg * (1.0 - a_u) + teal[None, None, :] * a_u
                a_f = (fore_m * 0.50)[:, :, None]
                dbg = dbg * (1.0 - a_f) + amber[None, None, :] * a_f
                a_s = (seam_m * 0.65)[:, :, None]
                dbg = dbg * (1.0 - a_s) + magenta[None, None, :] * a_s

                dbg_u8 = np.clip(dbg * 255.0, 0, 255).astype(np.uint8)
                line_t = max(2, int(round(min(mw, mh) / 360.0)))
                for sk, S, E, W, Wext, (nx, ny), r_arm in debug_arms:
                    pS = (int(round(S[0])), int(round(S[1])))
                    pE = (int(round(E[0])), int(round(E[1])))
                    pW = (int(round(W[0])), int(round(W[1])))
                    tx, ty = -ny, nx
                    cx = E[0] + nx * shift
                    cy = E[1] + ny * shift
                    c1 = (int(round(cx - tx * r_arm * 0.85)), int(round(cy - ty * r_arm * 0.85)))
                    c2 = (int(round(cx + tx * r_arm * 0.85)), int(round(cy + ty * r_arm * 0.85)))
                    cv2.line(dbg_u8, pS, pE, (94, 234, 212), line_t, cv2.LINE_AA)
                    cv2.line(dbg_u8, pE, pW, (251, 146, 60), line_t, cv2.LINE_AA)
                    cv2.line(dbg_u8, c1, c2, (245, 130, 255), max(2, line_t), cv2.LINE_AA)
                    cv2.circle(dbg_u8, pS, line_t + 3, (94, 234, 212), -1, cv2.LINE_AA)
                    cv2.circle(dbg_u8, pE, line_t + 4, (255, 255, 255), -1, cv2.LINE_AA)
                    cv2.circle(dbg_u8, pE, line_t + 2, (232, 121, 249), -1, cv2.LINE_AA)
                    cv2.circle(dbg_u8, pW, line_t + 3, (251, 146, 60), -1, cv2.LINE_AA)
                    tag = "R-E" if sk == "right" else "L-E"
                    cv2.putText(dbg_u8, tag, (pE[0] + 7, pE[1] - 7), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1, cv2.LINE_AA)

                debug_arr[t] = dbg_u8.astype(np.float32) / 255.0

        stub_m = torch.zeros((1, 1, 1), dtype=torch.float32)
        stub_i = torch.zeros((1, 1, 1, 3), dtype=torch.float32)
        return (
            torch.from_numpy(upper_arr) if upper_arr is not None else stub_m,
            torch.from_numpy(fore_arr) if fore_arr is not None else stub_m,
            torch.from_numpy(seam_arr) if seam_arr is not None else stub_m,
            torch.from_numpy(debug_arr) if debug_arr is not None else stub_i,
        )


# ---------------------------------------------------------------------------
# Shared 14-Zone Full-Body Anatomical Model (Nodes 5 & 6)
# ---------------------------------------------------------------------------

ALL_BODY_ZONES = (
    "head",
    "neck",
    "chest",
    "abs",
    "l_upper_arm",
    "r_upper_arm",
    "l_forearm",
    "r_forearm",
    "l_hand",
    "r_hand",
    "l_thigh",
    "r_thigh",
    "l_calf",
    "r_calf",
)

ZONE_ALIASES = {
    "face": "head",
    "torso": "chest,abs",
    "upper_arms": "l_upper_arm,r_upper_arm",
    "biceps": "l_upper_arm,r_upper_arm",
    "forearms": "l_forearm,r_forearm",
    "hands": "l_hand,r_hand",
    "thighs": "l_thigh,r_thigh",
    "calves": "l_calf,r_calf",
    "legs": "l_thigh,r_thigh,l_calf,r_calf",
    "arms": "l_upper_arm,r_upper_arm,l_forearm,r_forearm",
    "full_arms": "l_upper_arm,r_upper_arm,l_forearm,r_forearm,l_hand,r_hand",
    "upper_body": "chest,abs,l_upper_arm,r_upper_arm,l_forearm,r_forearm",
    "no_head_hands": "neck,chest,abs,l_upper_arm,r_upper_arm,l_forearm,r_forearm,l_thigh,r_thigh,l_calf,r_calf",
    "all": ",".join(ALL_BODY_ZONES),
}

ZONE_ADJACENCY = {
    "head": ("neck", "chest"),
    "neck": ("head", "chest", "l_upper_arm", "r_upper_arm"),
    "chest": ("neck", "abs", "l_upper_arm", "r_upper_arm", "head"),
    "abs": ("chest", "l_thigh", "r_thigh", "l_forearm", "r_forearm"),
    "l_upper_arm": ("chest", "neck", "l_forearm", "abs"),
    "r_upper_arm": ("chest", "neck", "r_forearm", "abs"),
    "l_forearm": ("l_upper_arm", "l_hand", "chest", "abs"),
    "r_forearm": ("r_upper_arm", "r_hand", "chest", "abs"),
    "l_hand": ("l_forearm", "l_thigh", "abs"),
    "r_hand": ("r_forearm", "r_thigh", "abs"),
    "l_thigh": ("abs", "r_thigh", "l_calf", "l_hand"),
    "r_thigh": ("abs", "l_thigh", "r_calf", "r_hand"),
    "l_calf": ("l_thigh", "r_calf"),
    "r_calf": ("r_thigh", "l_calf"),
}


def _parse_zone_set(zone_str):
    out = set()
    raw = (zone_str or "").strip().lower()
    if not raw or raw == "none":
        return out
    tokens = [t.strip() for t in raw.replace(";", ",").replace(" ", ",").split(",") if t.strip()]
    for tok in tokens:
        if tok in ZONE_ALIASES:
            for sub in ZONE_ALIASES[tok].split(","):
                if sub in ALL_BODY_ZONES:
                    out.add(sub)
        elif tok in ALL_BODY_ZONES:
            out.add(tok)
    return out


def _point_to_quad_signed_dist(X, Y, pts_poly):
    """Vectorized signed distance to a convex/simple 2D polygon: negative inside, positive outside."""
    poly = np.array(pts_poly, dtype=np.float32)
    n = len(poly)
    grid_shape = np.broadcast_shapes(np.shape(X), np.shape(Y))
    min_d = np.full(grid_shape, 1e9, dtype=np.float32)
    for i in range(n):
        ax, ay = float(poly[i, 0]), float(poly[i, 1])
        bx, by = float(poly[(i + 1) % n, 0]), float(poly[(i + 1) % n, 1])
        d = _point_to_segment_dist(X, Y, ax, ay, bx, by)
        min_d = np.minimum(min_d, d)

    # Vectorized ray-casting point-in-polygon check
    inside = np.zeros(grid_shape, dtype=bool)
    j = n - 1
    for i in range(n):
        xi, yi = float(poly[i, 0]), float(poly[i, 1])
        xj, yj = float(poly[j, 0]), float(poly[j, 1])
        cond = ((yi > Y) != (yj > Y)) & (X < (xj - xi) * (Y - yi) / ((yj - yi) + 1e-9) + xi)
        inside ^= cond
        j = i
    return np.where(inside, -min_d, min_d).astype(np.float32)


def _extract_18_and_extremities(person, w, h, dst_w, dst_h):
    """Return dict of joint_id (0..17) + 'l_hand_tip', 'r_hand_tip', 'face_center', 'face_radius' in (dst_w, dst_h)."""
    out = {}
    if person is None:
        return out
    pts, _ = _to_pixels(person.get("pose_keypoints_2d") or [], w, h)
    sx = dst_w / max(1.0, float(w))
    sy = dst_h / max(1.0, float(h))
    for i in range(min(18, len(pts))):
        x, y, c = pts[i]
        if c > 0.1:
            out[i] = (x * sx, y * sy, c)

    for hk, tk in (("hand_left_keypoints_2d", "l_hand_pts"), ("hand_right_keypoints_2d", "r_hand_pts")):
        hpts, _ = _to_pixels(person.get(hk) or [], w, h)
        valid = [(x * sx, y * sy) for (x, y, c) in hpts if c > 0.1]
        if valid:
            out[tk] = valid

    fpts, _ = _to_pixels(person.get("face_keypoints_2d") or [], w, h)
    valid_f = [(x * sx, y * sy) for (x, y, c) in fpts if c > 0.1]
    if len(valid_f) >= 5:
        fxs = [p[0] for p in valid_f]
        fys = [p[1] for p in valid_f]
        out["face_center"] = (0.5 * (min(fxs) + max(fxs)), 0.5 * (min(fys) + max(fys)))
        out["face_radius"] = max(12.0, 0.55 * max(max(fxs) - min(fxs), max(fys) - min(fys)))
    return out


def _build_zone_primitives(jmap):
    """Build geometric descriptors (segments, quads, circles, sample points) for all visible 14 zones."""
    def pt(idx):
        v = jmap.get(idx)
        return (v[0], v[1]) if v is not None else None

    neck = pt(1)
    rsh, rel, rwr = pt(2), pt(3), pt(4)
    lsh, lel, lwr = pt(5), pt(6), pt(7)
    rhip, rkn, rank = pt(8), pt(9), pt(10)
    lhip, lkn, lank = pt(11), pt(12), pt(13)
    nose = pt(0)
    reye, leye, rear, lear = pt(14), pt(15), pt(16), pt(17)

    # Estimate torso reference scale
    sh_w = math.hypot(rsh[0] - lsh[0], rsh[1] - lsh[1]) if (rsh and lsh) else 0.0
    hip_mid = None
    if rhip and lhip:
        hip_mid = (0.5 * (rhip[0] + lhip[0]), 0.5 * (rhip[1] + lhip[1]))
    elif rhip:
        hip_mid = rhip
    elif lhip:
        hip_mid = lhip
    torso_h = math.hypot(neck[0] - hip_mid[0], neck[1] - hip_mid[1]) if (neck and hip_mid) else (sh_w * 1.45 if sh_w > 1 else 140.0)
    ref_scale = max(36.0, sh_w if sh_w > 12.0 else torso_h * 0.65)

    zones = {}

    # 1. Head / Face
    head_pts = [p for p in (nose, reye, leye, rear, lear) if p is not None]
    if "face_center" in jmap:
        fc = jmap["face_center"]
        fr = jmap["face_radius"]
        # Shift center slightly up toward crown so hair/forehead stay in head zone
        up_x, up_y = (0.0, -1.0)
        if neck is not None:
            dx, dy = fc[0] - neck[0], fc[1] - neck[1]
            dl = math.hypot(dx, dy)
            if dl > 4.0:
                up_x, up_y = dx / dl, dy / dl
        c_head = (fc[0] + up_x * fr * 0.25, fc[1] + up_y * fr * 0.25)
        zones["head"] = {"kind": "circle", "c": c_head, "r": fr * 1.25, "pts": [fc, c_head]}
    elif head_pts:
        cx = float(np.mean([p[0] for p in head_pts]))
        cy = float(np.mean([p[1] for p in head_pts]))
        r_head = max(18.0, ref_scale * 0.36)
        up_x, up_y = (0.0, -1.0)
        if neck is not None:
            dx, dy = cx - neck[0], cy - neck[1]
            dl = math.hypot(dx, dy)
            if dl > 4.0:
                up_x, up_y = dx / dl, dy / dl
        c_head = (cx + up_x * r_head * 0.30, cy + up_y * r_head * 0.30)
        zones["head"] = {"kind": "circle", "c": c_head, "r": r_head, "pts": [(cx, cy), c_head]}

    # 2. Neck / Upper Traps
    if neck is not None:
        head_ref = zones["head"]["c"] if "head" in zones else (neck[0], neck[1] - ref_scale * 0.35)
        nx_top = neck[0] + 0.48 * (head_ref[0] - neck[0])
        ny_top = neck[1] + 0.48 * (head_ref[1] - neck[1])
        zones["neck"] = {
            "kind": "seg",
            "a": (nx_top, ny_top),
            "b": neck,
            "r": max(14.0, ref_scale * 0.22),
            "pts": [(0.5 * (nx_top + neck[0]), 0.5 * (ny_top + neck[1]))],
        }

    # 3 & 4. Chest (upper 55% torso) and Abs (lower 45% torso)
    if (rsh or lsh or neck) and hip_mid is not None:
        sh_mid = (0.5 * (rsh[0] + lsh[0]), 0.5 * (rsh[1] + lsh[1])) if (rsh and lsh) else (neck or rsh or lsh)
        # Build left/right torso corners
        if rsh and lsh:
            tr_x, tr_y = rsh
            tl_x, tl_y = lsh
            sx_vec, sy_vec = lsh[0] - rsh[0], lsh[1] - rsh[1]
        else:
            sx_vec, sy_vec = ref_scale, 0.0
            tr_x, tr_y = sh_mid[0] - 0.5 * sx_vec, sh_mid[1] - 0.5 * sy_vec
            tl_x, tl_y = sh_mid[0] + 0.5 * sx_vec, sh_mid[1] + 0.5 * sy_vec

        if rhip and lhip:
            br_x, br_y = rhip
            bl_x, bl_y = lhip
        else:
            br_x, br_y = hip_mid[0] - 0.42 * sx_vec, hip_mid[1] - 0.42 * sy_vec
            bl_x, bl_y = hip_mid[0] + 0.42 * sx_vec, hip_mid[1] + 0.42 * sy_vec

        # Waist split line at 55% down from shoulders to hips
        mr_x, mr_y = tr_x + 0.55 * (br_x - tr_x), tr_y + 0.55 * (br_y - tr_y)
        ml_x, ml_y = tl_x + 0.55 * (bl_x - tl_x), tl_y + 0.55 * (bl_y - tl_y)

        # Slightly inset shoulders by 8% so deltoid edge belongs cleanly to upper_arm
        ctr_x, ctr_y = tr_x + 0.08 * (tl_x - tr_x), tr_y + 0.08 * (tl_y - tr_y)
        ctl_x, ctl_y = tl_x - 0.08 * (tl_x - tr_x), tl_y - 0.08 * (tl_y - tr_y)

        chest_poly = [(ctr_x, ctr_y), (ctl_x, ctl_y), (ml_x, ml_y), (mr_x, mr_y)]
        abs_poly = [(mr_x, mr_y), (ml_x, ml_y), (bl_x, bl_y), (br_x, br_y)]
        pad_torso = max(8.0, ref_scale * 0.08)

        chest_c = (0.25 * (ctr_x + ctl_x + ml_x + mr_x), 0.25 * (ctr_y + ctl_y + ml_y + mr_y))
        pec_r = (0.5 * (ctr_x + mr_x) * 0.55 + chest_c[0] * 0.45, 0.5 * (ctr_y + mr_y) * 0.55 + chest_c[1] * 0.45)
        pec_l = (0.5 * (ctl_x + ml_x) * 0.55 + chest_c[0] * 0.45, 0.5 * (ctl_y + ml_y) * 0.55 + chest_c[1] * 0.45)
        zones["chest"] = {"kind": "poly", "poly": chest_poly, "r": pad_torso, "pts": [chest_c, pec_r, pec_l]}

        abs_c = (0.25 * (mr_x + ml_x + bl_x + br_x), 0.25 * (mr_y + ml_y + bl_y + br_y))
        abs_u = (0.5 * (mr_x + ml_x) * 0.4 + abs_c[0] * 0.6, 0.5 * (mr_y + ml_y) * 0.4 + abs_c[1] * 0.6)
        abs_d = (0.5 * (br_x + bl_x) * 0.4 + abs_c[0] * 0.6, 0.5 * (br_y + bl_y) * 0.4 + abs_c[1] * 0.6)
        zones["abs"] = {"kind": "poly", "poly": abs_poly, "r": pad_torso, "pts": [abs_c, abs_u, abs_d]}

    # 5-10. Arms (Upper Arm, Forearm, Hand) for Left & Right
    for pref, sh, el, wr, hkey in (
        ("r", rsh, rel, rwr, "r_hand_pts"),
        ("l", lsh, lel, lwr, "l_hand_pts"),
    ):
        if sh and el:
            lu = max(12.0, math.hypot(el[0] - sh[0], el[1] - sh[1]))
            zones[f"{pref}_upper_arm"] = {
                "kind": "seg",
                "a": sh,
                "b": el,
                "r": max(15.0, lu * 0.30),
                "pts": [
                    (sh[0] + 0.35 * (el[0] - sh[0]), sh[1] + 0.35 * (el[1] - sh[1])),
                    (sh[0] + 0.65 * (el[0] - sh[0]), sh[1] + 0.65 * (el[1] - sh[1])),
                    (0.5 * (sh[0] + el[0]), 0.5 * (sh[1] + el[1])),
                ],
            }
        # Occluded-wrist fallback (e.g. heavy arm guard / sleeve hiding wrist keypoint)
        wr_eff = wr
        hpts = jmap.get(hkey)
        if el and wr_eff is None:
            if hpts:
                wr_eff = min(hpts, key=lambda p: (p[0] - el[0]) ** 2 + (p[1] - el[1]) ** 2)
            elif sh:
                lu_f = max(12.0, math.hypot(el[0] - sh[0], el[1] - sh[1]))
                ux_f, uy_f = (el[0] - sh[0]) / lu_f, (el[1] - sh[1]) / lu_f
                wr_eff = (el[0] + ux_f * lu_f * 0.85, el[1] + uy_f * lu_f * 0.85)

        if el and wr_eff:
            lv = max(12.0, math.hypot(wr_eff[0] - el[0], wr_eff[1] - el[1]))
            zones[f"{pref}_forearm"] = {
                "kind": "seg",
                "a": el,
                "b": wr_eff,
                "r": max(13.0, lv * 0.25),
                "pts": [
                    (el[0] + 0.35 * (wr_eff[0] - el[0]), el[1] + 0.35 * (wr_eff[1] - el[1])),
                    (el[0] + 0.68 * (wr_eff[0] - el[0]), el[1] + 0.68 * (wr_eff[1] - el[1])),
                    (0.5 * (el[0] + wr_eff[0]), 0.5 * (el[1] + wr_eff[1])),
                ],
            }
            # Hand zone past wrist: use full 21-point convex hull when landmarks exist
            # so splayed fingers/thumbs in front of torso are cleanly carved out!
            if hpts and len(hpts) >= 2:
                hc = (float(np.mean([p[0] for p in hpts])), float(np.mean([p[1] for p in hpts])))
                far = max(hpts, key=lambda p: (p[0] - wr_eff[0]) ** 2 + (p[1] - wr_eff[1]) ** 2)
                hull_in = np.array([wr_eff] + list(hpts), dtype=np.float32).reshape(-1, 1, 2)
                hull = cv2.convexHull(hull_in).reshape(-1, 2)
                if len(hull) >= 3:
                    zones[f"{pref}_hand"] = {
                        "kind": "poly",
                        "poly": [(float(p[0]), float(p[1])) for p in hull],
                        "r": max(8.0, lv * 0.11),
                        "pts": [hc, far],
                    }
                else:
                    zones[f"{pref}_hand"] = {
                        "kind": "seg",
                        "a": wr_eff,
                        "b": far,
                        "r": max(14.0, lv * 0.24),
                        "pts": [hc, far],
                    }
            elif hpts:
                hc = hpts[0]
                zones[f"{pref}_hand"] = {
                    "kind": "seg",
                    "a": wr_eff,
                    "b": hc,
                    "r": max(14.0, lv * 0.24),
                    "pts": [hc],
                }
            else:
                vx, vy = (wr_eff[0] - el[0]) / lv, (wr_eff[1] - el[1]) / lv
                tip = (wr_eff[0] + vx * lv * 0.42, wr_eff[1] + vy * lv * 0.42)
                mid_h = (wr_eff[0] + vx * lv * 0.22, wr_eff[1] + vy * lv * 0.22)
                zones[f"{pref}_hand"] = {
                    "kind": "seg",
                    "a": wr_eff,
                    "b": tip,
                    "r": max(14.0, lv * 0.24),
                    "pts": [mid_h],
                }

    # 11-14. Legs (Thigh, Calf+Foot) for Left & Right
    for pref, hp, kn, ak in (
        ("r", rhip, rkn, rank),
        ("l", lhip, lkn, lank),
    ):
        if hp and kn:
            lt = max(16.0, math.hypot(kn[0] - hp[0], kn[1] - hp[1]))
            zones[f"{pref}_thigh"] = {
                "kind": "seg",
                "a": hp,
                "b": kn,
                "r": max(20.0, lt * 0.30),
                "pts": [
                    (hp[0] + 0.38 * (kn[0] - hp[0]), hp[1] + 0.38 * (kn[1] - hp[1])),
                    (hp[0] + 0.68 * (kn[0] - hp[0]), hp[1] + 0.68 * (kn[1] - hp[1])),
                ],
            }
        if kn and ak:
            lc = max(16.0, math.hypot(ak[0] - kn[0], ak[1] - kn[1]))
            vx, vy = (ak[0] - kn[0]) / lc, (ak[1] - kn[1]) / lc
            foot_end = (ak[0] + vx * lc * 0.24, ak[1] + vy * lc * 0.24)
            zones[f"{pref}_calf"] = {
                "kind": "seg",
                "a": kn,
                "b": foot_end,
                "r": max(16.0, lc * 0.24),
                "pts": [
                    (kn[0] + 0.42 * (ak[0] - kn[0]), kn[1] + 0.42 * (ak[1] - kn[1])),
                    (kn[0] + 0.78 * (ak[0] - kn[0]), kn[1] + 0.78 * (ak[1] - kn[1])),
                ],
            }

    return zones


def _zone_signed_distance(X, Y, zspec):
    """Signed distance outside a zone's anatomical volume (negative inside, 0 on border, positive outside)."""
    kind = zspec["kind"]
    if kind == "circle":
        cx, cy = zspec["c"]
        return (np.hypot(X - cx, Y - cy) - float(zspec["r"])).astype(np.float32)
    if kind == "poly":
        return (_point_to_quad_signed_dist(X, Y, zspec["poly"]) - float(zspec["r"])).astype(np.float32)
    ax, ay = zspec["a"]
    bx, by = zspec["b"]
    return (_point_to_segment_dist(X, Y, ax, ay, bx, by) - float(zspec["r"])).astype(np.float32)


def _compute_adaptive_skin_prob(frame_rgb_u8, y0, y1, x0, x1, m_crop, X, Y, zones, jmap, skin_tolerance):
    """Self-calibrating per-frame skin likelihood map in [0, 1] using CIE-LAB + YCrCb.
    Anchors skin reference strictly on the actor's visible face/neck in the full frame
    (works even when head is outside body_mask, and never samples torso clothing or arm
    guards), falling back to highest-confidence YCrCb skin inside body_mask on headless crops.
    """
    fh, fw = frame_rgb_u8.shape[:2]
    rgb_crop_u8 = frame_rgb_u8[y0:y1, x0:x1]
    ch, cw = m_crop.shape
    lab = cv2.cvtColor(rgb_crop_u8, cv2.COLOR_RGB2LAB).astype(np.float32)
    ycrcb = cv2.cvtColor(rgb_crop_u8, cv2.COLOR_RGB2YCrCb).astype(np.float32)
    L, A, B = lab[:, :, 0], lab[:, :, 1], lab[:, :, 2]
    Cr, Cb = ycrcb[:, :, 1], ycrcb[:, :, 2]

    def _ycc_prior(cr_arr, cb_arr):
        cr_lo = np.clip((cr_arr - 120.0) / 14.0, 0.0, 1.0)
        cr_hi = np.clip((192.0 - cr_arr) / 14.0, 0.0, 1.0)
        cb_lo = np.clip((cb_arr - 66.0) / 14.0, 0.0, 1.0)
        cb_hi = np.clip((142.0 - cb_arr) / 14.0, 0.0, 1.0)
        return (cr_lo * cr_hi * cb_lo * cb_hi).astype(np.float32)

    prior_ycc = _ycc_prior(Cr, Cb)
    body_bin = m_crop > 0.35

    # Primary skin anchor: sample face ROI directly from full frame (works even if head is excluded from body_mask!)
    Ls, As, Bs = None, None, None
    face_c, face_r = None, None
    if "face_center" in jmap and "face_radius" in jmap:
        face_c = jmap["face_center"]
        face_r = float(jmap["face_radius"]) * 0.65
    elif "head" in zones:
        face_c = zones["head"]["c"]
        face_r = float(zones["head"]["r"]) * 0.55

    if face_c is not None and face_r is not None and face_r >= 6.0:
        fx0 = max(0, int(math.floor(face_c[0] - face_r)))
        fx1 = min(fw, int(math.ceil(face_c[0] + face_r)) + 1)
        fy0 = max(0, int(math.floor(face_c[1] - face_r)))
        fy1 = min(fh, int(math.ceil(face_c[1] + face_r)) + 1)
        if fx1 > fx0 + 4 and fy1 > fy0 + 4:
            f_rgb = frame_rgb_u8[fy0:fy1, fx0:fx1]
            f_lab = cv2.cvtColor(f_rgb, cv2.COLOR_RGB2LAB).astype(np.float32)
            f_ycc = cv2.cvtColor(f_rgb, cv2.COLOR_RGB2YCrCb).astype(np.float32)
            f_pri = _ycc_prior(f_ycc[:, :, 1], f_ycc[:, :, 2])
            fX = np.arange(fx0, fx1, dtype=np.float32)[None, :]
            fY = np.arange(fy0, fy1, dtype=np.float32)[:, None]
            f_ok = (np.hypot(fX - face_c[0], fY - face_c[1]) <= face_r) & (f_pri > 0.52)
            if int(f_ok.sum()) >= 40:
                Ls = f_lab[:, :, 0][f_ok]
                As = f_lab[:, :, 1][f_ok]
                Bs = f_lab[:, :, 2][f_ok]

    if Ls is None:
        anchor_mask = np.zeros((ch, cw), dtype=bool)
        if "neck" in zones:
            anchor_mask |= (_zone_signed_distance(X, Y, zones["neck"]) <= 0.0)
        samples_mask = anchor_mask & body_bin & (prior_ycc > 0.50)
        if int(samples_mask.sum()) < 40:
            samples_mask = body_bin & (prior_ycc > 0.72)
        if int(samples_mask.sum()) < 30:
            sp = cv2.GaussianBlur(prior_ycc, (5, 5), 0.0)
            return np.clip(sp, 0.0, 1.0).astype(np.float32)
        Ls = L[samples_mask]
        As = A[samples_mask]
        Bs = B[samples_mask]
    L_med, A_med, B_med = float(np.median(Ls)), float(np.median(As)), float(np.median(Bs))
    # Floor MADs so uniform studio lighting doesn't over-tighten into brittle rejection
    L_sig = max(24.0, float(np.median(np.abs(Ls - L_med))) * 2.2)
    A_sig = max(5.5, float(np.median(np.abs(As - A_med))) * 1.8)
    B_sig = max(6.5, float(np.median(np.abs(Bs - B_med))) * 1.8)

    d_chroma = np.hypot((A - A_med) / A_sig, (B - B_med) / B_sig)
    d_luma = np.abs(L - L_med) / L_sig
    dist = np.hypot(d_chroma, 0.42 * d_luma)

    tol = float(np.clip(skin_tolerance, 0.10, 1.00))
    thresh = 1.05 + 2.65 * tol  # tol=0.50 -> 2.38 robust sigmas
    p_lab = np.clip((thresh + 0.65 - dist) / 1.30, 0.0, 1.0)
    skin_prob = (p_lab * (0.20 + 0.80 * prior_ycc)).astype(np.float32)

    # Spatial cleanup: close tiny pore/hair speckles without bleeding across arm-guard edges
    k_close = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))
    skin_u8 = np.clip(skin_prob * 255.0, 0, 255).astype(np.uint8)
    skin_u8 = cv2.morphologyEx(skin_u8, cv2.MORPH_CLOSE, k_close, iterations=1)
    skin_u8 = cv2.medianBlur(skin_u8, 3)
    skin_clean = cv2.GaussianBlur(skin_u8.astype(np.float32) / 255.0, (3, 3), 0.0)
    return np.clip(skin_clean, 0.0, 1.0).astype(np.float32)


def _resolve_target_person_per_frame(num_frames, kps_list, has_track_data, avail_ids, selection_mode, person_indices, mask_np, mw, mh):
    """Shared multi-person selector used by AnatomicalLimbSplitMask, AnatomicalBodyZoneMask, and PoseToSectionalPoints."""
    per_frame_person = [None] * num_frames
    if has_track_data and selection_mode == "track_id":
        wanted = _parse_indices(person_indices, avail_ids)
        for t in range(num_frames):
            people = (kps_list[min(t, len(kps_list) - 1)] or {}).get("people") or []
            for p in people:
                if int(p.get("track_id", -1)) in wanted:
                    per_frame_person[t] = p
                    break
    elif has_track_data and selection_mode == "auto_mask" and mask_np is not None:
        votes = {}
        prev_c = None
        for t in range(num_frames):
            fdict = kps_list[min(t, len(kps_list) - 1)] or {}
            w = int(fdict.get("canvas_width") or mw)
            h = int(fdict.get("canvas_height") or mh)
            m2d = mask_np[min(t, mask_np.shape[0] - 1)]
            best_tid, best_sc, best_c = None, -1.0, None
            for p in fdict.get("people") or []:
                sc, c = _score_person_against_mask(p, m2d, w, h, prev_center=prev_c)
                if sc > best_sc:
                    best_sc, best_tid, best_c = sc, int(p.get("track_id", -1)), c
            if best_tid is not None and best_sc > 0.0:
                votes[best_tid] = votes.get(best_tid, 0.0) + best_sc
                prev_c = best_c
        if votes:
            winner = max(votes.items(), key=lambda kv: kv[1])[0]
            for t in range(num_frames):
                people = (kps_list[min(t, len(kps_list) - 1)] or {}).get("people") or []
                for p in people:
                    if int(p.get("track_id", -1)) == winner:
                        per_frame_person[t] = p
                        break
    else:
        prev_c = None
        for t in range(num_frames):
            fdict = kps_list[min(t, len(kps_list) - 1)] or {}
            w = int(fdict.get("canvas_width") or mw)
            h = int(fdict.get("canvas_height") or mh)
            people = fdict.get("people") or []
            if mask_np is not None:
                m2d = mask_np[min(t, mask_np.shape[0] - 1)]
                best_p, best_sc, best_c = None, -1.0, None
                for p in people:
                    sc, c = _score_person_against_mask(p, m2d, w, h, prev_center=prev_c)
                    if sc > best_sc:
                        best_sc, best_p, best_c = sc, p, c
                if best_p is not None:
                    per_frame_person[t] = best_p
                    prev_c = best_c
            elif people:
                wanted = _parse_indices(person_indices, list(range(len(people))))
                chosen = next((people[i] for i in range(len(people)) if i in wanted), people[0])
                per_frame_person[t] = chosen
    return per_frame_person


def _smooth_full_body_tracks(num_frames, per_frame_person, kps_list, dst_w, dst_h, smooth_radius):
    """Extract and temporally smooth all 18 COCO-18 joints (+ face/hand anchors) across the clip."""
    raw_maps = []
    for t in range(num_frames):
        fdict = kps_list[min(t, len(kps_list) - 1)] or {}
        w = int(fdict.get("canvas_width") or dst_w)
        h = int(fdict.get("canvas_height") or dst_h)
        raw_maps.append(_extract_18_and_extremities(per_frame_person[t], w, h, dst_w, dst_h))

    smoothed_joints = {}
    for jid in range(18):
        raw_seq = [(rm[jid][0], rm[jid][1]) if jid in rm else None for rm in raw_maps]
        smoothed_joints[jid] = _smooth_joint_track(raw_seq, int(smooth_radius))

    # Build per-frame smoothed joint maps preserving face/hand details & original confidence
    out_maps = []
    for t in range(num_frames):
        jm = {}
        rm = raw_maps[t]
        for jid in range(18):
            sp = smoothed_joints[jid][t]
            if sp is not None:
                conf = rm[jid][2] if jid in rm else 0.35
                jm[jid] = (sp[0], sp[1], conf)
        for extra_k in ("face_center", "face_radius", "l_hand_pts", "r_hand_pts"):
            if extra_k in rm:
                jm[extra_k] = rm[extra_k]
        out_maps.append(jm)
    return out_maps, raw_maps


# ---------------------------------------------------------------------------
# Node 5: AnatomicalBodyZoneMask (Tier 1 — Full-Body 14-Zone Sectional Mask)
# ---------------------------------------------------------------------------

class AnatomicalBodyZoneMask:
    CATEGORY = "Pose Track & Scale"
    DESCRIPTION = (
        "Full-body 14-zone anatomical sectional mask partitioner (head, neck, "
        "chest, abs, left/right upper arm, forearm, hand, thigh, calf) driven "
        "by temporally smoothed DWPose / PoseTrackAssignIDs skeletons — zero "
        "extra VRAM or neural models. Click body parts directly on the AusBoss "
        "body-map SVG to include or hold out any combination of zones. Uses "
        "anatomical signed-volume distances with smooth softmax joint feathering "
        "(joint_feather_px) so selected_mask + excluded_mask == body_mask with "
        "zero seams at shoulders, elbows, wrists, neck, waist, or hips. Includes "
        "upper_arm_extra_px to add localized bicep-peak headroom (+25-45px) "
        "without expanding chest beads, face, or forearms."
    )
    SEARCH_ALIASES = [
        "body zone mask",
        "anatomical body mask",
        "sectional body mask",
        "part mask",
        "14 zone mask",
        "bicep headroom",
        "chest mask",
        "holdout limbs",
    ]

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "body_mask": (
                    "MASK",
                    {
                        "tooltip": (
                            "Full or partial subject body mask batch (T, H, W) to "
                            "partition into included vs. excluded anatomical zones."
                        )
                    },
                ),
                "selection_mode": (
                    ["track_id", "auto_mask"],
                    {
                        "default": "track_id",
                        "tooltip": (
                            "How the target actor is selected in multi-person "
                            "shots. track_id uses person_indices from "
                            "PoseTrackAssignIDs; auto_mask votes clip-wide "
                            "against body_mask."
                        ),
                    },
                ),
                "person_indices": (
                    "STRING",
                    {
                        "default": "0",
                        "tooltip": "Target Track ID (e.g. '0' or '1') when selection_mode is track_id.",
                    },
                ),
                "include_zones": (
                    "STRING",
                    {
                        "default": "chest,abs,l_upper_arm,r_upper_arm",
                        "tooltip": (
                            "Comma-separated body zones to include in selected_mask "
                            "(click the body-map SVG or type zone IDs: head, neck, "
                            "chest, abs, l_upper_arm, r_upper_arm, l_forearm, "
                            "r_forearm, l_hand, r_hand, l_thigh, r_thigh, l_calf, "
                            "r_calf; aliases: torso, biceps, forearms, hands, legs)."
                        ),
                    },
                ),
                "joint_feather_px": (
                    "INT",
                    {
                        "default": 24,
                        "min": 0,
                        "max": 128,
                        "step": 1,
                        "tooltip": (
                            "Smooth overlap feather width (in pixels) across every "
                            "joint boundary between included and excluded zones "
                            "(16-32px prevents seams at shoulders, elbows, neck, "
                            "and waist; 0 = hard boundary)."
                        ),
                    },
                ),
                "temporal_smooth_radius": (
                    "INT",
                    {
                        "default": 2,
                        "min": 0,
                        "max": 24,
                        "step": 1,
                        "tooltip": (
                            "Gaussian temporal smoothing radius (in frames) across "
                            "all 18 body joints (2 = 5-frame window) to eliminate "
                            "DWPose joint jitter at zone boundaries."
                        ),
                    },
                ),
                "zone_expand_px": (
                    "INT",
                    {
                        "default": 0,
                        "min": -64,
                        "max": 64,
                        "step": 1,
                        "tooltip": (
                            "Optional morphological grow (+) or shrink (-) in pixels "
                            "applied to selected_mask after partitioning."
                        ),
                    },
                ),
                "upper_arm_extra_px": (
                    "INT",
                    {
                        "default": 0,
                        "min": 0,
                        "max": 96,
                        "step": 1,
                        "tooltip": (
                            "Extra outward dilation (in pixels) applied ONLY to "
                            "included upper arms (l_upper_arm / r_upper_arm) to "
                            "create headroom for curled bicep peaks (+25-45px) "
                            "without expanding chest ornaments, face, or forearms."
                        ),
                    },
                ),
                "partition_mode": (
                    ["soft_partition", "capsule_isolated"],
                    {
                        "default": "soft_partition",
                        "tooltip": (
                            "soft_partition: exact partition of unity across all "
                            "visible body zones (selected + excluded == body_mask, "
                            "zero gaps). capsule_isolated: restricts selected_mask "
                            "strictly within the included zones' geometric capsules."
                        ),
                    },
                ),
                "occluding_limb_guard": (
                    "BOOLEAN",
                    {
                        "default": True,
                        "tooltip": (
                            "Gives excluded foreground extremities (hands, forearms, "
                            "head — plus excluded upper arms over torso) priority "
                            "whenever they cross in front of chest/abs, and stops "
                            "zone_expand_px from bleeding over excluded hands or arms."
                        ),
                    },
                ),
                "surface_filter": (
                    ["all_pixels", "bare_skin_only", "clothing_gear_only"],
                    {
                        "default": "all_pixels",
                        "tooltip": (
                            "Choose whether selected zones keep all pixels inside "
                            "body_mask (skin + clothing/arm guards), ONLY bare skin "
                            "(auto-calibrated from the actor's live-lit face/neck "
                            "to reject arm guards/garments), or ONLY clothing/gear "
                            "(isolates arm guards, armor, or dhoti). Requires images wired."
                        ),
                    },
                ),
                "skin_tolerance": (
                    "FLOAT",
                    {
                        "default": 0.50,
                        "min": 0.10,
                        "max": 1.00,
                        "step": 0.05,
                        "tooltip": (
                            "Chroma/luma match tolerance when surface_filter is "
                            "bare_skin_only or clothing_gear_only. Lower (0.25-0.40) "
                            "strictly rejects warm leather/brass arm guards; higher "
                            "(0.60-0.85) retains heavily shadowed skin or body paint."
                        ),
                    },
                ),
            },
            "optional": {
                "pose_track_data": (
                    "POSE_TRACK_DATA",
                    {"tooltip": "Preferred: cached persistent tracks from Pose Track Assign IDs."},
                ),
                "pose_keypoint": (
                    "POSE_KEYPOINT",
                    {"tooltip": "Fallback: raw POSE_KEYPOINT from DWPreprocessor."},
                ),
                "images": (
                    "IMAGE",
                    {
                        "tooltip": (
                            "Source video batch used for debug_overlay AND required "
                            "when surface_filter is bare_skin_only or clothing_gear_only."
                        )
                    },
                ),
                "occluder_mask": (
                    "MASK",
                    {
                        "tooltip": (
                            "Optional external foreground occluder mask (e.g., another "
                            "person's hand, weapon, or FrameMaskEditor exclude_mask). "
                            "Subtracted cleanly from selected_mask after expansion and "
                            "added to excluded_mask."
                        )
                    },
                ),
                "wired_outputs": (
                    "STRING",
                    {
                        "default": "",
                        "tooltip": "Internal auto-synced active output slots used to skip rendering unwired heavy video outputs.",
                    },
                ),
            },
            "hidden": {
                "unique_id": "UNIQUE_ID",
                "prompt": "PROMPT",
            },
        }

    @classmethod
    def IS_CHANGED(cls, wired_outputs="", **kwargs):
        return str(wired_outputs or "")

    RETURN_TYPES = ("MASK", "MASK", "MASK", "IMAGE")
    RETURN_NAMES = ("selected_mask", "excluded_mask", "joint_seam_band_mask", "debug_overlay")
    OUTPUT_TOOLTIPS = (
        "Combined mask of all included anatomical zones (respecting occluding_limb_guard, surface_filter, zone_expand_px, upper_arm_extra_px, and occluder_mask).",
        "Holdout mask of all excluded body zones, foreground occluding limbs, and filtered clothing/skin (exact complement of selected_mask in soft_partition mode).",
        "Smooth overlap band peaking at 1.0 along every joint seam between included and excluded zones.",
        "Color-coded diagnostic preview (teal = included zones, amber = excluded holdout, magenta = joint seam bands + smoothed skeleton).",
    )
    FUNCTION = "partition_body_zones"

    def partition_body_zones(
        self,
        body_mask,
        selection_mode="track_id",
        person_indices="0",
        include_zones="chest,abs,l_upper_arm,r_upper_arm",
        joint_feather_px=24,
        temporal_smooth_radius=2,
        zone_expand_px=0,
        upper_arm_extra_px=0,
        partition_mode="soft_partition",
        occluding_limb_guard=True,
        surface_filter="all_pixels",
        skin_tolerance=0.50,
        pose_track_data=None,
        pose_keypoint=None,
        images=None,
        occluder_mask=None,
        wired_outputs="",
        unique_id=None,
        prompt=None,
    ):
        if pose_track_data is None and pose_keypoint is None:
            raise ValueError("Connect either 'pose_track_data' (from PoseTrackAssignIDs) or 'pose_keypoint' (from DWPreprocessor).")

        active_slots = _resolve_active_output_slots(unique_id, prompt, wired_outputs, 4)
        need_sel = 0 in active_slots
        need_exc = 1 in active_slots
        need_seam = 2 in active_slots
        need_dbg = 3 in active_slots

        if body_mask.ndim == 2:
            body_mask = body_mask.unsqueeze(0)
        mask_np = body_mask.detach().cpu().numpy().astype(np.float32, copy=False)
        num_frames, mh, mw = mask_np.shape

        has_track_data = pose_track_data is not None
        if has_track_data:
            kps_list = copy.deepcopy(pose_track_data.get("frames") or [])
            avail_ids = list((pose_track_data.get("tracks") or {}).keys())
        else:
            kps_list = copy.deepcopy(pose_keypoint) if isinstance(pose_keypoint, list) else [copy.deepcopy(pose_keypoint)]
            avail_ids = []

        occ_ext_np = None
        if occluder_mask is not None:
            if occluder_mask.ndim == 2:
                occluder_mask = occluder_mask.unsqueeze(0)
            occ_ext_np = occluder_mask.detach().cpu().numpy().astype(np.float32, copy=False)

        surf_mode = str(surface_filter or "all_pixels")
        if surf_mode != "all_pixels" and images is None:
            print(f"[AnatomicalBodyZoneMask] surface_filter='{surf_mode}' requires 'images' connected; falling back to all_pixels.")
            surf_mode = "all_pixels"
        need_frame_rgb = (images is not None) and (need_dbg or surf_mode != "all_pixels")

        inc_set = _parse_zone_set(include_zones)
        per_frame_person = _resolve_target_person_per_frame(
            num_frames, kps_list, has_track_data, avail_ids, selection_mode, person_indices, mask_np, mw, mh
        )
        smooth_maps, _ = _smooth_full_body_tracks(
            num_frames, per_frame_person, kps_list, mw, mh, int(temporal_smooth_radius)
        )

        feather = float(max(0, int(joint_feather_px)))
        tau = max(1.0, feather / 3.2)
        cap_px = max(16.0, feather * 0.9)
        has_torso_inc = ("chest" in inc_set) or ("abs" in inc_set)
        fg_limb_names = {"l_hand", "r_hand", "l_forearm", "r_forearm", "head"}
        if has_torso_inc:
            fg_limb_names |= {"l_upper_arm", "r_upper_arm"}

        k_expand = (
            cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * abs(int(zone_expand_px)) + 1, 2 * abs(int(zone_expand_px)) + 1))
            if int(zone_expand_px) != 0
            else None
        )
        k_bicep = (
            cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * int(upper_arm_extra_px) + 1, 2 * int(upper_arm_extra_px) + 1))
            if int(upper_arm_extra_px) > 0
            else None
        )

        sel_arr = np.empty((num_frames, mh, mw), dtype=np.float32) if need_sel else None
        exc_arr = np.empty((num_frames, mh, mw), dtype=np.float32) if need_exc else None
        seam_arr = np.empty((num_frames, mh, mw), dtype=np.float32) if need_seam else None
        dbg_arr = np.empty((num_frames, mh, mw, 3), dtype=np.float32) if need_dbg else None
        teal = np.array([0.18, 0.83, 0.75], dtype=np.float32)
        amber = np.array([0.98, 0.57, 0.24], dtype=np.float32)
        magenta = np.array([0.91, 0.47, 0.98], dtype=np.float32)

        for t in range(num_frames):
            m2d = np.clip(mask_np[t], 0.0, 1.0)
            zones = _build_zone_primitives(smooth_maps[t])
            sel_m = np.zeros((mh, mw), dtype=np.float32)
            exc_m = np.zeros((mh, mw), dtype=np.float32)
            seam_m = np.zeros((mh, mw), dtype=np.float32)
            bicep_only = np.zeros((mh, mw), dtype=np.float32)
            fg_guard_full = np.zeros((mh, mw), dtype=np.float32)

            frame_rgb_u8 = _img_frame_u8(images, t, mw, mh) if need_frame_rgb else None

            ys_nz, xs_nz = np.where(m2d > 1e-3)
            if len(ys_nz) > 0 and zones:
                y0, y1 = int(ys_nz.min()), int(ys_nz.max()) + 1
                x0, x1 = int(xs_nz.min()), int(xs_nz.max()) + 1
                X = np.arange(x0, x1, dtype=np.float32)[None, :]
                Y = np.arange(y0, y1, dtype=np.float32)[:, None]
                m_crop = m2d[y0:y1, x0:x1]

                z_names = list(zones.keys())
                sd_stack = np.stack([_zone_signed_distance(X, Y, zones[zn]) for zn in z_names], axis=0)  # (Z, ch, cw)
                inc_mask_bool = np.array([zn in inc_set for zn in z_names], dtype=bool)

                # Fair interior SDF capping: prevents giant torso quads (-120px deep) from
                # drowning out thinner overlapping hands/forearms (-25px deep) in softmax!
                sd_fair = np.where(sd_stack < 0.0, -cap_px * np.tanh(-sd_stack / cap_px), sd_stack)

                if feather > 0.5:
                    logits = -sd_fair / tau
                    logits -= logits.max(axis=0, keepdims=True)
                    exps = np.exp(np.clip(logits, -40.0, 0.0))
                    probs = exps / np.maximum(exps.sum(axis=0, keepdims=True), 1e-8)
                else:
                    best_idx = np.argmin(sd_fair, axis=0)
                    probs = np.zeros_like(sd_fair, dtype=np.float32)
                    for zi in range(len(z_names)):
                        probs[zi] = (best_idx == zi).astype(np.float32)

                w_inc = probs[inc_mask_bool].sum(axis=0) if inc_mask_bool.any() else np.zeros_like(m_crop)
                w_inc = np.clip(w_inc, 0.0, 1.0)

                # Foreground Limb Occlusion Guard: excluded hands/forearms/head (and excluded
                # upper arms over torso) carve cleanly out of included torso/chest masks!
                if bool(occluding_limb_guard) and inc_mask_bool.any():
                    exc_fg_bool = np.array(
                        [(zn in fg_limb_names) and (zn not in inc_set) for zn in z_names],
                        dtype=bool,
                    )
                    if exc_fg_bool.any():
                        min_fg_sd = sd_stack[exc_fg_bool].min(axis=0)
                        fg_fade = max(6.0, feather * 0.45)
                        fg_occ = _smoothstep_falloff(min_fg_sd, 0.0, fg_fade).astype(np.float32)
                        w_inc = w_inc * (1.0 - fg_occ)
                        fg_guard_full[y0:y1, x0:x1] = fg_occ

                # Adaptive Skin vs. Clothing / Arm-Guard Surface Filter (requires images)
                if surf_mode != "all_pixels" and frame_rgb_u8 is not None and inc_mask_bool.any():
                    skin_prob = _compute_adaptive_skin_prob(
                        frame_rgb_u8, y0, y1, x0, x1, m_crop, X, Y, zones, smooth_maps[t], float(skin_tolerance)
                    )
                    if surf_mode == "bare_skin_only":
                        w_inc = w_inc * skin_prob
                    elif surf_mode == "clothing_gear_only":
                        w_inc = w_inc * (1.0 - skin_prob)

                w_inc = np.clip(w_inc, 0.0, 1.0)
                w_exc = 1.0 - w_inc

                if partition_mode == "capsule_isolated" and inc_mask_bool.any():
                    min_inc_sd = sd_stack[inc_mask_bool].min(axis=0)
                    gate = _smoothstep_falloff(min_inc_sd, 4.0, max(12.0, feather * 0.8 + 8.0)).astype(np.float32)
                    w_inc = w_inc * gate

                sel_m[y0:y1, x0:x1] = np.clip(m_crop * w_inc, 0.0, 1.0)
                exc_m[y0:y1, x0:x1] = np.clip(m_crop * w_exc, 0.0, 1.0)
                seam_m[y0:y1, x0:x1] = np.clip(m_crop * (4.0 * w_inc * (1.0 - w_inc)), 0.0, 1.0)

                if k_bicep is not None:
                    bicep_bool = np.array([zn in ("l_upper_arm", "r_upper_arm") and (zn in inc_set) for zn in z_names], dtype=bool)
                    if bicep_bool.any():
                        w_bi = np.clip(probs[bicep_bool].sum(axis=0), 0.0, 1.0)
                        if bool(occluding_limb_guard):
                            w_bi = w_bi * (1.0 - fg_guard_full[y0:y1, x0:x1])
                        bicep_only[y0:y1, x0:x1] = np.clip(m_crop * w_bi, 0.0, 1.0)
            elif len(ys_nz) > 0:
                exc_m = m2d.copy()

            if k_expand is not None:
                if int(zone_expand_px) > 0:
                    sel_m = cv2.dilate(sel_m, k_expand, iterations=1)
                    if bool(occluding_limb_guard):
                        sel_m = sel_m * (1.0 - fg_guard_full)
                else:
                    sel_m = cv2.erode(sel_m, k_expand, iterations=1)

            if k_bicep is not None and float(bicep_only.max()) > 1e-4:
                bicep_dil = cv2.dilate(bicep_only, k_bicep, iterations=1)
                if bool(occluding_limb_guard):
                    bicep_dil = bicep_dil * (1.0 - fg_guard_full)
                sel_m = np.maximum(sel_m, bicep_dil)

            if occ_ext_np is not None:
                occ_f = np.clip(occ_ext_np[min(t, occ_ext_np.shape[0] - 1)], 0.0, 1.0)
                if occ_f.shape != (mh, mw):
                    occ_f = cv2.resize(occ_f, (mw, mh), interpolation=cv2.INTER_LINEAR)
                sel_m = np.clip(sel_m - occ_f, 0.0, 1.0)
                exc_m = np.clip(np.maximum(exc_m, m2d * occ_f), 0.0, 1.0)

            sel_m = np.clip(sel_m, 0.0, 1.0)
            if sel_arr is not None:
                sel_arr[t] = sel_m
            if exc_arr is not None:
                exc_arr[t] = exc_m
            if seam_arr is not None:
                seam_arr[t] = seam_m

            # Debug visualization ONLY when Slot 3 is wired downstream
            if dbg_arr is not None:
                if frame_rgb_u8 is not None:
                    dbg = frame_rgb_u8.astype(np.float32) / 255.0
                else:
                    dbg = np.full((mh, mw, 3), (18 / 255.0, 24 / 255.0, 27 / 255.0), dtype=np.float32)

                dbg = dbg * (1.0 - (sel_m * 0.45)[:, :, None]) + teal[None, None, :] * (sel_m * 0.45)[:, :, None]
                dbg = dbg * (1.0 - (exc_m * 0.36)[:, :, None]) + amber[None, None, :] * (exc_m * 0.36)[:, :, None]
                dbg = dbg * (1.0 - (seam_m * 0.70)[:, :, None]) + magenta[None, None, :] * (seam_m * 0.70)[:, :, None]
                dbg_u8 = np.clip(dbg * 255.0, 0, 255).astype(np.uint8)

                line_t = max(2, int(round(min(mw, mh) / 380.0)))
                jm = smooth_maps[t]
                for a, b in LIMB_SEQ:
                    if a in jm and b in jm:
                        p1 = (int(round(jm[a][0])), int(round(jm[a][1])))
                        p2 = (int(round(jm[b][0])), int(round(jm[b][1])))
                        cv2.line(dbg_u8, p1, p2, (200, 225, 232), max(1, line_t - 1), cv2.LINE_AA)
                for zn, zspec in zones.items():
                    if not zspec.get("pts"):
                        continue
                    px, py = zspec["pts"][0]
                    col = (94, 234, 212) if zn in inc_set else (251, 146, 60)
                    cv2.circle(dbg_u8, (int(round(px)), int(round(py))), line_t + 2, col, -1, cv2.LINE_AA)
                dbg_arr[t] = dbg_u8.astype(np.float32) / 255.0

        stub_m = torch.zeros((1, 1, 1), dtype=torch.float32)
        stub_i = torch.zeros((1, 1, 1, 3), dtype=torch.float32)
        return (
            torch.from_numpy(sel_arr) if sel_arr is not None else stub_m,
            torch.from_numpy(exc_arr) if exc_arr is not None else stub_m,
            torch.from_numpy(seam_arr) if seam_arr is not None else stub_m,
            torch.from_numpy(dbg_arr) if dbg_arr is not None else stub_i,
        )


# ---------------------------------------------------------------------------
# Node 6: PoseToSectionalPoints (Tier 3 — Auto Best-Frame SeC-4B Point Seeder)
# ---------------------------------------------------------------------------

class PoseToSectionalPoints:
    CATEGORY = "Pose Track & Scale"
    DESCRIPTION = (
        "Automatically picks the sharpest, least-occluded frame in a clip "
        "(best_frame_idx) and generates SeCVideoSegmentation-ready JSON "
        "positive_points, negative_points, and KJNodes bbox straight from "
        "DWPreprocessor / PoseTrackAssignIDs skeletons — zero manual clicking. "
        "Click body parts on the AusBoss body-map SVG to mark Positive (+) "
        "target zones vs. Negative (-) holdout zones. In auto_best_uncrossed "
        "mode, scores every frame by joint confidence, maximum separation "
        "between positive and negative limbs (uncrossed arms), and minimum "
        "keypoint motion velocity (lowest motion blur), then enforces "
        "min_clearance_px so conflicting points never overlap. Wire directly "
        "into SeCVideoSegmentation (set tracking_direction = bidirectional "
        "whenever best_frame_idx > 0)."
    )
    SEARCH_ALIASES = [
        "pose to points",
        "auto points",
        "sec points",
        "sectional points",
        "positive negative points",
        "auto seed sec",
        "points generator",
    ]

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "selection_mode": (
                    ["track_id", "auto_mask"],
                    {
                        "default": "track_id",
                        "tooltip": (
                            "How the target person is selected in multi-person "
                            "shots. track_id uses person_indices from "
                            "PoseTrackAssignIDs; auto_mask matches target_mask."
                        ),
                    },
                ),
                "person_indices": (
                    "STRING",
                    {
                        "default": "0",
                        "tooltip": "Target Track ID (e.g. '0' or '1') when selection_mode is track_id.",
                    },
                ),
                "positive_zones": (
                    "STRING",
                    {
                        "default": "chest,abs,l_upper_arm,r_upper_arm",
                        "tooltip": (
                            "Body zones where GREEN positive (+) points are placed "
                            "for SeC-4B / SAM 3.1 to track (click zones teal on the "
                            "body-map SVG)."
                        ),
                    },
                ),
                "negative_zones": (
                    "STRING",
                    {
                        "default": "head,l_forearm,r_forearm,l_hand,r_hand,l_thigh,r_thigh",
                        "tooltip": (
                            "Body zones where RED negative (-) holdout points are "
                            "placed to actively repel SeC-4B from head, forearms, "
                            "hands, or lower garments (click zones red on the SVG)."
                        ),
                    },
                ),
                "frame_select_mode": (
                    ["auto_best_uncrossed", "manual_frame"],
                    {
                        "default": "auto_best_uncrossed",
                        "tooltip": (
                            "auto_best_uncrossed: scans every frame and picks the "
                            "one with highest joint confidence, widest separation "
                            "between (+) and (-) zones (uncrossed limbs), and lowest "
                            "motion blur. manual_frame: uses manual_frame_idx."
                        ),
                    },
                ),
                "manual_frame_idx": (
                    "INT",
                    {
                        "default": 0,
                        "min": 0,
                        "max": 99999,
                        "step": 1,
                        "tooltip": "Zero-based frame index used when frame_select_mode is manual_frame.",
                    },
                ),
                "points_per_zone": (
                    "INT",
                    {
                        "default": 2,
                        "min": 1,
                        "max": 4,
                        "step": 1,
                        "tooltip": (
                            "How many sample points to emit per active zone (1 = "
                            "center only; 2 = 2 balanced anchor points along each "
                            "limb/torso zone; 3-4 = denser coverage)."
                        ),
                    },
                ),
                "min_clearance_px": (
                    "INT",
                    {
                        "default": 24,
                        "min": 0,
                        "max": 200,
                        "step": 2,
                        "tooltip": (
                            "Minimum pixel distance required between any negative "
                            "point and any positive point (drops close conflicts so "
                            "SeC-4B never gets contradictory prompts on one limb)."
                        ),
                    },
                ),
                "bbox_pad_px": (
                    "INT",
                    {
                        "default": 28,
                        "min": 0,
                        "max": 256,
                        "step": 4,
                        "tooltip": "Pixel padding added around the positive zones to form the optional SeC-4B bbox.",
                    },
                ),
                "auto_negative_mode": (
                    ["adjacent_zones", "all_unselected", "manual_only"],
                    {
                        "default": "adjacent_zones",
                        "tooltip": (
                            "Automatically places red (-) negative holdout points on nearby "
                            "unselected body parts (and nearby other people) so SeC-4B does "
                            "not bleed into chest, torso, neck, or hands when isolating a limb. "
                            "adjacent_zones (default): auto-repels immediate neighboring zones "
                            "+ joint boundary creases. all_unselected: repels every unselected "
                            "body zone. manual_only: uses only manually clicked red (-) zones."
                        ),
                    },
                ),
            },
            "optional": {
                "pose_track_data": (
                    "POSE_TRACK_DATA",
                    {"tooltip": "Preferred: cached persistent tracks from Pose Track Assign IDs."},
                ),
                "pose_keypoint": (
                    "POSE_KEYPOINT",
                    {"tooltip": "Fallback: raw POSE_KEYPOINT from DWPreprocessor."},
                ),
                "images": (
                    "IMAGE",
                    {
                        "tooltip": (
                            "Recommended: source video batch fed to SeCVideoSegmentation. "
                            "Ensures point coordinates match exact video (W, H) and "
                            "draws the visual preview_frame."
                        )
                    },
                ),
                "target_mask": (
                    "MASK",
                    {"tooltip": "Optional mask for auto_mask person voting."},
                ),
            },
        }

    RETURN_TYPES = ("STRING", "STRING", "BBOX", "INT", "IMAGE")
    RETURN_NAMES = ("positive_points", "negative_points", "bbox", "best_frame_idx", "preview_frame")
    OUTPUT_TOOLTIPS = (
        "JSON array of positive point dicts [{\"x\": ..., \"y\": ...}] — wire directly into SeCVideoSegmentation.positive_points.",
        "JSON array of negative holdout point dicts [{\"x\": ..., \"y\": ...}] — wire directly into SeCVideoSegmentation.negative_points.",
        "KJNodes-format bounding box [{\"startX\", \"startY\", \"endX\", \"endY\"}] around positive zones — wire into SeCVideoSegmentation.bbox (optional).",
        "Auto-selected cleanest uncrossed frame index (or clamped manual_frame_idx) — wire directly into SeCVideoSegmentation.annotation_frame_idx.",
        "Annotated preview of the selected seed frame showing green (+) points, red (-) points, cyan bbox, and frame score HUD.",
    )
    FUNCTION = "generate_points"

    def _sample_zone_points(self, zspec, count):
        pts = list(zspec.get("pts") or [])
        if zspec["kind"] == "seg" and count > len(pts):
            ax, ay = zspec["a"]
            bx, by = zspec["b"]
            pts = [
                (ax + ((i + 1.0) / (count + 1.0)) * (bx - ax), ay + ((i + 1.0) / (count + 1.0)) * (by - ay))
                for i in range(count)
            ]
        return pts[:max(1, count)]

    def generate_points(
        self,
        selection_mode="track_id",
        person_indices="0",
        positive_zones="chest,abs,l_upper_arm,r_upper_arm",
        negative_zones="head,l_forearm,r_forearm,l_hand,r_hand,l_thigh,r_thigh",
        frame_select_mode="auto_best_uncrossed",
        manual_frame_idx=0,
        points_per_zone=2,
        min_clearance_px=24,
        bbox_pad_px=28,
        auto_negative_mode="adjacent_zones",
        pose_track_data=None,
        pose_keypoint=None,
        images=None,
        target_mask=None,
    ):
        if pose_track_data is None and pose_keypoint is None:
            raise ValueError("Connect either 'pose_track_data' (from PoseTrackAssignIDs) or 'pose_keypoint' (from DWPreprocessor).")

        has_track_data = pose_track_data is not None
        if has_track_data:
            kps_list = copy.deepcopy(pose_track_data.get("frames") or [])
            avail_ids = list((pose_track_data.get("tracks") or {}).keys())
        else:
            kps_list = copy.deepcopy(pose_keypoint) if isinstance(pose_keypoint, list) else [copy.deepcopy(pose_keypoint)]
            avail_ids = []

        mask_np = None
        if target_mask is not None:
            if target_mask.ndim == 2:
                target_mask = target_mask.unsqueeze(0)
            mask_np = target_mask.detach().cpu().numpy().astype(np.float32, copy=False)

        first_f = kps_list[0] if kps_list else {}
        if images is not None:
            n_img = int(images.shape[0]) if images.ndim == 4 else 1
            out_h = int(images.shape[1]) if images.ndim == 4 else int(images.shape[0])
            out_w = int(images.shape[2]) if images.ndim == 4 else int(images.shape[1])
        else:
            n_img = 0
            out_w = int(first_f.get("canvas_width") or 512)
            out_h = int(first_f.get("canvas_height") or 512)
        num_frames = max(len(kps_list), n_img, 1)

        pos_set = _parse_zone_set(positive_zones)
        manual_neg_set = _parse_zone_set(negative_zones) - pos_set  # positive wins on accidental duplicate
        auto_mode = str(auto_negative_mode or "adjacent_zones")
        auto_neg_set = set()
        if pos_set:
            if auto_mode == "adjacent_zones":
                for zn in pos_set:
                    for nb in ZONE_ADJACENCY.get(zn, ()):
                        if nb not in pos_set:
                            auto_neg_set.add(nb)
            elif auto_mode == "all_unselected":
                for zn in ALL_BODY_ZONES:
                    if zn not in pos_set:
                        auto_neg_set.add(zn)
        neg_set = manual_neg_set | auto_neg_set

        per_frame_person = _resolve_target_person_per_frame(
            num_frames, kps_list, has_track_data, avail_ids, selection_mode, person_indices, mask_np, out_w, out_h
        )
        # Light smoothing (radius=1) purely for velocity/stability estimation; points use exact raw/lightly-smoothed coords
        smooth_maps, raw_maps = _smooth_full_body_tracks(num_frames, per_frame_person, kps_list, out_w, out_h, 1)

        def _extra_boundary_negs(jm):
            """Emit surgical negative repeller points right across active joint creases
            (e.g. chest-side of shoulder when arm is positive and chest is negative) so
            SeC-4B stops cleanly at the crease instead of bleeding onto torso/arms."""
            if auto_mode == "manual_only" or not pos_set:
                return []
            extras = []
            neck = jm.get(1)
            rsh, rel, rwr = jm.get(2), jm.get(3), jm.get(4)
            lsh, lel, lwr = jm.get(5), jm.get(6), jm.get(7)
            rhip, lhip = jm.get(8), jm.get(11)

            for pref, sh, el, wr, hip in (
                ("r", rsh, rel, rwr, rhip),
                ("l", lsh, lel, lwr, lhip),
            ):
                ua = f"{pref}_upper_arm"
                fa = f"{pref}_forearm"
                # Arm selected, chest NOT selected -> place 2 crease repellers on torso side of shoulder & underarm
                if (ua in pos_set or fa in pos_set) and ("chest" not in pos_set) and sh and neck:
                    extras.append((sh[0] + 0.42 * (neck[0] - sh[0]), sh[1] + 0.42 * (neck[1] - sh[1])))
                    if hip:
                        extras.append((
                            sh[0] + 0.35 * (neck[0] - sh[0]) + 0.25 * (hip[0] - sh[0]),
                            sh[1] + 0.35 * (neck[1] - sh[1]) + 0.25 * (hip[1] - sh[1]),
                        ))
                # Chest selected, upper arm NOT selected -> place repeller just outside shoulder on bicep
                if ("chest" in pos_set) and (ua not in pos_set) and sh and el:
                    extras.append((sh[0] + 0.28 * (el[0] - sh[0]), sh[1] + 0.28 * (el[1] - sh[1])))
                # Forearm selected, upper arm NOT selected -> place repeller just above elbow on bicep
                if (fa in pos_set) and (ua not in pos_set) and sh and el:
                    extras.append((el[0] + 0.30 * (sh[0] - el[0]), el[1] + 0.30 * (sh[1] - el[1])))
                # Upper arm selected, forearm NOT selected -> place repeller just below elbow on forearm
                if (ua in pos_set) and (fa not in pos_set) and el and wr:
                    extras.append((el[0] + 0.30 * (wr[0] - el[0]), el[1] + 0.30 * (wr[1] - el[1])))
            return extras

        # Score every frame when auto_best_uncrossed is active
        def eval_frame(t):
            jm = raw_maps[t] if raw_maps[t] else smooth_maps[t]
            zones = _build_zone_primitives(jm)
            p_pts, n_pts = [], []
            for zn in pos_set:
                if zn in zones:
                    p_pts.extend(self._sample_zone_points(zones[zn], int(points_per_zone)))
            for zn in neg_set:
                if zn in zones:
                    n_pts.extend(self._sample_zone_points(zones[zn], int(points_per_zone)))
            n_pts.extend(_extra_boundary_negs(jm))

            if not p_pts:
                return -1e6, p_pts, n_pts, zones

            # 1. Coverage & joint confidence
            pos_cov = sum(1 for zn in pos_set if zn in zones) / max(1.0, float(len(pos_set)))
            neg_cov = sum(1 for zn in neg_set if zn in zones) / max(1.0, float(len(neg_set))) if neg_set else 1.0
            confs = [jm[k][2] for k in range(18) if k in jm]
            mean_conf = float(np.mean(confs)) if confs else 0.0

            # 2. Anti-occlusion separation margin between positive and negative points
            if n_pts:
                min_sep = min(math.hypot(px - nx, py - ny) for (px, py) in p_pts for (nx, ny) in n_pts)
            else:
                min_sep = float(min(out_w, out_h)) * 0.25
            sep_norm = min(1.0, min_sep / max(24.0, float(min(out_w, out_h)) * 0.14))

            # 3. Low motion-blur bonus (central keypoint velocity)
            t_prev = max(0, t - 1)
            t_next = min(num_frames - 1, t + 1)
            vels = []
            for jid in range(18):
                if jid in smooth_maps[t_prev] and jid in smooth_maps[t_next]:
                    p0, p1 = smooth_maps[t_prev][jid], smooth_maps[t_next][jid]
                    vels.append(math.hypot(p1[0] - p0[0], p1[1] - p0[1]) * 0.5)
            mean_vel = float(np.mean(vels)) if vels else 0.0
            still_score = max(0.0, 1.0 - mean_vel / max(8.0, float(min(out_w, out_h)) * 0.025))

            total_score = 0.35 * pos_cov + 0.15 * neg_cov + 0.15 * mean_conf + 0.25 * sep_norm + 0.10 * still_score
            return float(total_score), p_pts, n_pts, zones

        if frame_select_mode == "manual_frame":
            best_t = max(0, min(int(manual_frame_idx), num_frames - 1))
            best_score, pos_raw, neg_raw, best_zones = eval_frame(best_t)
        else:
            best_t, best_score = 0, -1e9
            pos_raw, neg_raw, best_zones = [], [], {}
            for t in range(num_frames):
                sc, pp, np_, zz = eval_frame(t)
                if sc > best_score:
                    best_score, best_t, pos_raw, neg_raw, best_zones = sc, t, pp, np_, zz

        # Multi-person safety: add negative repeller points on nearby other people in frame best_t
        if auto_mode != "manual_only" and pos_raw and kps_list:
            fdict_best = kps_list[min(best_t, len(kps_list) - 1)] or {}
            fw_b = int(fdict_best.get("canvas_width") or out_w)
            fh_b = int(fdict_best.get("canvas_height") or out_h)
            target_p = per_frame_person[best_t]
            target_tid = int(target_p.get("track_id", -999)) if (target_p and "track_id" in target_p) else None
            pxs = [p[0] for p in pos_raw]
            pys = [p[1] for p in pos_raw]
            pcx, pcy = 0.5 * (min(pxs) + max(pxs)), 0.5 * (min(pys) + max(pys))
            near_rad = max(120.0, 0.45 * float(min(out_w, out_h)))
            for op in (fdict_best.get("people") or []):
                if target_p is not None:
                    if op is target_p:
                        continue
                    if target_tid is not None and int(op.get("track_id", -998)) == target_tid:
                        continue
                ojm = _extract_18_and_extremities(op, fw_b, fh_b, out_w, out_h)
                ozones = _build_zone_primitives(ojm)
                for ozn in ("chest", "head", "abs"):
                    if ozn in ozones and ozones[ozn].get("pts"):
                        ox, oy = ozones[ozn]["pts"][0]
                        if math.hypot(ox - pcx, oy - pcy) <= near_rad:
                            neg_raw.append((ox, oy))

        # Clamp strictly inside [1, out_w - 2] x [1, out_h - 2] for SeCVideoSegmentation.parse_points()
        def clamp_pt(p):
            return (
                round(float(np.clip(p[0], 1.0, max(1.0, out_w - 2.0))), 1),
                round(float(np.clip(p[1], 1.0, max(1.0, out_h - 2.0))), 1),
            )

        pos_clean = [clamp_pt(p) for p in pos_raw]
        clr = float(max(0, int(min_clearance_px)))
        neg_clean = []
        for np_pt in [clamp_pt(p) for p in neg_raw]:
            if pos_clean and clr > 0.0:
                if min(math.hypot(np_pt[0] - pp[0], np_pt[1] - pp[1]) for pp in pos_clean) < clr:
                    continue
            neg_clean.append(np_pt)

        pos_json = json.dumps([{"x": x, "y": y} for (x, y) in pos_clean]) if pos_clean else ""
        neg_json = json.dumps([{"x": x, "y": y} for (x, y) in neg_clean]) if neg_clean else ""

        # Compute KJNodes-compatible BBOX around positive zones (with anatomical radius + padding)
        pad = float(max(0, int(bbox_pad_px)))
        bx_pts = []
        for zn in pos_set:
            z = best_zones.get(zn)
            if not z:
                continue
            r = float(z.get("r", 20.0))
            if z["kind"] == "poly":
                for vx, vy in z["poly"]:
                    bx_pts.extend([(vx - r, vy - r), (vx + r, vy + r)])
            elif z["kind"] == "circle":
                cx, cy = z["c"]
                bx_pts.extend([(cx - r, cy - r), (cx + r, cy + r)])
            else:
                for vx, vy in (z["a"], z["b"]):
                    bx_pts.extend([(vx - r, vy - r), (vx + r, vy + r)])
        if not bx_pts and pos_clean:
            bx_pts = pos_clean
        if bx_pts:
            x1 = int(max(0, math.floor(min(p[0] for p in bx_pts) - pad)))
            y1 = int(max(0, math.floor(min(p[1] for p in bx_pts) - pad)))
            x2 = int(min(out_w - 1, math.ceil(max(p[0] for p in bx_pts) + pad)))
            y2 = int(min(out_h - 1, math.ceil(max(p[1] for p in bx_pts) + pad)))
            bbox_out = [{"startX": x1, "startY": y1, "endX": x2, "endY": y2}]
        else:
            bbox_out = [{"startX": 0, "startY": 0, "endX": out_w - 1, "endY": out_h - 1}]

        # Render annotated preview_frame (extracts strictly the single best_t frame — zero full-clip RAM spike!)
        if images is not None:
            prev = _img_frame_u8(images, best_t, out_w, out_h).copy()
        else:
            prev = np.full((out_h, out_w, 3), (18, 24, 27), dtype=np.uint8)

        b0 = bbox_out[0]
        cv2.rectangle(prev, (b0["startX"], b0["startY"]), (b0["endX"], b0["endY"]), (45, 212, 191), 2, cv2.LINE_AA)
        dot_r = max(5, int(round(min(out_w, out_h) / 140.0)))
        for idx, (x, y) in enumerate(pos_clean):
            pt_i = (int(round(x)), int(round(y)))
            cv2.circle(prev, pt_i, dot_r + 2, (255, 255, 255), -1, cv2.LINE_AA)
            cv2.circle(prev, pt_i, dot_r, (34, 197, 94), -1, cv2.LINE_AA)
            cv2.putText(prev, "+", (pt_i[0] - 4, pt_i[1] + 4), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (10, 20, 14), 1, cv2.LINE_AA)
        for idx, (x, y) in enumerate(neg_clean):
            pt_i = (int(round(x)), int(round(y)))
            cv2.circle(prev, pt_i, dot_r + 2, (255, 255, 255), -1, cv2.LINE_AA)
            cv2.circle(prev, pt_i, dot_r, (239, 68, 68), -1, cv2.LINE_AA)
            cv2.putText(prev, "-", (pt_i[0] - 4, pt_i[1] + 4), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (255, 255, 255), 1, cv2.LINE_AA)

        neg_tag = "auto" if (auto_mode != "manual_only" and auto_neg_set) else "manual"
        hud = f"Seed Frame {best_t}/{num_frames - 1}  |  +{len(pos_clean)} pos / -{len(neg_clean)} neg ({neg_tag})  |  Score {max(0.0, best_score):.2f}"
        cv2.rectangle(prev, (8, 8), (min(out_w - 8, 8 + len(hud) * 10 + 18), 38), (12, 22, 26), -1)
        cv2.putText(prev, hud, (16, 28), cv2.FONT_HERSHEY_SIMPLEX, 0.56, (94, 234, 212), 1, cv2.LINE_AA)

        prev_t = torch.from_numpy((prev.astype(np.float32) / 255.0)[None, ...])
        return (pos_json, neg_json, bbox_out, int(best_t), prev_t)


NODE_CLASS_MAPPINGS = {
    "PoseTrackAssignIDs": PoseTrackAssignIDs,
    "PoseTrackPreview": PoseTrackPreview,
    "FootAnchoredPoseAndMaskScale": FootAnchoredPoseAndMaskScale,
    "AnatomicalLimbSplitMask": AnatomicalLimbSplitMask,
    "AnatomicalBodyZoneMask": AnatomicalBodyZoneMask,
    "PoseToSectionalPoints": PoseToSectionalPoints,
}

NODE_DISPLAY_NAME_MAPPINGS = {
    "PoseTrackAssignIDs": "Pose Track Assign IDs",
    "PoseTrackPreview": "Pose Track Preview",
    "FootAnchoredPoseAndMaskScale": "Foot-Anchored Pose & Mask Scale",
    "AnatomicalLimbSplitMask": "Anatomical Limb Split Mask (Elbow)",
    "AnatomicalBodyZoneMask": "Anatomical Body Zone Mask (14-Zone)",
    "PoseToSectionalPoints": "Pose to Sectional Points (SeC-4B Auto-Seed)",
}
