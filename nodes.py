import copy
import math
import cv2
import numpy as np
import torch

try:
    from scipy.optimize import linear_sum_assignment as _scipy_lsa
except Exception:
    _scipy_lsa = None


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
    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "pose_keypoint": ("POSE_KEYPOINT",),
                "max_lost_frames": ("INT", {"default": 15, "min": 0, "max": 90, "step": 1}),
                "min_track_frames": ("INT", {"default": 3, "min": 1, "max": 60, "step": 1}),
                "match_threshold": ("FLOAT", {"default": 0.65, "min": 0.20, "max": 0.95, "step": 0.05}),
                "sort_ids_by": (["largest_first", "left_to_right", "longest_first"], {"default": "largest_first"}),
                "use_color_reid": ("BOOLEAN", {"default": True}),
            },
            "optional": {
                "images": ("IMAGE",),
            },
        }

    RETURN_TYPES = ("POSE_TRACK_DATA", "STRING")
    RETURN_NAMES = ("pose_track_data", "track_summary")
    FUNCTION = "track_poses"
    CATEGORY = "Pose Track & Scale"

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
        img_np = None
        if images is not None and use_color_reid:
            arr = images.detach().cpu().numpy()
            if arr.ndim == 3:
                arr = arr[None, ...]
            img_np = np.clip(arr * 255.0, 0, 255).astype(np.uint8)

        first_dict = kps_list[0] if kps_list else {}
        canvas_w = int(first_dict.get("canvas_width") or (img_np.shape[2] if img_np is not None else 512))
        canvas_h = int(first_dict.get("canvas_height") or (img_np.shape[1] if img_np is not None else 512))

        active_tracks = {}  # raw_id -> state dict
        all_tracks = {}     # raw_id -> metadata accumulators
        raw_frame_assign = [[] for _ in range(num_frames)]
        next_raw_id = 0

        for t in range(num_frames):
            fdict = kps_list[t] or {}
            w = int(fdict.get("canvas_width") or canvas_w)
            h = int(fdict.get("canvas_height") or canvas_h)
            people = fdict.get("people") or []
            frame_rgb = img_np[min(t, img_np.shape[0] - 1)] if img_np is not None else None
            if frame_rgb is not None and (frame_rgb.shape[1] != w or frame_rgb.shape[0] != h):
                frame_rgb = cv2.resize(frame_rgb, (w, h), interpolation=cv2.INTER_AREA)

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
    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "pose_track_data": ("POSE_TRACK_DATA",),
                "opacity": ("FLOAT", {"default": 0.75, "min": 0.10, "max": 1.00, "step": 0.05}),
                "show_skeleton": ("BOOLEAN", {"default": True}),
                "show_bbox": ("BOOLEAN", {"default": True}),
                "show_id_label": ("BOOLEAN", {"default": True}),
                "highlight_indices": ("STRING", {"default": ""}),
            },
            "optional": {
                "images": ("IMAGE",),
            },
        }

    RETURN_TYPES = ("IMAGE", "STRING")
    RETURN_NAMES = ("preview_images", "track_summary")
    FUNCTION = "render_preview"
    CATEGORY = "Pose Track & Scale"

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

        img_np = None
        if images is not None:
            arr = images.detach().cpu().numpy()
            if arr.ndim == 3:
                arr = arr[None, ...]
            img_np = np.clip(arr * 255.0, 0, 255).astype(np.uint8)

        out_frames = []
        for t, fdict in enumerate(frames):
            w = int(fdict.get("canvas_width") or pose_track_data.get("canvas_width", 512))
            h = int(fdict.get("canvas_height") or pose_track_data.get("canvas_height", 512))
            if img_np is not None:
                base = img_np[min(t, img_np.shape[0] - 1)].copy()
                if base.shape[1] != w or base.shape[0] != h:
                    base = cv2.resize(base, (w, h), interpolation=cv2.INTER_AREA)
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
            out_frames.append(blended.astype(np.float32) / 255.0)

        if not out_frames:
            out_frames.append(np.zeros((512, 512, 3), dtype=np.float32))
        return (torch.from_numpy(np.stack(out_frames, axis=0)), _format_track_summary(pose_track_data))


# ---------------------------------------------------------------------------
# Node 3: FootAnchoredPoseAndMaskScale (Select ID + 1.15x Planted-Foot Scale)
# ---------------------------------------------------------------------------

class FootAnchoredPoseAndMaskScale:
    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "selection_mode": (["track_id", "auto_mask"], {"default": "track_id"}),
                "person_indices": ("STRING", {"default": "0"}),
                "other_people": (["only_target", "keep_unscaled"], {"default": "only_target"}),
                "scale_factor": ("FLOAT", {"default": 1.15, "min": 0.70, "max": 1.60, "step": 0.01}),
                "anchor_mode": (["planted_ankle", "mask_bottom", "virtual_torso_waist_up"], {"default": "planted_ankle"}),
                "temporal_smooth_radius": ("INT", {"default": 2, "min": 0, "max": 12, "step": 1}),
                "mask_dilate_px": ("INT", {"default": 8, "min": 0, "max": 128, "step": 1}),
                "draw_body": ("BOOLEAN", {"default": True}),
                "draw_hand": ("BOOLEAN", {"default": True}),
                "draw_face": ("BOOLEAN", {"default": True}),
            },
            "optional": {
                "pose_track_data": ("POSE_TRACK_DATA",),
                "pose_keypoint": ("POSE_KEYPOINT",),
                "target_mask": ("MASK",),
                "occluder_mask": ("MASK",),
            },
        }

    RETURN_TYPES = ("IMAGE", "POSE_KEYPOINT", "MASK")
    RETURN_NAMES = ("scaled_pose_image", "scaled_pose_keypoint", "scaled_regen_mask")
    FUNCTION = "scale_pose_and_mask"
    CATEGORY = "Pose Track & Scale"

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
        pose_track_data=None,
        pose_keypoint=None,
        target_mask=None,
        occluder_mask=None,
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
            mask_np = target_mask.detach().cpu().numpy().astype(np.float32)

        occ_np = None
        if occluder_mask is not None:
            if occluder_mask.ndim == 2:
                occluder_mask = occluder_mask.unsqueeze(0)
            occ_np = occluder_mask.detach().cpu().numpy().astype(np.float32)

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

        # Pass 2: Scale target person(s), render OpenPose RGB, and warp synced mask
        out_pose_frames = []
        out_kps = []
        out_masks = []
        kernel = (
            cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * mask_dilate_px + 1, 2 * mask_dilate_px + 1))
            if mask_dilate_px > 0
            else None
        )

        for t in range(num_frames):
            fdict = copy.deepcopy(kps_list[min(t, len(kps_list) - 1)] or {"canvas_width": mw, "canvas_height": mh, "people": []})
            w, h = dims[t]
            people = fdict.get("people") or []
            target_slots = set(per_frame_target_slots[t])
            xf_p, yf_p = smooth_primary[t]
            m2d = mask_np[min(t, mask_np.shape[0] - 1)] if mask_np is not None else None

            kept_people = []
            for idx, person in enumerate(people):
                if idx in target_slots:
                    xf, yf = (xf_p, yf_p) if idx == per_frame_target_slots[t][0] else _compute_anchor(person, m2d, w, h, anchor_mode)
                    for key in ("pose_keypoints_2d", "face_keypoints_2d", "hand_left_keypoints_2d", "hand_right_keypoints_2d"):
                        if key in person and person[key]:
                            person[key] = _scale_keypoint_list(person[key], xf, yf, scale_factor, w, h)
                    kept_people.append(person)
                elif other_people == "keep_unscaled":
                    kept_people.append(person)

            # Vector-remap to target_mask dimensions (mw, mh) when a mask is connected
            # so scaled_pose_image matches MVEx_SubjectCrop's exact (H, W) with crisp lines
            out_w, out_h = (mw, mh) if mask_np is not None else (w, h)
            render_people = [_remap_person_canvas(p, w, h, out_w, out_h) for p in kept_people]

            # Strip helper keys on POSE_KEYPOINT output for strict downstream compatibility
            clean_people = []
            for p in render_people:
                clean_p = {k: v for k, v in p.items() if k not in ("track_id", "bbox")}
                clean_people.append(clean_p)
            out_kps.append({"canvas_width": out_w, "canvas_height": out_h, "people": clean_people})

            rgb = _render_openpose_frame(render_people, out_w, out_h, draw_body=draw_body, draw_hand=draw_hand, draw_face=draw_face)
            out_pose_frames.append(rgb.astype(np.float32) / 255.0)

            # Synced foot-anchored affine mask warp
            if m2d is not None:
                xf_m = xf_p * (mw / max(1.0, float(w)))
                yf_m = yf_p * (mh / max(1.0, float(h)))
                mat = np.array(
                    [
                        [scale_factor, 0.0, (1.0 - scale_factor) * xf_m],
                        [0.0, scale_factor, (1.0 - scale_factor) * yf_m],
                    ],
                    dtype=np.float32,
                )
                m_scaled = cv2.warpAffine(m2d, mat, (mw, mh), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=0.0)
                m_union = np.maximum(m2d, m_scaled)
                if kernel is not None:
                    m_union = cv2.dilate(m_union, kernel, iterations=1)
                if occ_np is not None:
                    occ = occ_np[min(t, occ_np.shape[0] - 1)]
                    if occ.shape != (mh, mw):
                        occ = cv2.resize(occ, (mw, mh), interpolation=cv2.INTER_LINEAR)
                    m_union = np.clip(m_union - occ, 0.0, 1.0)
                out_masks.append(m_union)
            else:
                out_masks.append(np.zeros((mh, mw), dtype=np.float32))

        pose_tensor = torch.from_numpy(np.stack(out_pose_frames, axis=0))
        mask_tensor = torch.from_numpy(np.stack(out_masks, axis=0))
        return (pose_tensor, out_kps, mask_tensor)


NODE_CLASS_MAPPINGS = {
    "PoseTrackAssignIDs": PoseTrackAssignIDs,
    "PoseTrackPreview": PoseTrackPreview,
    "FootAnchoredPoseAndMaskScale": FootAnchoredPoseAndMaskScale,
}

NODE_DISPLAY_NAME_MAPPINGS = {
    "PoseTrackAssignIDs": "Pose Track Assign IDs",
    "PoseTrackPreview": "Pose Track Preview",
    "FootAnchoredPoseAndMaskScale": "Foot-Anchored Pose & Mask Scale",
}
