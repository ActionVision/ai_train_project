"""
图像处理工具
"""
import cv2
from pathlib import Path
from typing import Optional, Tuple
from PySide6.QtGui import QPixmap, QImage
from PySide6.QtCore import Qt


def get_image_size(filepath: str) -> Tuple[int, int]:
    """获取图像宽高 (不加载全图)"""
    img = cv2.imread(filepath)
    if img is not None:
        return img.shape[1], img.shape[0]
    return 0, 0


def load_pixmap(filepath: str, max_size: int = 800) -> Optional[QPixmap]:
    """加载图像为 QPixmap，超过 max_size 时等比缩放"""
    if not Path(filepath).exists():
        return None

    img = cv2.imread(filepath)
    if img is None:
        return None

    img = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
    h, w, c = img.shape

    # 等比缩放
    if max(h, w) > max_size:
        scale = max_size / max(h, w)
        new_w, new_h = int(w * scale), int(h * scale)
        img = cv2.resize(img, (new_w, new_h))

    h, w, c = img.shape
    qimg = QImage(img.data, w, h, w * c, QImage.Format_RGB888)
    return QPixmap.fromImage(qimg)


def load_thumbnail(filepath: str, thumb_size: int = 120) -> Optional[QPixmap]:
    """加载缩略图"""
    return load_pixmap(filepath, max_size=thumb_size)


def cv2_to_qpixmap(cv_img) -> QPixmap:
    """cv2 BGR 图像 转 QPixmap"""
    rgb = cv2.cvtColor(cv_img, cv2.COLOR_BGR2RGB)
    h, w, c = rgb.shape
    qimg = QImage(rgb.data, w, h, w * c, QImage.Format_RGB888)
    return QPixmap.fromImage(qimg)


def draw_bbox(cv_img, bboxes: list, class_names: list = None,
              confidences: list = None, color=(0, 255, 0), thickness=2):
    """在图像上画检测框 (cv2 BGR 格式)"""
    import numpy as np
    img = cv_img.copy()
    for i, bbox in enumerate(bboxes):
        x1, y1, x2, y2 = int(bbox[0]), int(bbox[1]), int(bbox[2]), int(bbox[3])
        cv2.rectangle(img, (x1, y1), (x2, y2), color, thickness)
        label = ""
        if class_names and i < len(class_names):
            label = class_names[i]
        if confidences and i < len(confidences):
            label = f"{label} {confidences[i]:.2f}"
        if label:
            cv2.putText(img, label, (x1, y1 - 5),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.5, color, 1)
    return img


def normalize_bbox_pixel_to_yolo(x1, y1, x2, y2, img_w, img_h):
    """像素坐标 → YOLO 归一化坐标 (cx, cy, w, h)"""
    cx = ((x1 + x2) / 2) / img_w
    cy = ((y1 + y2) / 2) / img_h
    w = (x2 - x1) / img_w
    h = (y2 - y1) / img_h
    return cx, cy, w, h


def normalize_bbox_yolo_to_pixel(cx, cy, w, h, img_w, img_h):
    """YOLO 归一化坐标 → 像素坐标 (x1, y1, x2, y2)"""
    x1 = (cx - w / 2) * img_w
    y1 = (cy - h / 2) * img_h
    x2 = (cx + w / 2) * img_w
    y2 = (cy + h / 2) * img_h
    return int(x1), int(y1), int(x2), int(y2)
