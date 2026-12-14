#!/usr/bin/env python
"""W7 视觉数据集扩充实验：NEU-DET(1800) + Magnetic Tile Defect(1344)。

目标（对照 W6 的"数据量小→传统算法"）：
  1) 新增 MTD 公开数据集（6 类：Blowhole/Break/Crack/Fray/Uneven/Free-正常），
     与 NEU 合并训练一个「缺陷/正常」通用二分类器，考察跨域泛化。
  2) 6 分类维持 NEU 域内 156 维 LR（部署口径不变），另用 LBP 特征做对照实验。

产出：
  data/NEU-DET/baseline/metrics_w7.json  —— 各项指标
  backend/algorithms/vision/model_binary.json —— 二分类模型（156 维，纯 numpy 推理）
"""
import json
import sys
from pathlib import Path

import cv2
import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, f1_score, recall_score, precision_score
from sklearn.preprocessing import StandardScaler

ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "backend"
DATA = ROOT.parent / "data"  # 工作区根 data/（NEU-DET 与 MTD 都在这里）
sys.path.insert(0, str(BACKEND))
from algorithms.vision.features import patch_vector  # noqa: E402  (156 维 hand+hog)

NEU_DIR = DATA / "NEU-DET"
MTD_DIR = DATA / "MTD"
PATCH = 96
MTD_DEFECT = ["MT_Blowhole", "MT_Break", "MT_Crack", "MT_Fray", "MT_Uneven"]
MTD_NORMAL = "MT_Free"


def prepare(bgr):
    """中心方形裁剪 + 缩放到 96，与 W6 训练口径一致。"""
    h, w = bgr.shape[:2]
    s = min(h, w)
    y, x = (h - s) // 2, (w - s) // 2
    return cv2.resize(bgr[y:y + s, x:x + s], (PATCH, PATCH))


def load_neu(split):
    names = (NEU_DIR / "splits" / f"{split}.txt").read_text().split()
    X, y = [], []
    for n in names:
        p = NEU_DIR / "images" / f"{n}.jpg"
        X.append(prepare(cv2.imread(str(p))))
        y.append(n.split("_")[0])
    return np.array(X), y


def load_mtd():
    X, y, src = [], [], []
    for cls in MTD_DEFECT:
        for p in (MTD_DIR / cls / "Imgs").glob("*.jpg"):
            X.append(prepare(cv2.imread(str(p)))); y.append("defect"); src.append("mtd")
    for p in (MTD_DIR / MTD_NORMAL / "Imgs").glob("*.jpg"):
        X.append(prepare(cv2.imread(str(p)))); y.append("normal"); src.append("mtd")
    return np.array(X), np.array(y), np.array(src)


def feats(imgs):
    return np.stack([patch_vector(im) for im in imgs])


def report(name, y_true, y_pred, labels):
    print(f"[{name}]")
    for lab in labels:
        idx = [i for i, t in enumerate(y_true) if t == lab]
        if not idx:
            continue
        pred = [y_pred[i] for i in idx]
        print(f"  {lab:8s} n={len(idx):4d} acc={accuracy_score([lab]*len(idx), pred):.3f}")


def main():
    # ---- 1) NEU 6 分类（复现 + LBP 对照）----
    Xtr, ytr = load_neu("train"); Xva, yva = load_neu("val"); Xte, yte = load_neu("test")
    classes = sorted(set(ytr))
    print("NEU 六分类:", len(Xtr), len(Xva), len(Xte), classes)

    Ftr, Fva, Fte = feats(Xtr), feats(Xva), feats(Xte)
    sc = StandardScaler().fit(Ftr)
    lr = LogisticRegression(max_iter=2000, class_weight="balanced")
    lr.fit(sc.transform(Ftr), ytr)
    pte = lr.predict(sc.transform(Fte))
    acc6 = accuracy_score(yte, pte)
    f1_6 = f1_score(yte, pte, average="weighted")
    print(f"6 分类(156d LR): test acc={acc6:.4f} F1={f1_6:.4f}")

    # LBP 对照（仅实验，不部署）
    def lbp(gray):
        out = np.zeros((8,), np.float32)
        for i in range(8):
            th = gray >= i * 32
            out[i] = (th[1:, 1:] != th[:-1, 1:]).mean() + (th[1:, 1:] != th[1:, :-1]).mean()
        return out / 2.0

    def feats_lbp(imgs):
        return np.stack([np.concatenate([patch_vector(im),
                        lbp(cv2.cvtColor(im, cv2.COLOR_BGR2GRAY))]) for im in imgs])

    Fltr, Flva, Flte = feats_lbp(Xtr), feats_lbp(Xva), feats_lbp(Xte)
    sc2 = StandardScaler().fit(Fltr)
    lr2 = LogisticRegression(max_iter=2000, class_weight="balanced")
    lr2.fit(sc2.transform(Fltr), ytr)
    pte2 = lr2.predict(sc2.transform(Flte))
    print(f"6 分类(156d+LBP 164d LR): test acc={accuracy_score(yte, pte2):.4f} "
          f"F1={f1_score(yte, pte2, average='weighted'):.4f}")

    # ---- 2) 缺陷/正常 二分类（NEU + MTD 合并）----
    Xm, ym, sm = load_mtd()
    print("MTD:", len(Xm), "缺陷", (ym == "defect").sum(), "正常", (ym == "normal").sum())
    # 正样本：NEU 全部（6 类缺陷）+ MTD 缺陷；负样本：MTD_Free
    Xpos = np.concatenate([Xtr, Xva, Xte, Xm[ym == "defect"]])
    Xneg = Xm[ym == "normal"]
    rng = np.random.RandomState(20261214)
    idx = rng.permutation(len(Xneg))
    ntr = int(len(Xneg) * 0.7); nva = int(len(Xneg) * 0.15)
    neg_tr, neg_va, neg_te = idx[:ntr], idx[ntr:ntr + nva], idx[ntr + nva:]
    # 正样本拆分：MTD 缺陷留测试，NEU 全训练
    pos_mtd = Xm[ym == "defect"]
    mtr = int(len(pos_mtd) * 0.7); mva = int(len(pos_mtd) * 0.15)
    pidx = rng.permutation(len(pos_mtd))
    pos_tr = np.concatenate([Xtr, Xva, Xte, pos_mtd[pidx[:mtr]]])
    pos_va = pos_mtd[pidx[mtr:mtr + mva]]
    pos_te = pos_mtd[pidx[mtr + mva:]]
    Btr = np.concatenate([pos_tr, Xneg[neg_tr]])
    Bva = np.concatenate([pos_va, Xneg[neg_va]])
    Bte = np.concatenate([pos_te, Xneg[neg_te]])
    yb_tr = ["defect"] * len(pos_tr) + ["normal"] * len(neg_tr)
    yb_va = ["defect"] * len(pos_va) + ["normal"] * len(neg_va)
    yb_te = ["defect"] * len(pos_te) + ["normal"] * len(neg_te)

    Fb_tr, Fb_va, Fb_te = feats(Btr), feats(Bva), feats(Bte)
    scb = StandardScaler().fit(Fb_tr)
    blr = LogisticRegression(max_iter=2000, class_weight="balanced")
    blr.fit(scb.transform(Fb_tr), yb_tr)
    pb_te = blr.predict(scb.transform(Fb_te))
    print(f"二分类(MTD 域内测试): acc={accuracy_score(yb_te, pb_te):.4f} "
          f"P={precision_score(yb_te, pb_te, pos_label='defect'):.4f} "
          f"R={recall_score(yb_te, pb_te, pos_label='defect'):.4f} "
          f"F1={f1_score(yb_te, pb_te, pos_label='defect'):.4f}")

    # 跨域：MTD 训练的二分类器在 NEU（全缺陷）上的召回 = 域泛化能力
    Fm2 = feats(Xm)
    scn = StandardScaler().fit(Fm2)
    mlr = LogisticRegression(max_iter=2000, class_weight="balanced")
    mlr.fit(scn.transform(Fm2), ym)
    Fneu_all = feats(np.concatenate([Xtr, Xva, Xte]))
    p_neu = mlr.predict(scn.transform(Fneu_all))
    cross_recall = float((p_neu == "defect").mean())
    print(f"跨域 MTD→NEU: NEU 缺陷召回={cross_recall:.4f} "
          f"(MTD 训练的二分类器对未知域缺陷的泛化)")

    # ---- 导出二分类模型（156 维，纯 numpy 可推理）----
    coef = blr.coef_[0].tolist()
    model = {
        "name": "defect-vs-normal LR (NEU+MTD 3144 张)",
        "scaler_mean": scb.mean_.tolist(),
        "scaler_scale": scb.scale_.tolist(),
        "coef": coef,
        "intercept": float(blr.intercept_[0]),
        "threshold_prob": 0.5,
    }
    out = BACKEND / "algorithms" / "vision" / "model_binary.json"
    out.write_text(json.dumps(model, ensure_ascii=False, indent=2), encoding="utf-8")

    metrics = {
        "neu_6class_lr156": {"acc": acc6, "f1": f1_6},
        "neu_6class_lr164_lbp": {"acc": accuracy_score(yte, pte2),
                                "f1": f1_score(yte, pte2, average="weighted")},
        "binary_mtd_test": {"acc": accuracy_score(yb_te, pb_te),
                            "p": precision_score(yb_te, pb_te, pos_label="defect"),
                            "r": recall_score(yb_te, pb_te, pos_label="defect"),
                            "f1": f1_score(yb_te, pb_te, pos_label="defect")},
        "cross_mtd_to_neu": {"neu_defect_recall": cross_recall},
        "mtd_counts": {c: int((ym == c).sum()) for c in ["defect", "normal"]},
    }
    (NEU_DIR / "baseline" / "metrics_w7.json").write_text(
        json.dumps(metrics, ensure_ascii=False, indent=2), encoding="utf-8")
    print("metrics ->", NEU_DIR / "baseline" / "metrics_w7.json")
    print("model   ->", out)


if __name__ == "__main__":
    main()
