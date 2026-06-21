"""
训练后台线程
"""
from PySide6.QtCore import QThread, Signal
from engines.training_engine import TrainingEngine


class TrainWorker(QThread):
    """后台训练线程"""
    progress = Signal(dict)      # 每个 epoch 的指标 dict
    finished = Signal(object)    # 训练完成的 Model 对象
    error = Signal(str)          # 错误信息
    log = Signal(str)            # 日志消息

    def __init__(self, dataset_id: int, params: dict,
                 pretrained: str = "yolov8n.pt",
                 experiment_id: int = None):
        super().__init__()
        self.dataset_id = dataset_id
        self.params = params
        self.pretrained = pretrained
        self.experiment_id = experiment_id

    def run(self):
        try:
            self.log.emit("正在准备训练数据...")

            model = TrainingEngine.start_training(
                dataset_id=self.dataset_id,
                params=self.params,
                progress_callback=lambda info: self.progress.emit(info),
                pretrained=self.pretrained,
                experiment_id=self.experiment_id,
            )

            self.log.emit("训练完成，模型已自动注册")
            self.finished.emit(model)

        except Exception as e:
            import traceback
            tb = traceback.format_exc()
            self.log.emit(f"训练失败: {e}")
            self.error.emit(tb)
