"""
离线预测页面 — 单图/批量/视频推理
"""
import json
from pathlib import Path

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QComboBox, QDoubleSpinBox, QFileDialog, QMessageBox,
    QProgressBar, QFrame, QGroupBox
)
from PySide6.QtCore import Qt
from PySide6.QtGui import QFont

from engines.model_manager import ModelManager
from engines.inference_engine import InferenceEngine
from workers.inference_worker import InferenceWorker
from ui.widgets.result_viewer import ResultViewer


class InferencePage(QWidget):
    """离线预测页面"""

    def __init__(self, main_window=None, parent=None):
        super().__init__(parent)
        self._main_window = main_window
        self._worker = None
        self._current_model_path = None
        self.setup_ui()

    def setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(15, 15, 15, 15)
        layout.setSpacing(10)

        # 标题
        title = QLabel("🔮  离线预测")
        title.setFont(QFont("Microsoft YaHei", 18, QFont.Bold))
        title.setStyleSheet("color: #e94560;")
        layout.addWidget(title)

        # 控制面板
        ctrl = QGroupBox("推理配置")
        ctrl.setStyleSheet("QGroupBox { color: #e94560; font-weight: bold; padding-top: 15px; }")
        ctrl_layout = QVBoxLayout(ctrl)
        ctrl_layout.setSpacing(8)

        # 模型选择
        row1 = QHBoxLayout()
        row1.addWidget(QLabel("选择模型:"))
        self.combo_model = QComboBox()
        self.combo_model.setMinimumWidth(300)
        self.combo_model.setStyleSheet("""
            QComboBox { background: #16213e; color: white; border: 1px solid #333;
                padding: 6px 10px; border-radius: 4px; font-size: 13px; }
            QComboBox:hover { border-color: #e94560; }
            QComboBox QAbstractItemView { background: #1a1a2e; color: white;
                selection-background-color: #e94560; border: 1px solid #333; }
            QComboBox QAbstractItemView::item { padding: 6px 10px; }
        """)
        row1.addWidget(self.combo_model)

        self.btn_refresh_models = QPushButton("刷新")
        self.btn_refresh_models.clicked.connect(self._refresh_models)
        self.btn_refresh_models.setStyleSheet(self._btn_small("#607D8B"))
        row1.addWidget(self.btn_refresh_models)
        row1.addStretch()
        ctrl_layout.addLayout(row1)

        # 参数
        row2 = QHBoxLayout()
        row2.addWidget(QLabel("置信度:"))
        self.spin_conf = QDoubleSpinBox()
        self.spin_conf.setRange(0.01, 1.0); self.spin_conf.setValue(0.25)
        self.spin_conf.setSingleStep(0.05)
        self.spin_conf.setStyleSheet("background: #16213e; color: white; padding: 4px;")
        row2.addWidget(self.spin_conf)

        row2.addWidget(QLabel("IoU:"))
        self.spin_iou = QDoubleSpinBox()
        self.spin_iou.setRange(0.01, 1.0); self.spin_iou.setValue(0.45)
        self.spin_iou.setSingleStep(0.05)
        self.spin_iou.setStyleSheet("background: #16213e; color: white; padding: 4px;")
        row2.addWidget(self.spin_iou)
        row2.addStretch()
        ctrl_layout.addLayout(row2)

        # 按钮
        row3 = QHBoxLayout()
        self.btn_single = QPushButton("🖼️  单图推理")
        self.btn_single.clicked.connect(self._predict_single)
        self.btn_single.setStyleSheet(self._btn_style("#4CAF50"))

        self.btn_batch = QPushButton("📁  批量推理")
        self.btn_batch.clicked.connect(self._predict_folder)
        self.btn_batch.setStyleSheet(self._btn_style("#2196F3"))

        self.btn_video = QPushButton("🎬  视频推理")
        self.btn_video.clicked.connect(self._predict_video)
        self.btn_video.setStyleSheet(self._btn_style("#FF9800"))

        row3.addWidget(self.btn_single)
        row3.addWidget(self.btn_batch)
        row3.addWidget(self.btn_video)
        row3.addStretch()
        ctrl_layout.addLayout(row3)

        layout.addWidget(ctrl)

        # 进度条
        self.progress_bar = QProgressBar()
        self.progress_bar.setVisible(False)
        self.progress_bar.setMaximumHeight(6)
        self.progress_bar.setStyleSheet(
            "QProgressBar { border: none; background: #333; }"
            "QProgressBar::chunk { background: #e94560; }"
        )
        layout.addWidget(self.progress_bar)

        # 结果查看器
        self.result_viewer = ResultViewer()
        self.result_viewer.export_requested.connect(self._export_result)
        layout.addWidget(self.result_viewer)

        # 初始
        self._refresh_models()

    def showEvent(self, event):
        super().showEvent(event)
        self._refresh_models()

    # ===== 模型管理 =====

    def _refresh_models(self):
        self.combo_model.clear()
        self.combo_model.addItem("— 选择模型 —", None)
        for m in ModelManager.get_all_models():
            if m:
                status = "🟢" if m.status == "trained" else "⚪"
                self.combo_model.addItem(f"{status} {m.name} [{m.model_type}]", m.id)

    def _get_selected_model_path(self) -> str:
        """获取选中模型的路径"""
        model_id = self.combo_model.currentData()
        if model_id is None:
            return None
        model = ModelManager.get_model(model_id)
        return model.file_path if model else None

    # ===== 推理 =====

    def _predict_single(self):
        model_path = self._get_selected_model_path()
        if not model_path:
            QMessageBox.warning(self, "提示", "请先选择模型")
            return

        path, _ = QFileDialog.getOpenFileName(
            self, "选择图片", "", "图像 (*.jpg *.jpeg *.png *.bmp)"
        )
        if not path:
            return

        self._run_inference("image", path, model_path)

    def _predict_folder(self):
        model_path = self._get_selected_model_path()
        if not model_path:
            QMessageBox.warning(self, "提示", "请先选择模型")
            return

        path = QFileDialog.getExistingDirectory(self, "选择图片文件夹")
        if not path:
            return

        self._run_inference("folder", path, model_path)

    def _predict_video(self):
        model_path = self._get_selected_model_path()
        if not model_path:
            QMessageBox.warning(self, "提示", "请先选择模型")
            return

        path, _ = QFileDialog.getOpenFileName(
            self, "选择视频", "", "视频 (*.mp4 *.avi *.mov *.mkv)"
        )
        if not path:
            return

        self._run_inference("video", path, model_path,
                            output_path=str(Path(path).parent / f"output_{Path(path).name}"))

    def _run_inference(self, task_type: str, source_path: str,
                       model_path: str, output_path: str = None):
        """启动后台推理"""
        self._worker = InferenceWorker(
            task_type=task_type,
            source_path=source_path,
            model_path=model_path,
            output_path=output_path,
            conf=self.spin_conf.value(),
            iou=self.spin_iou.value(),
        )
        self._worker.progress.connect(self._on_progress)
        self._worker.result_ready.connect(self._on_result)
        self._worker.log.connect(self._on_log)
        self._worker.finished.connect(self._on_finished)
        self._worker.error.connect(self._on_error)

        self.progress_bar.setVisible(True)
        self.progress_bar.setRange(0, 100)
        self.btn_single.setEnabled(False)
        self.btn_batch.setEnabled(False)
        self.btn_video.setEnabled(False)

        self._worker.start()

    def _on_progress(self, current: int, total: int):
        self.progress_bar.setRange(0, total)
        self.progress_bar.setValue(current)

    def _on_result(self, path: str, result: dict):
        self.result_viewer.show_result(result)

    def _on_log(self, msg: str):
        if self._main_window:
            self._main_window.set_status(msg)

    def _on_finished(self, count: int):
        self.progress_bar.setVisible(False)
        self.btn_single.setEnabled(True)
        self.btn_batch.setEnabled(True)
        self.btn_video.setEnabled(True)
        if self._main_window:
            self._main_window.set_status(f"推理完成，共 {count} 项")

    def _on_error(self, msg: str):
        self.progress_bar.setVisible(False)
        self.btn_single.setEnabled(True)
        self.btn_batch.setEnabled(True)
        self.btn_video.setEnabled(True)
        QMessageBox.critical(self, "推理失败", msg[-600:])

    def _export_result(self, result: dict):
        path, _ = QFileDialog.getSaveFileName(self, "导出结果", "result.json", "JSON (*.json)")
        if path:
            export_data = {
                "image_path": result.get("image_path", ""),
                "count": result.get("count", 0),
                "boxes": [
                    {"class": b[5], "confidence": b[4],
                     "x1": b[0], "y1": b[1], "x2": b[2], "y2": b[3]}
                    for b in result.get("boxes", [])
                ]
            }
            with open(path, "w", encoding="utf-8") as f:
                json.dump(export_data, f, ensure_ascii=False, indent=2)
            QMessageBox.information(self, "导出成功", f"已保存到\n{path}")

    def _btn_style(self, color):
        return f"""
            QPushButton {{
                background-color: {color}; color: white; border: none;
                border-radius: 6px; padding: 10px 18px; font-size: 13px; font-weight: bold;
            }}
            QPushButton:hover {{ opacity: 0.85; }}
            QPushButton:disabled {{ background-color: #444; color: #777; }}
        """

    def _btn_small(self, color):
        return f"""
            QPushButton {{
                background-color: {color}; color: white; border: none;
                border-radius: 4px; padding: 5px 10px; font-size: 11px;
            }}
        """
