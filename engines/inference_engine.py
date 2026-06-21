"""
推理引擎 — 单图/批量/视频 YOLO 推理
"""
import datetime
import json
import shutil
from pathlib import Path
from typing import List, Optional

import cv2
import numpy as np

from config import EXPORTS_DIR, MODELS_DIR
from db_manager import DBManager
from models.dataset import Image
from models.registry import Model, InferenceTask
from utils.image_utils import cv2_to_qpixmap, draw_bbox


class InferenceEngine:
    """YOLO 推理引擎"""

    def __init__(self):
        self._model = None
        self._model_path = None

    def load_model(self, model_path: str) -> bool:
        try:
            from ultralytics import YOLO
            self._model = YOLO(model_path)
            self._model_path = model_path
            return True
        except Exception as e:
            print(f"[InferenceEngine] 模型加载失败: {e}")
            return False

    def is_loaded(self) -> bool:
        return self._model is not None

    # ===== 单图推理 =====

    def predict_image(self, image_path: str, conf: float = 0.25,
                      iou: float = 0.45) -> dict:
        """
        单图推理
        Returns: {image, bboxes: [(x1,y1,x2,y2,conf,cls_name),...], class_names}
        """
        if not self._model:
            raise RuntimeError("请先加载模型")

        results = self._model.predict(source=image_path, conf=conf, iou=iou,
                                      verbose=False)
        result = results[0]

        boxes_data = []
        if result.boxes is not None:
            for box in result.boxes:
                x1, y1, x2, y2 = box.xyxy[0].tolist()
                conf_val = float(box.conf[0])
                cls_id = int(box.cls[0])
                cls_name = self._model.names.get(cls_id, f"class_{cls_id}")
                boxes_data.append((int(x1), int(y1), int(x2), int(y2),
                                   conf_val, cls_name))

        # 画框
        img = cv2.imread(image_path)
        annotated = draw_bbox(img, [b[:4] for b in boxes_data],
                              [b[5] for b in boxes_data],
                              [b[4] for b in boxes_data])

        return {
            "image_path": image_path,
            "boxes": boxes_data,
            "annotated_img": annotated,  # cv2 BGR numpy array
            "class_names": list(self._model.names.values()),
            "count": len(boxes_data),
        }

    # ===== 批量推理 =====

    def predict_folder(self, folder: str, conf: float = 0.25,
                       iou: float = 0.45, progress_callback=None) -> List[dict]:
        """批量推理，返回所有结果列表"""
        folder = Path(folder)
        results_list = []

        images = list(folder.glob("*.jpg")) + list(folder.glob("*.jpeg")) + \
                  list(folder.glob("*.png")) + list(folder.glob("*.bmp"))

        for i, img_path in enumerate(images):
            if progress_callback:
                progress_callback(i + 1, len(images))
            try:
                r = self.predict_image(str(img_path), conf, iou)
                results_list.append(r)
            except Exception as e:
                print(f"[InferenceEngine] {img_path.name} 推理失败: {e}")

        return results_list

    # ===== 视频推理 =====

    def predict_video(self, video_path: str, conf: float = 0.25,
                      iou: float = 0.45, output_path: str = None,
                      progress_callback=None) -> str:
        """视频推理，输出带标注的视频"""
        if not self._model:
            raise RuntimeError("请先加载模型")

        if output_path is None:
            output_path = str(EXPORTS_DIR /
                              f"video_{datetime.datetime.now().strftime('%m%d_%H%M')}.mp4")

        cap = cv2.VideoCapture(video_path)
        total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        fps = cap.get(cv2.CAP_PROP_FPS)
        width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
        height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))

        fourcc = cv2.VideoWriter_fourcc(*'mp4v')
        out = cv2.VideoWriter(output_path, fourcc, fps, (width, height))

        frame_idx = 0
        while True:
            ret, frame = cap.read()
            if not ret:
                break
            frame_idx += 1
            if progress_callback:
                progress_callback(frame_idx, total_frames)

            # YOLO 推理
            results = self._model.predict(source=frame, conf=conf, iou=iou,
                                          verbose=False)
            boxes_data = []
            if results[0].boxes is not None:
                for box in results[0].boxes:
                    x1, y1, x2, y2 = box.xyxy[0].tolist()
                    conf_val = float(box.conf[0])
                    cls_id = int(box.cls[0])
                    cls_name = self._model.names.get(cls_id, f"cls_{cls_id}")
                    boxes_data.append((int(x1), int(y1), int(x2), int(y2),
                                       conf_val, cls_name))

            annotated_frame = draw_bbox(frame, [b[:4] for b in boxes_data],
                                        [b[5] for b in boxes_data],
                                        [b[4] for b in boxes_data])
            out.write(annotated_frame)

        cap.release()
        out.release()
        return output_path

    # ===== 模型导出 =====

    @staticmethod
    def export_onnx(model_path: str, output_path: str = None) -> str:
        """导出 ONNX 格式"""
        from ultralytics import YOLO
        model = YOLO(model_path)
        export_path = model.export(format="onnx")
        if output_path:
            shutil.copy(export_path, output_path)
        return str(output_path or export_path)

    @staticmethod
    def create_inference_task(model_id: int, source_type: str,
                              source_path: str, output_path: str,
                              conf: float, iou: float,
                              result_count: int) -> InferenceTask:
        """记录推理任务"""
        task = InferenceTask(
            model_id=model_id,
            source_type=source_type,
            source_path=source_path,
            output_path=output_path,
            conf_threshold=conf,
            iou_threshold=iou,
            status="completed",
            result_count=result_count,
        )
        DBManager.add(task)
        return task

    def get_model_names(self) -> List[str]:
        if self._model:
            return list(self._model.names.values())
        return []
