"""
YOLO 训练页面 — 参数配置 + 进度监控 + 指标图表
"""
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QSplitter, QComboBox, QMessageBox, QFrame
)
from PySide6.QtCore import Qt
from PySide6.QtGui import QFont

from engines.data_manager import DataManager
from engines.training_engine import TrainingEngine
from workers.train_worker import TrainWorker
from ui.widgets.training_config import TrainingConfigPanel
from ui.widgets.training_monitor import TrainingMonitor
from ui.widgets.metrics_chart import MetricsChart


class TrainingPage(QWidget):
    """YOLO 训练页面"""

    def __init__(self, main_window=None, parent=None):
        super().__init__(parent)
        self._main_window = main_window
        self._current_dataset_id = None
        self._worker: TrainWorker = None
        self.setup_ui()

    def setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(15, 15, 15, 15)
        layout.setSpacing(8)

        # ---- 顶部 ----
        header = QHBoxLayout()
        title = QLabel("🚀  YOLO 训练")
        title.setFont(QFont("Microsoft YaHei", 18, QFont.Bold))
        title.setStyleSheet("color: #e94560;")
        header.addWidget(title)

        header.addWidget(QLabel("数据集:"))
        self.combo_dataset = QComboBox()
        self.combo_dataset.setMinimumWidth(280)
        self.combo_dataset.setStyleSheet("""
            QComboBox { background: #16213e; color: white; border: 1px solid #333;
                padding: 6px 10px; border-radius: 4px; font-size: 13px; }
            QComboBox:hover { border-color: #e94560; }
            QComboBox QAbstractItemView { background: #1a1a2e; color: white;
                selection-background-color: #e94560; border: 1px solid #333; }
            QComboBox QAbstractItemView::item { padding: 6px 10px; }
        """)
        self.combo_dataset.currentIndexChanged.connect(self._on_dataset_changed)
        header.addWidget(self.combo_dataset)
        header.addStretch()

        self.btn_history = QPushButton("📋 历史实验")
        self.btn_history.clicked.connect(self._show_history)
        self.btn_history.setStyleSheet(self._btn_style("#607D8B"))
        header.addWidget(self.btn_history)

        layout.addLayout(header)

        # ---- 主区域 ----
        splitter = QSplitter(Qt.Horizontal)

        # 左侧：参数配置
        left_frame = QFrame()
        left_frame.setStyleSheet("background-color: #1a1a2e; border-radius: 8px; padding: 5px;")
        left_layout = QVBoxLayout(left_frame)
        self.config_panel = TrainingConfigPanel()
        self.config_panel.start_requested.connect(self._on_start_training)
        left_layout.addWidget(self.config_panel)
        left_frame.setMinimumWidth(280)
        splitter.addWidget(left_frame)

        # 右侧：监控 + 图表
        right_frame = QFrame()
        right_frame.setStyleSheet("background-color: #16213e; border-radius: 8px; padding: 5px;")
        right_layout = QVBoxLayout(right_frame)

        self.chart = MetricsChart()
        right_layout.addWidget(self.chart, 4)

        self.monitor = TrainingMonitor()
        self.monitor.stop_requested.connect(self._on_stop_training)
        right_layout.addWidget(self.monitor, 3)

        splitter.addWidget(right_frame)
        splitter.setSizes([280, 850])
        layout.addWidget(splitter)

        # 初始刷新 + 页面可见时刷新
        self._refresh_dataset_combo()

    def showEvent(self, event):
        super().showEvent(event)
        self._refresh_dataset_combo()

    # ===== 数据集 =====

    def _refresh_dataset_combo(self):
        self.combo_dataset.blockSignals(True)
        self.combo_dataset.clear()
        self.combo_dataset.addItem("— 选择数据集 —", None)
        for ds in DataManager.get_all_datasets():
            self.combo_dataset.addItem(f"{ds.name} [{ds.format}] {ds.image_count}张", ds.id)
        self.combo_dataset.blockSignals(False)

    def _on_dataset_changed(self, idx: int):
        ds_id = self.combo_dataset.currentData()
        self._current_dataset_id = ds_id

    # ===== 训练控制 =====

    def _on_start_training(self, params: dict):
        """启动训练"""
        if self._current_dataset_id is None:
            QMessageBox.warning(self, "提示", "请先选择一个数据集")
            return

        # 确认数据集有标注
        stats = DataManager.get_stats(self._current_dataset_id)
        if stats["annotation_count"] == 0:
            QMessageBox.warning(self, "提示", "该数据集没有任何标注，请先进行标注")
            return

        if stats["class_count"] == 0:
            QMessageBox.warning(self, "提示", "该数据集没有标签类别")
            return

        # 创建实验
        exp = TrainingEngine.create_experiment(self._current_dataset_id, params)

        # 准备 UI
        self.chart.clear()
        self.monitor.clear()
        self.monitor.set_running(True)
        self.config_panel.set_enabled(False)
        self.monitor.append_log(f"实验 ID: {exp.id} | 参数: {params}")

        # 启动训练线程
        self._worker = TrainWorker(
            dataset_id=self._current_dataset_id,
            params=params,
            pretrained=self.config_panel.get_pretrained(),
            experiment_id=exp.id,
        )
        self._worker.progress.connect(self._on_epoch)
        self._worker.log.connect(self._on_log)
        self._worker.finished.connect(self._on_finished)
        self._worker.error.connect(self._on_error)
        self._worker.start()

    def _on_epoch(self, info: dict):
        self.monitor.on_epoch_update(info)
        self.chart.add_epoch(info)

    def _on_log(self, msg: str):
        self.monitor.append_log(msg)
        if self._main_window:
            self._main_window.set_status(msg)

    def _on_finished(self, model):
        self.monitor.set_running(False)
        self.monitor.append_log(f"✅ 训练完成！模型 ID: {model.id}")
        self.config_panel.set_enabled(True)
        QMessageBox.information(self, "训练完成",
                                f"模型训练完成！\n\n"
                                f"模型名称: {model.name}\n"
                                f"类别数: {model.num_classes}\n"
                                f"mAP50: {model.get_metrics().get('mAP50', 'N/A')}\n\n"
                                f"已自动注册到模型管理")

    def _on_error(self, tb: str):
        self.monitor.set_running(False)
        self.monitor.append_log(f"❌ 训练失败\n{tb}")
        self.config_panel.set_enabled(True)
        QMessageBox.critical(self, "训练失败", tb[-500:])

    def _on_stop_training(self):
        if self._worker and self._worker.isRunning():
            # ultralytics 不直接支持中断，终止线程
            self._worker.terminate()
            self._worker.wait(2000)
            self.monitor.set_running(False)
            self.monitor.append_log("⚠️ 训练已手动停止")
            self.config_panel.set_enabled(True)

    def _show_history(self):
        """显示历史实验"""
        from db_manager import DBManager
        from models.registry import Experiment
        experiments = DBManager.get_all(Experiment, order_by=Experiment.id.desc())
        msg = "📋 历史实验 (最近 20 条):\n\n"
        for exp in experiments[:20]:
            conf = exp.get_config()
            msg += (f"  #{exp.id} {exp.name} [{exp.status}]\n"
                    f"     epochs={conf.get('epochs','?')} batch={conf.get('batch','?')}\n"
                    f"     {exp.created_at.strftime('%m-%d %H:%M') if exp.created_at else ''}\n\n")
        QMessageBox.information(self, "历史实验", msg)

    def _btn_style(self, color):
        return f"""
            QPushButton {{
                background-color: {color}; color: white; border: none;
                border-radius: 6px; padding: 8px 16px; font-size: 13px;
            }}
            QPushButton:hover {{ opacity: 0.85; }}
        """
