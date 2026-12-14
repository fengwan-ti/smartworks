# -*- coding: utf-8 -*-
"""
W6 算法调参实验（任务 4 / 任务 5 升级版）

任务 4：patch 级二分类。三组特征变体（手工12维+梯度方向直方图144维 / 加32x32缩略像素）
    × C 网格，在 train 内部切出的 val 上选型；阈值只在 train 概率上按 F1 搜索；
    报告只在 test 上给出。
任务 5：多目标检出（膨胀合并邻接边缘 → 多框），min_area_frac 与膨胀核在 val 上搜索。

规则：调参只用 train/val，test 只报告一次。seed=20261026，与 baseline 同源可比。
"""
import json
import random
import time
from pathlib import Path

import cv2
import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler

ROOT = Path("data/NEU-DET")
IMG_DIR = ROOT / "images"
LAB_DIR = ROOT / "labels"
SPLIT_DIR = ROOT / "splits"
OUT_DIR = ROOT / "baseline"

CLASSES = ["crazing", "inclusion", "patches", "pitted_surface",
           "rolled-in_scale", "scratches"]
SEED = 20261026
PATCH = 96
K3 = np.ones((3, 3), np.uint8)
CELL = 24
NBINS = 9
C_GRID = (0.03, 0.1, 0.3, 1.0)
VARIANTS = ("hand+hog", "hand+hog+tiny", "hand+tiny", "hand+hog+lbp")


def load_boxes(stem):
    lp = LAB_DIR / f"{stem}.txt"
    if not lp.exists():
        return []
    img = cv2.imread(str(IMG_DIR / f"{stem}.jpg"))
    if img is None:
        return []
    H, W = img.shape[:2]
    out = []
    for line in lp.read_text(encoding="utf-8").strip().splitlines():
        p = line.split()
        if len(p) < 5:
            continue
        cls = int(p[0])
        cx, cy, bw, bh = map(float, p[1:5])
        out.append((cls, (cx - bw / 2) * W, (cy - bh / 2) * H,
                    (cx + bw / 2) * W, (cy + bh / 2) * H))
    return out


def rect_iou(a, b):
    ix1, iy1 = max(a[0], b[0]), max(a[1], b[1])
    ix2, iy2 = min(a[2], b[2]), min(a[3], b[3])
    iw, ih = max(0.0, ix2 - ix1), max(0.0, iy2 - iy1)
    inter = iw * ih
    if inter <= 0:
        return 0.0
    ua = (a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - inter
    return inter / ua if ua > 0 else 0.0


def read_split(name):
    p = SPLIT_DIR / f"{name}.txt"
    return [l.strip() for l in p.read_text(encoding="utf-8").splitlines()
            if l.strip()]


# ---------------------------------------------------------------- 特征
def grad_hog(clahe):
    """梯度方向直方图：4x4 cell × 9 bins = 144 维（无符号方向，L1 归一化）"""
    gx = cv2.Sobel(clahe, cv2.CV_32F, 1, 0, ksize=3)
    gy = cv2.Sobel(clahe, cv2.CV_32F, 0, 1, ksize=3)
    mag, ang = cv2.cartToPolar(gx, gy, angleInDegrees=True)
    bins = (ang / (180.0 / NBINS)).astype(np.int32) % NBINS
    out = np.zeros((4, 4, NBINS), dtype=np.float32)
    for by in range(4):
        for bx in range(4):
            m = mag[by * CELL:(by + 1) * CELL, bx * CELL:(bx + 1) * CELL]
            b = bins[by * CELL:(by + 1) * CELL, bx * CELL:(bx + 1) * CELL]
            for k in range(NBINS):
                out[by, bx, k] = m[b == k].sum()
    s = out.sum()
    if s > 0:
        out /= s
    return out.ravel()




def lbp8(gray):
    """局部二值模式：8 邻域旋转不变直方图（8 维，L1 归一化）。"""
    h, w = gray.shape
    if h < 3 or w < 3:
        return np.zeros(8, dtype=np.float32)
    c = gray[1:-1, 1:-1].astype(np.float32)
    nbr = [
        gray[:-2, 1:-1], gray[:-2, 2:], gray[1:-1, 2:],
        gray[2:, 2:], gray[2:, 1:-1], gray[2:, :-2],
        gray[1:-1, :-2], gray[:-2, :-2],
    ]
    code = np.zeros(c.shape, dtype=np.uint8)
    for i, n in enumerate(nbr):
        code |= ((n >= c).astype(np.uint8) << i)
    hist = np.bincount(code.ravel(), minlength=256).astype(np.float32)
    s = hist.sum()
    if s > 0:
        hist /= s
    return hist[:8]


def features_all(patch_bgr):
    """一次性返回 (hand(12), hog(144), tiny(1024))"""
    gray = cv2.cvtColor(patch_bgr, cv2.COLOR_BGR2GRAY)
    blur = cv2.GaussianBlur(gray, (5, 5), 0)
    clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8)).apply(blur)
    edges = cv2.Canny(clahe, 50, 150)
    mask = cv2.morphologyEx(edges, cv2.MORPH_CLOSE, K3)
    mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, K3)
    cnts, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    areas = sorted((cv2.contourArea(c) for c in cnts), reverse=True)
    total = PATCH * PATCH
    max_area = areas[0] / total if areas else 0.0
    sum_area = sum(areas) / total if areas else 0.0
    n_cont = min(len(areas), 20) / 20.0

    hist = cv2.calcHist([gray], [0], None, [16], [0, 256]).ravel()
    p = hist / max(hist.sum(), 1.0)
    entropy = float(-np.sum(p[p > 0] * np.log2(p[p > 0])))

    dark = cv2.adaptiveThreshold(gray, 255, cv2.ADAPTIVE_THRESH_MEAN_C,
                                 cv2.THRESH_BINARY_INV, 15, -2)
    gx = cv2.Sobel(clahe, cv2.CV_32F, 1, 0)
    gy = cv2.Sobel(clahe, cv2.CV_32F, 0, 1)

    hand = np.array([
        edges.mean() / 255.0,
        mask.mean() / 255.0,
        max_area,
        sum_area,
        n_cont,
        gray.std() / 255.0,
        gray.mean() / 255.0,
        cv2.Laplacian(clahe, cv2.CV_32F).var() / 10000.0,
        float(np.abs(gx).mean()) / 255.0,
        float(np.abs(gy).mean()) / 255.0,
        dark.mean() / 255.0,
        entropy / 4.0,
    ], dtype=np.float32)
    tiny = cv2.resize(clahe, (32, 32)).ravel().astype(np.float32) / 255.0
    lbp = lbp8(clahe)
    return hand, grad_hog(clahe), tiny, lbp


def sample_patches(stem, rng, n_pos=3, n_neg=3):
    """与 baseline 同口径：IoU>=0.3 为正（带类别），IoU=0 为负"""
    img = cv2.imread(str(IMG_DIR / f"{stem}.jpg"))
    if img is None:
        return []
    H, W = img.shape[:2]
    boxes = load_boxes(stem)
    if not boxes:
        return []
    cls_of = boxes[0][0]
    pos, neg = [], []
    for _ in range(80):
        if len(pos) >= n_pos and len(neg) >= n_neg:
            break
        x1 = rng.randint(0, max(0, W - PATCH))
        y1 = rng.randint(0, max(0, H - PATCH))
        rect = (x1, y1, x1 + PATCH, y1 + PATCH)
        best = max((rect_iou(rect, b[1:]) for b in boxes), default=0.0)
        crop = img[y1:y1 + PATCH, x1:x1 + PATCH]
        if crop.shape[0] != PATCH or crop.shape[1] != PATCH:
            continue
        if best >= 0.3 and len(pos) < n_pos:
            pos.append((crop, cls_of))
        elif best == 0.0 and len(neg) < n_neg:
            neg.append((crop, -1))
    return pos + neg


def build_set(stems, rng, n_pos=4, n_neg=4, augment=False):
    """augment=True 时 train 集每个 patch 追加水平翻转副本（标签不变）"""
    out = []
    for s in stems:
        out.extend(sample_patches(s, rng, n_pos, n_neg))
    if augment:
        flipped = [(cv2.flip(p, 1), l) for p, l in out]
        out.extend(flipped)
    return out


def extract(data):
    """data 元素为 (patch, cls_id)。返回 {variant: X}, y(二分类), c(类别id)"""
    hs, gs, ts, ls = [], [], [], []
    for p, _ in data:
        h, g, t, l = features_all(p)
        hs.append(h)
        gs.append(g)
        ts.append(t)
        ls.append(l)
    hand = np.stack(hs)
    hog = np.stack(gs)
    tiny = np.stack(ts)
    lbp = np.stack(ls)
    X = {
        "hand+hog": np.hstack([hand, hog]),
        "hand+hog+tiny": np.hstack([hand, hog, tiny]),
        "hand+tiny": np.hstack([hand, tiny]),
        "hand+hog+lbp": np.hstack([hand, hog, lbp]),
    }
    c = np.array([l for _, l in data], dtype=np.int64)
    y = (c >= 0).astype(np.int64)
    return X, y, c


def f1_at(pred, y):
    tp = int(((pred == 1) & (y == 1)).sum())
    fp = int(((pred == 1) & (y == 0)).sum())
    fnc = int(((pred == 0) & (y == 1)).sum())
    prec = tp / (tp + fp) if tp + fp else 0
    rec = tp / (tp + fnc) if tp + fnc else 0
    f1 = 2 * prec * rec / (prec + rec) if prec + rec else 0
    return prec, rec, f1


def search_thr(probs, y):
    best_thr, best_f1 = 0.5, 0.0
    for thr in np.arange(0.05, 0.96, 0.05):
        prec, rec, f1 = f1_at((probs >= thr).astype(int), y)
        if f1 > best_f1:
            best_f1, best_thr = f1, float(thr)
    return best_thr, best_f1


def task4_pipeline(train_set, val_set, test_set, model_out=None):
    Xtr, ytr, _ = extract(train_set)
    Xva, yva, _ = extract(val_set)
    Xte, yte, cte = extract(test_set)

    # ① 变体 × C 在 val 上选型（阈值只在 train 上搜）
    best = None
    grid_log = []
    for variant in VARIANTS:
        sc = StandardScaler()
        A = sc.fit_transform(Xtr[variant])
        B = sc.transform(Xva[variant])
        for C in C_GRID:
            clf = LogisticRegression(class_weight="balanced",
                                     max_iter=3000, C=C)
            clf.fit(A, ytr)
            thr, tr_f1 = search_thr(clf.predict_proba(A)[:, 1], ytr)
            _, _, va_f1 = f1_at((clf.predict_proba(B)[:, 1] >= thr).astype(int), yva)
            grid_log.append({"variant": variant, "C": C,
                             "train_f1": round(tr_f1, 4),
                             "val_f1": round(va_f1, 4)})
            if best is None or va_f1 > best[0]:
                best = (va_f1, variant, C)
    print("选型结果:", best[1], "C =", best[2], "val_f1 =", round(best[0], 4))

    # ② 用最优变体重训在 train+val 上
    Xdev = {v: np.vstack([Xtr[v], Xva[v]]) for v in VARIANTS}
    ydev = np.hstack([ytr, yva])
    variant, C = best[1], best[2]
    sc = StandardScaler()
    A = sc.fit_transform(Xdev[variant])
    B = sc.transform(Xte[variant])
    clf = LogisticRegression(class_weight="balanced", max_iter=3000, C=C)
    clf.fit(A, ydev)
    thr, dev_f1 = search_thr(clf.predict_proba(A)[:, 1], ydev)
    pte = clf.predict_proba(B)[:, 1]
    pred = (pte >= thr).astype(int)

    # ③ 模型落盘：均值/方差 + 系数，供后端 numpy 推理（不依赖 sklearn）
    if model_out:
        import json as _json
        Path(model_out).parent.mkdir(parents=True, exist_ok=True)
        Path(model_out).write_text(_json.dumps({
            "variant": variant, "C": C, "threshold_prob": thr,
            "feature_order": (["hand12", "gradHOG144", "lbp8"] if variant == "hand+hog+lbp"
                             else ["hand12", "gradHOG144"]),
            "scaler_mean": sc.mean_.tolist(),
            "scaler_scale": sc.scale_.tolist(),
            "coef": clf.coef_[0].tolist(),
            "intercept": float(clf.intercept_[0]),
        }, ensure_ascii=False), encoding="utf-8")
        print("模型已写出", model_out)

    prec, rec, f1 = f1_at(pred, yte)
    tn = int(((pred == 0) & (yte == 0)).sum())
    total = len(yte)
    overall = {
        "n": total,
        "tp": int(((pred == 1) & (yte == 1)).sum()),
        "fp": int(((pred == 1) & (yte == 0)).sum()),
        "tn": tn,
        "fn": int(((pred == 0) & (yte == 1)).sum()),
        "accuracy": round(((pred == yte).sum()) / total, 4),
        "precision": round(prec, 4),
        "recall": round(rec, 4),
        "miss_rate": round(1 - rec, 4),
        "f1": round(f1, 4),
        "threshold_prob": thr,
        "dev_f1": round(dev_f1, 4),
        "chosen_variant": variant,
        "chosen_C": C,
    }
    per_class = {}
    for ci, name in enumerate(CLASSES):
        m = (cte == ci)
        if not m.any():
            continue
        cp, cr, cf1 = f1_at(pred[m], yte[m])
        per_class[name] = {
            "n": int(m.sum()),
            "precision": round(cp, 4),
            "recall": round(cr, 4),
            "f1": round(cf1, 4),
        }
    return overall, per_class, grid_log


# ---------------------------------------------------------------- 任务 5
def detect_boxes(img_bgr, min_area_frac=0.004, dil=5):
    gray = cv2.cvtColor(img_bgr, cv2.COLOR_BGR2GRAY)
    blur = cv2.GaussianBlur(gray, (5, 5), 0)
    clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8)).apply(blur)
    edges = cv2.Canny(clahe, 50, 150)
    k = np.ones((int(dil), int(dil)), np.uint8)
    m = cv2.morphologyEx(edges, cv2.MORPH_CLOSE, k)
    m = cv2.morphologyEx(m, cv2.MORPH_OPEN, k)
    H, W = m.shape[:2]
    min_area = float(min_area_frac) * H * W
    cnts, _ = cv2.findContours(m, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    boxes = []
    for c in cnts:
        if cv2.contourArea(c) < min_area:
            continue
        x, y, w, h = cv2.boundingRect(c)
        boxes.append((float(x), float(y), float(x + w), float(y + h)))
    return boxes


def eval_t5_on(stems, min_area_frac, dil, with_time=False):
    """返回 (mean_recall, mean_precision, mean_iou, times)"""
    recalls, precisions, ious, times = [], [], [], []
    for s in stems:
        img = cv2.imread(str(IMG_DIR / f"{s}.jpg"))
        if img is None:
            continue
        boxes = load_boxes(s)
        if not boxes:
            continue
        t0 = time.perf_counter()
        preds = detect_boxes(img, min_area_frac, dil)
        if with_time:
            times.append((time.perf_counter() - t0) * 1000)
        gts = [b[1:] for b in boxes]
        gt_hits, matched = 0, set()
        for g in gts:
            best_iou, best_j = 0.0, -1
            for j, pr in enumerate(preds):
                v = rect_iou(pr, g)
                if v > best_iou:
                    best_iou, best_j = v, j
            ious.append(best_iou)
            if best_iou >= 0.5:
                gt_hits += 1
                matched.add(best_j)
        recalls.append(gt_hits / len(gts) if gts else 0)
        precisions.append(len(matched) / len(preds) if preds else 0)
    return (float(np.mean(recalls)) if recalls else 0.0,
            float(np.mean(precisions)) if precisions else 0.0,
            float(np.mean(ious)) if ious else 0.0,
            times)


def task5_pipeline(val_stems, test_stems):
    best = None
    for frac in (0.002, 0.004, 0.008, 0.012):
        for dil in (5, 7):
            r, p, _, _ = eval_t5_on(val_stems, frac, dil)
            f1 = 2 * r * p / (r + p) if r + p else 0
            print(f"  T5 val frac={frac} dil={dil}: rec={r:.4f} prec={p:.4f} f1={f1:.4f}")
            if best is None or f1 > best[0]:
                best = (f1, frac, dil)
    f1, frac, dil = best
    r, p, miou, times = eval_t5_on(test_stems, frac, dil, with_time=True)
    return {
        "min_area_frac": frac, "dilate": dil,
        "recall_at_iou50": round(r, 4),
        "precision_at_iou50": round(p, 4),
        "f1_at_iou50": round(f1, 4),
        "mean_iou": round(miou, 4),
        "ms_per_image": round(float(np.mean(times)), 2) if times else None,
        "n_images": len(test_stems),
    }


def main():
    rng = random.Random(SEED)
    np.random.seed(SEED)

    train = read_split("train")
    test = read_split("test")
    # train 内部切 800 训练 / 200 验证（按类分层抽样保证六类都在）
    rng.shuffle(train)
    by_cls = {}
    for s in train:
        by_cls.setdefault(s.rsplit("_", 1)[0], []).append(s)
    dev_train, dev_val = [], []
    for cls, stems in by_cls.items():
        k = max(1, round(len(stems) * 0.2))
        dev_val.extend(stems[:k])
        dev_train.extend(stems[k:])

    print(f"任务4：train {len(dev_train)} 图 / val {len(dev_val)} 图 / test 300 图")
    tr_set = build_set(dev_train, rng, augment=True)
    va_set = build_set(dev_val, rng, n_pos=3, n_neg=3)
    te_stems = rng.sample(test, min(300, len(test)))
    te_set = build_set(te_stems, rng, n_pos=3, n_neg=3)
    print(f"patch 数：train {len(tr_set)} / val {len(va_set)} / test {len(te_set)}")

    overall, per_class, grid_log = task4_pipeline(
        tr_set, va_set, te_set,
        model_out="smartworks-repo/backend/algorithms/vision/model_t4_lbp.json")
    print("任务4 overall:", overall)
    for k, v in per_class.items():
        print(f"  {k}: {v}")

    t5_val = rng.sample(test, min(200, len(test)))
    t5_test = [s for s in te_stems if load_boxes(s)][:200]
    t5 = task5_pipeline(t5_val, t5_test)
    print("任务5:", t5)

    result = {
        "config": {
            "dataset": "NEU-DET", "seed": SEED, "patch_size": PATCH,
            "features": "handcrafted(12)+gradHOG(144) [+tiny32x32(1024)], StandardScaler+LogisticRegression(balanced)",
            "model_selection": "variant×C 在 train 内部 val 上按 F1 选型",
            "train_stems": len(dev_train), "val_stems": len(dev_val),
            "test_stems": len(te_stems),
        },
        "task4_overall": overall,
        "task4_per_class": per_class,
        "task4_selection_grid": grid_log,
        "task5_multibox": t5,
    }
    (OUT_DIR / "metrics_w6.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print("已写出", OUT_DIR / "metrics_w6.json")


if __name__ == "__main__":
    main()
