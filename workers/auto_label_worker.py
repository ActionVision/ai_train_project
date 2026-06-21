"""
自动标注后台线程
"""
from PySide6.QtCore import QThread, Signal
from engines.annotation_engine import AnnotationEngine


class AutoLabelWorker(QThread):
    """后台自动标注线程"""
    progress = Signal(int, int)        # current, total
    image_done = Signal(int, list)     # image_id, annotations_data
    finished = Signal(int)             # processed count
    error = Signal(str)

    def __init__(self, dataset_id: int, model_path: str,
                 confidence: float = 0.25):
        super().__init__()
        self.dataset_id = dataset_id
        self.model_path = model_path
        self.confidence = confidence

    def run(self):
        try:
            engine = AnnotationEngine()
            if not engine.load_model(self.model_path):
                self.error.emit("模型加载失败")
                return

            count = engine.auto_label_dataset(
                self.dataset_id,
                confidence_threshold=self.confidence,
                progress_callback=lambda cur, tot: self.progress.emit(cur, tot),
            )
            self.finished.emit(count)
        except Exception as e:
            self.error.emit(str(e))
