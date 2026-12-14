#!/usr/bin/env python
"""W9 小型 CNN 实验：金属表面缺陷 patch 级二分类（二代方案，对照传统 F1 0.9167）。

数据与切分完全复用 W6/W8 口径（build_set / 同一 seed / 同一 patch 采样），
只把特征+模型从「手工特征+LR」换成「3 层卷积 CNN」，验证深度模型能否突破传统特征饱和。
"""
import random
import sys
from pathlib import Path

import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F

sys.path.insert(0, str(Path(__file__).resolve().parent))
from vision_w8 import (  # noqa: E402
    CLASSES, SEED, PATCH, read_split, build_set,
)

torch.manual_seed(SEED)
np.random.seed(SEED)


class TinyCNN(nn.Module):
    def __init__(self):
        super().__init__()
        self.features = nn.Sequential(
            nn.Conv2d(1, 32, 3, padding=1), nn.BatchNorm2d(32), nn.ReLU(), nn.MaxPool2d(2),
            nn.Conv2d(32, 64, 3, padding=1), nn.BatchNorm2d(64), nn.ReLU(), nn.MaxPool2d(2),
            nn.Conv2d(64, 128, 3, padding=1), nn.BatchNorm2d(128), nn.ReLU(), nn.MaxPool2d(2),
        )
        self.head = nn.Sequential(
            nn.Flatten(), nn.Linear(128 * 12 * 12, 256), nn.ReLU(), nn.Dropout(0.3),
            nn.Linear(256, 1),
        )

    def forward(self, x):
        return self.head(self.features(x))


def to_gray_tensor(data):
    xs = []
    for p, _ in data:
        g = (p.astype(np.float32) / 255.0).mean(axis=2, keepdims=True)  # BGR->灰度
        xs.append(g)
    X = torch.from_numpy(np.stack(xs)).permute(0, 3, 1, 2)  # NCHW
    y = torch.from_numpy(np.array([1 if l >= 0 else 0 for _, l in data],
                                  dtype=np.int64))
    return X, y


def f1_at(pred, y):
    tp = int(((pred == 1) & (y == 1)).sum())
    fp = int(((pred == 1) & (y == 0)).sum())
    fn = int(((pred == 0) & (y == 1)).sum())
    prec = tp / (tp + fp) if tp + fp else 0.0
    rec = tp / (tp + fn) if tp + fn else 0.0
    return prec, rec, (2 * prec * rec / (prec + rec) if prec + rec else 0.0)


def main():
    rng = random.Random(SEED)
    train = read_split("train")
    test = read_split("test")
    rng.shuffle(train)
    by_cls = {}
    for s in train:
        by_cls.setdefault(s.rsplit("_", 1)[0], []).append(s)
    dev_train, dev_val = [], []
    for cls, stems in by_cls.items():
        k = max(1, round(len(stems) * 0.2))
        dev_val.extend(stems[:k])
        dev_train.extend(stems[k:])

    tr = build_set(dev_train, rng, augment=True)
    va = build_set(dev_val, rng, n_pos=3, n_neg=3)
    te_stems = rng.sample(test, min(300, len(test)))
    te = build_set(te_stems, rng, n_pos=3, n_neg=3)
    print(f"patch：train {len(tr)} / val {len(va)} / test {len(te)}")

    Xtr, ytr = to_gray_tensor(tr)
    Xva, yva = to_gray_tensor(va)
    Xte, yte = to_gray_tensor(te)

    model = TinyCNN()
    opt = torch.optim.Adam(model.parameters(), lr=1e-3)
    pos_weight = torch.tensor([(ytr == 0).float().sum() / (ytr == 1).float().sum()])
    for ep in range(8):
        model.train()
        idx = torch.randperm(len(Xtr))
        tot = 0.0
        for i in range(0, len(Xtr), 128):
            b = idx[i:i + 128]
            xb, yb = Xtr[b], ytr[b]
            opt.zero_grad()
            loss = F.binary_cross_entropy_with_logits(
                model(xb).squeeze(1), yb.float(), pos_weight=pos_weight)
            loss.backward()
            opt.step()
            tot += float(loss) * len(b)
        model.eval()
        with torch.no_grad():
            pv = torch.sigmoid(model(Xva).squeeze(1)).numpy()
        _, _, vf1 = f1_at((pv >= 0.5).astype(int), yva.numpy())
        print(f"epoch {ep+1}: loss={tot/len(Xtr):.4f} val_f1@0.5={vf1:.4f}")

    model.eval()
    with torch.no_grad():
        ptr = torch.sigmoid(model(Xtr).squeeze(1)).numpy()
        pte = torch.sigmoid(model(Xte).squeeze(1)).numpy()
    # 阈值在 train 上搜 F1
    best_thr, best_f1 = 0.5, 0.0
    for thr in np.arange(0.1, 0.96, 0.05):
        _, _, f1 = f1_at((ptr >= thr).astype(int), ytr.numpy())
        if f1 > best_f1:
            best_f1, best_thr = f1, float(thr)
    pred = (pte >= best_thr).astype(int)
    prec, rec, f1 = f1_at(pred, yte.numpy())
    acc = float((pred == yte.numpy()).mean())
    miss = 1 - rec
    print(f"阈值={best_thr:.2f} (train_f1={best_f1:.4f})")
    print(f"CNN test: acc={acc:.4f} P={prec:.4f} R={rec:.4f} miss={miss:.4f} F1={f1:.4f}")
    out = {"acc": acc, "precision": prec, "recall": rec,
           "miss_rate": miss, "f1": f1, "threshold": best_thr,
           "baseline_lr_f1": 0.9167, "n_test_patches": int(len(te))}
    Path("data/NEU-DET/baseline/metrics_w9_cnn.json").write_text(
        __import__("json").dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    print("metrics -> data/NEU-DET/baseline/metrics_w9_cnn.json")


if __name__ == "__main__":
    main()
