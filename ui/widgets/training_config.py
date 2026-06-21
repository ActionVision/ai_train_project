"""
训练参数配置面板
"""
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QFormLayout,
    QSpinBox, QDoubleSpinBox, QComboBox, QPushButton, QGroupBox
)
from PySide6.QtCore import Signal
from PySide6.QtGui import QFont


class TrainingConfigPanel(QWidget):
    """训练参数配置面板"""
    start_requested = Signal(dict)  # 发射参数 dict

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setup_ui()

    def setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(8)

        input_style = """
            QSpinBox, QDoubleSpinBox, QComboBox {
                background: #16213e; color: white;
                border: 1px solid #333; border-radius: 4px;
                padding: 5px 8px; min-width: 120px;
            }
        """

        # 基础参数
        basic = QGroupBox("基础参数")
        basic.setStyleSheet("QGroupBox { color: #e94560; font-weight: bold; padding-top: 15px; }")
        form = QFormLayout(basic)
        form.setSpacing(8)

        self.spin_epochs = QSpinBox(); self.spin_epochs.setRange(1, 2000); self.spin_epochs.setValue(100)
        self.spin_epochs.setStyleSheet(input_style)
        form.addRow("训练轮数:", self.spin_epochs)

        self.spin_batch = QSpinBox(); self.spin_batch.setRange(1, 256); self.spin_batch.setValue(16)
        self.spin_batch.setStyleSheet(input_style)
        form.addRow("批次大小:", self.spin_batch)

        self.spin_imgsz = QSpinBox(); self.spin_imgsz.setRange(320, 1920); self.spin_imgsz.setValue(640)
        self.spin_imgsz.setSingleStep(32); self.spin_imgsz.setStyleSheet(input_style)
        form.addRow("图像尺寸:", self.spin_imgsz)

        layout.addWidget(basic)

        # 高级参数
        advanced = QGroupBox("高级参数")
        advanced.setStyleSheet("QGroupBox { color: #e94560; font-weight: bold; padding-top: 15px; }")
        form2 = QFormLayout(advanced)
        form2.setSpacing(8)

        self.spin_lr = QDoubleSpinBox(); self.spin_lr.setRange(0.00001, 0.5)
        self.spin_lr.setValue(0.01); self.spin_lr.setDecimals(5)
        self.spin_lr.setSingleStep(0.001); self.spin_lr.setStyleSheet(input_style)
        form2.addRow("学习率:", self.spin_lr)

        self.combo_optimizer = QComboBox()
        self.combo_optimizer.addItems(["auto", "SGD", "Adam", "AdamW"])
        self.combo_optimizer.setStyleSheet(input_style)
        form2.addRow("优化器:", self.combo_optimizer)

        self.combo_device = QComboBox()
        self.combo_device.addItems(["auto", "cpu", "0"])
        self.combo_device.setStyleSheet(input_style)
        form2.addRow("设备:", self.combo_device)

        layout.addWidget(advanced)

        # 预训练模型
        pretrained_group = QGroupBox("预训练模型")
        pretrained_group.setStyleSheet("QGroupBox { color: #e94560; font-weight: bold; padding-top: 15px; }")
        pretrained_layout = QHBoxLayout(pretrained_group)

        self.combo_pretrained = QComboBox()
        self.combo_pretrained.addItems([
            "yolov8n.pt", "yolov8s.pt", "yolov8m.pt", "yolov8l.pt", "yolov8x.pt",
            "yolov11n.pt", "yolov11s.pt", "yolov11m.pt",
        ])
        self.combo_pretrained.setStyleSheet(input_style)
        self.combo_pretrained.setMinimumWidth(200)
        pretrained_layout.addWidget(QLabel("模型:"))
        pretrained_layout.addWidget(self.combo_pretrained)
        pretrained_layout.addStretch()

        layout.addWidget(pretrained_group)
        layout.addStretch()

        # 开始按钮
        self.btn_start = QPushButton("🚀  开始训练")
        self.btn_start.setFont(QFont("Microsoft YaHei", 13, QFont.Bold))
        self.btn_start.setStyleSheet("""
            QPushButton {
                background-color: #e94560; color: white; border: none;
                border-radius: 8px; padding: 12px; font-size: 14px;
            }
            QPushButton:hover { background-color: #c73e54; }
            QPushButton:disabled { background-color: #555; color: #888; }
        """)
        self.btn_start.clicked.connect(self._on_start)
        layout.addWidget(self.btn_start)

    def _on_start(self):
        params = {
            "epochs": self.spin_epochs.value(),
            "batch": self.spin_batch.value(),
            "imgsz": self.spin_imgsz.value(),
            "lr": self.spin_lr.value(),
            "optimizer": self.combo_optimizer.currentText(),
            "device": self.combo_device.currentText(),
        }
        self.start_requested.emit(params)

    def get_pretrained(self) -> str:
        return self.combo_pretrained.currentText()

    def set_enabled(self, enabled: bool):
        self.btn_start.setEnabled(enabled)
