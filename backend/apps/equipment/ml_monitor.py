# -*- coding: utf-8 -*-
"""设备三态（normal / wearing / abnormal）的可选 ML 上位替代。

数据：data/equipment_sensor.csv（12k 行，带 state 标签）。
用途：训练 RandomForest 与“单通道振动阈值”基线对比，输出准确率/宏 F1/混淆矩阵；
没有 scikit-learn 或模型文件时，生产逻辑仍走原阈值规则，不影响演示。
"""
from __future__ import annotations

import csv
from functools import lru_cache
from pathlib import Path

from django.conf import settings

FEATURES = ('vibration', 'temperature', 'current', 'speed')
MODEL_PATH = Path(settings.BASE_DIR).parent / 'data' / 'models' / 'equipment_state.joblib'


def dataset_path():
    return Path(settings.BASE_DIR).parent / 'data' / 'equipment_sensor.csv'


def load_dataset(path=None):
    path = Path(path or dataset_path())
    if not path.exists():
        raise FileNotFoundError(path)
    rows, labels = [], []
    with path.open(encoding='utf-8-sig', newline='') as f:
        for r in csv.DictReader(f):
            try:
                rows.append([float(r[k]) for k in FEATURES])
                labels.append(r['state'])
            except (KeyError, TypeError, ValueError):
                continue
    return rows, labels


def train_model(test_size=0.2, random_state=42):
    """训练并持久化；返回 metrics dict。没有 sklearn 时抛 ImportError。"""
    from sklearn.ensemble import RandomForestClassifier
    from sklearn.metrics import accuracy_score, confusion_matrix, f1_score
    from sklearn.model_selection import train_test_split
    import joblib

    x, y = load_dataset()
    if len(set(y)) < 2 or len(y) < 30:
        raise ValueError('样本不足，无法训练')
    x_train, x_test, y_train, y_test = train_test_split(
        x, y, test_size=test_size, random_state=random_state, stratify=y)
    clf = RandomForestClassifier(
        n_estimators=200, max_depth=12, class_weight='balanced',
        random_state=random_state, n_jobs=-1)
    clf.fit(x_train, y_train)
    pred = clf.predict(x_test)
    metrics = {
        'samples': len(y),
        'train': len(y_train),
        'test': len(y_test),
        'accuracy': round(float(accuracy_score(y_test, pred)), 4),
        'macro_f1': round(float(f1_score(y_test, pred, average='macro')), 4),
        'labels': sorted(set(y)),
        'confusion': confusion_matrix(y_test, pred, labels=sorted(set(y))).tolist(),
        'features': list(FEATURES),
    }
    MODEL_PATH.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump({'model': clf, 'features': list(FEATURES), 'metrics': metrics},
                MODEL_PATH)
    metrics['model_path'] = str(MODEL_PATH)
    return metrics


@lru_cache(maxsize=1)
def _load_bundle():
    if not MODEL_PATH.exists():
        return None
    try:
        import joblib
    except ImportError:
        return None
    return joblib.load(MODEL_PATH)


def predict_state(*, vibration, temperature, current, speed):
    """可选推理；没有模型/依赖返回 None，调用方回退阈值规则。"""
    bundle = _load_bundle()
    if bundle is None:
        return None
    clf = bundle['model']
    features = bundle['features']
    values = {'vibration': vibration, 'temperature': temperature,
              'current': current, 'speed': speed}
    row = [[float(values[k]) for k in features]]
    label = clf.predict(row)[0]
    proba = None
    if hasattr(clf, 'predict_proba'):
        p = clf.predict_proba(row)[0]
        proba = round(float(max(p)), 4)
    return {'state': str(label), 'confidence': proba,
            'model': 'random_forest', 'features': features}

