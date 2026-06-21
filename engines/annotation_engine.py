"""
自动标注引擎 — YOLO 模型推理 + 结果回写数据库
"""
from pathlib import Path
from typing import List, Optional
from models.dataset import Image, Annotation
from engines.data_manager import DataManager
from utils.constants import AnnotationStatus
from db_manager import DBManager


class AnnotationEngine:
    """自动标注引擎"""

    def __init__(self):
        self._model = None
        self._model_path: Optional[str] = None

    def load_model(self, model_path: str) -> bool:
        """加载 YOLO 模型"""
        try:
            from ultralytics import YOLO
            self._model = YOLO(model_path)
            self._model_path = model_path
            return True
        except Exception as e:
            print(f"[AnnotationEngine] 模型加载失败: {e}")
            return False

    def auto_label_dataset(
        self,
        dataset_id: int,
        confidence_threshold: float = 0.25,
        progress_callback=None
    ) -> int:
        """
        对数据集所有未标注图像运行 YOLO 自动标注

        Args:
            dataset_id: 数据集 ID
            confidence_threshold: 置信度阈值
            progress_callback: 进度回调 (current, total)

        Returns:
            处理的图像数量
        """
        if self._model is None:
            raise RuntimeError("请先加载模型")

        images = DataManager.get_images(dataset_id, page_size=99999)
        total = len(images)
        processed = 0

        for i, img in enumerate(images):
            if progress_callback:
                progress_callback(i + 1, total)

            # 跳过已人工标注的
            if img.annotation_status == AnnotationStatus.REVIEWED.value:
                continue

            try:
                self._auto_label_image(img, confidence_threshold)
                processed += 1
            except Exception as e:
                print(f"[AnnotationEngine] 图像 {img.filename} 标注失败: {e}")
                continue

        DataManager._refresh_counts(dataset_id)
        return processed

    def auto_label_single(
        self, image_id: int, confidence_threshold: float = 0.25
    ) -> List[dict]:
        """
        对单张图像运行自动标注

        Returns:
            标注数据列表 [{class_name, cx, cy, width, height, confidence, source}]
        """
        if self._model is None:
            raise RuntimeError("请先加载模型")

        img = DBManager.get_by_id(Image, image_id)
        if img is None:
            return []

        return self._auto_label_image(img, confidence_threshold)

    def _auto_label_image(self, img: Image, conf_threshold: float) -> List[dict]:
        """对单张图像执行推理并保存结果"""
        results = self._model.predict(
            source=img.file_path,
            conf=conf_threshold,
            verbose=False,
        )

        annotations_data = []
        for result in results:
            boxes = result.boxes
            if boxes is None or len(boxes) == 0:
                continue

            img_h, img_w = result.orig_shape[:2]

            for box in boxes:
                cls_id = int(box.cls[0])
                conf = float(box.conf[0])
                cls_name = self._model.names.get(cls_id, f"class_{cls_id}")

                # YOLO 输出格式: (x1, y1, x2, y2) 像素坐标
                x1, y1, x2, y2 = box.xyxy[0].tolist()

                # 转 YOLO 归一化
                from utils.image_utils import normalize_bbox_pixel_to_yolo
                cx, cy, w, h = normalize_bbox_pixel_to_yolo(
                    x1, y1, x2, y2, img_w, img_h
                )

                annotations_data.append({
                    "class_name": cls_name,
                    "cx": cx, "cy": cy, "width": w, "height": h,
                    "confidence": conf,
                    "source": "auto",
                })

        # 保存到数据库
        if annotations_data:
            DataManager.save_annotations(img.id, annotations_data, source="auto")

        return annotations_data

    def is_loaded(self) -> bool:
        return self._model is not None

    def get_class_names(self) -> List[str]:
        """获取模型类别名称"""
        if self._model is None:
            return []
        return list(self._model.names.values())
