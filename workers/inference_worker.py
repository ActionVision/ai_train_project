"""
推理后台线程 — 批量推理 / 视频推理
"""
from PySide6.QtCore import QThread, Signal
from engines.inference_engine import InferenceEngine


class InferenceWorker(QThread):
    """后台推理线程"""
    progress = Signal(int, int)
    result_ready = Signal(str, object)  # image_path, result_dict
    finished = Signal(int)             # total results
    error = Signal(str)
    log = Signal(str)

    def __init__(self, task_type: str, source_path: str,
                 model_path: str, output_path: str = None,
                 conf: float = 0.25, iou: float = 0.45):
        super().__init__()
        self.task_type = task_type  # "image" / "folder" / "video"
        self.source_path = source_path
        self.model_path = model_path
        self.output_path = output_path
        self.conf = conf
        self.iou = iou

    def run(self):
        try:
            engine = InferenceEngine()
            if not engine.load_model(self.model_path):
                self.error.emit("模型加载失败")
                return

            if self.task_type == "image":
                self.log.emit("单图推理中...")
                result = engine.predict_image(self.source_path, self.conf, self.iou)
                self.result_ready.emit(self.source_path, result)
                self.finished.emit(1)

            elif self.task_type == "folder":
                self.log.emit(f"批量推理: {self.source_path}")
                results = engine.predict_folder(
                    self.source_path, self.conf, self.iou,
                    progress_callback=lambda c, t: self.progress.emit(c, t)
                )
                for r in results:
                    self.result_ready.emit(r["image_path"], r)
                self.finished.emit(len(results))

            elif self.task_type == "video":
                self.log.emit(f"视频推理: {self.source_path}")
                output = engine.predict_video(
                    self.source_path, self.conf, self.iou,
                    output_path=self.output_path,
                    progress_callback=lambda c, t: self.progress.emit(c, t)
                )
                self.result_ready.emit(output, {"video_output": output})
                self.finished.emit(1)

        except Exception as e:
            import traceback
            self.error.emit(traceback.format_exc())
