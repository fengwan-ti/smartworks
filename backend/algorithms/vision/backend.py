# -*- coding: utf-8 -*-
"""可选深度学习推理适配器。

当前仓库只带 6 张样例图，没有 NEU-DET 全量训练集，也没有训练好的权重，
所以默认仍是传统 CV。这个模块提供 **ONNX 检测模型** 的插拔入口：

    VISION_ONNX_MODEL=D:\\models\\defect.onnx
    VISION_BACKEND=onnx

模型输出约定（简单、可替换）：
    output shape = (1, N, 6)
    每行 = [x1, y1, x2, y2, score, class_id]（像素坐标）
如果你的 YOLO 导出格式不同，只需要改 `_parse_detections`，不要改
`detect_defect` 的业务返回结构。
"""
from __future__ import annotations

import os
import threading

try:
    import cv2
    import numpy as np
except ImportError:  # pragma: no cover
    cv2 = None
    np = None

_SESSIONS = {}
_LOCK = threading.Lock()


def _session(model_path):
    if cv2 is None or np is None:
        return None
    try:
        import onnxruntime as ort
    except ImportError:
        return None
    with _LOCK:
        if model_path not in _SESSIONS:
            try:
                _SESSIONS[model_path] = ort.InferenceSession(
                    model_path, providers=['CPUExecutionProvider'])
            except Exception:
                return None
        return _SESSIONS[model_path]


def _parse_detections(output, conf_threshold):
    """兼容 (1,N,6) 的简单检测输出。"""
    arr = np.asarray(output)
    if arr.ndim == 3:
        arr = arr[0]
    if arr.ndim != 2 or arr.shape[1] < 6:
        return []
    rows = []
    for row in arr:
        score = float(row[4])
        if score < conf_threshold:
            continue
        x1, y1, x2, y2 = [float(v) for v in row[:4]]
        cls = int(row[5])
        if x2 <= x1 or y2 <= y1:
            continue
        rows.append({'x1': x1, 'y1': y1, 'x2': x2, 'y2': y2,
                     'area': round((x2 - x1) * (y2 - y1), 2),
                     'score': round(score, 4), 'class_id': cls})
    rows.sort(key=lambda x: -x['area'])
    return rows


def detect_onnx(image_bgr, params=None):
    """用 ONNX 模型检测；没有模型/依赖/输出不匹配时返回 None（调用方回退 CV）。"""
    p = dict(params or {})
    model_path = p.get('onnx_model') or os.environ.get('VISION_ONNX_MODEL', '')
    backend = p.get('backend') or os.environ.get('VISION_BACKEND', '')
    if backend != 'onnx' or not model_path or not os.path.exists(model_path):
        return None
    sess = _session(model_path)
    if sess is None:
        return None

    # 输入约定 NCHW；从模型元数据取 H/W，缺省 640x640
    inp = sess.get_inputs()[0]
    shape = list(inp.shape)
    h = int(shape[2]) if len(shape) == 4 and isinstance(shape[2], int) else 640
    w = int(shape[3]) if len(shape) == 4 and isinstance(shape[3], int) else 640
    img = cv2.resize(image_bgr, (w, h))
    x = img[:, :, ::-1].astype(np.float32) / 255.0  # BGR -> RGB
    x = np.transpose(x, (2, 0, 1))[None, ...]
    try:
        outputs = sess.run(None, {inp.name: x})
    except Exception:
        return None
    conf = float(p.get('onnx_conf_threshold', 0.25))
    boxes = _parse_detections(outputs[0], conf)
    if not boxes:
        return {'result_label': 'ok', 'confidence': 0.5,
                'boxes': [], 'backend': 'onnx'}
    return {
        'result_label': 'defect',
        'confidence': round(max(b['score'] for b in boxes), 4),
        'boxes': boxes,
        'backend': 'onnx',
    }
