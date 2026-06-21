"""
总览仪表盘 — 实时统计 + 快速入口
"""
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QFrame,
    QGridLayout, QPushButton
)
from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QFont

from db_manager import DBManager
from models.dataset import Dataset, Image, Annotation
from models.registry import Model, Experiment, InferenceTask


class DashboardPage(QWidget):
    """总览仪表盘"""
    navigate_to = Signal(str)  # 快速导航信号

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setup_ui()

    def setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(30, 30, 30, 30)
        layout.setSpacing(20)

        # 标题
        title = QLabel("📊 总览仪表盘")
        title.setFont(QFont("Microsoft YaHei", 22, QFont.Bold))
        title.setStyleSheet("color: #e94560;")
        layout.addWidget(title)

        subtitle = QLabel("YOLO 一站式 AI 平台 — 数据·标注·训练·预测·管理")
        subtitle.setStyleSheet("color: #888; font-size: 13px; margin-bottom: 10px;")
        layout.addWidget(subtitle)

        # 统计卡片
        cards = QGridLayout()
        cards.setSpacing(15)

        card_info = [
            ("📁", "数据集", "datasets", "#4CAF50", "管理训练数据集"),
            ("🏷️", "已标注图像", "labeled", "#FF9800", "含标注的图像"),
            ("📦", "模型", "models", "#2196F3", "已注册的模型"),
            ("🚀", "训练实验", "experiments", "#e94560", "训练任务记录"),
            ("🔮", "推理任务", "inferences", "#9C27B0", "推理预测记录"),
            ("📝", "标注总数", "annotations", "#00BCD4", "所有标注框数量"),
        ]

        self.card_widgets = {}
        for i, (icon, name, key, color, desc) in enumerate(card_info):
            card = self._make_card(icon, name, "0", color, desc)
            cards.addWidget(card, i // 3, i % 3)
            self.card_widgets[key] = card

        layout.addLayout(cards)

        # 快速入口
        quick_title = QLabel("🚀 快速入口")
        quick_title.setFont(QFont("Microsoft YaHei", 14, QFont.Bold))
        quick_title.setStyleSheet("color: #e0e0e0; margin-top: 10px;")
        layout.addWidget(quick_title)

        quick_layout = QHBoxLayout()
        quick_layout.setSpacing(10)

        quick_items = [
            ("📁 数据管理", "dataset", "#4CAF50"),
            ("🏷️ 智能标注", "annotation", "#FF9800"),
            ("🚀 YOLO训练", "training", "#e94560"),
            ("🔮 离线预测", "inference", "#2196F3"),
            ("📦 模型管理", "model", "#9C27B0"),
        ]

        for text, page_key, color in quick_items:
            btn = QPushButton(text)
            btn.clicked.connect(lambda checked, k=page_key: self.navigate_to.emit(k))
            btn.setFont(QFont("Microsoft YaHei", 12, QFont.Bold))
            btn.setMinimumHeight(70)
            btn.setStyleSheet(f"""
                QPushButton {{
                    background-color: #1a1a2e; color: {color}; border: 2px solid {color};
                    border-radius: 10px; padding: 15px; font-size: 14px;
                }}
                QPushButton:hover {{
                    background-color: {color}; color: white;
                }}
            """)
            quick_layout.addWidget(btn)

        layout.addLayout(quick_layout)
        layout.addStretch()

    def _make_card(self, icon: str, name: str, value: str,
                   color: str, desc: str) -> QFrame:
        card = QFrame()
        card.setStyleSheet(f"""
            QFrame {{
                background-color: #1a1a2e; border-radius: 12px;
                padding: 18px; border-left: 4px solid {color};
            }}
        """)
        cl = QVBoxLayout(card)
        cl.setSpacing(5)

        header = QLabel(f"{icon}  {name}")
        header.setFont(QFont("Microsoft YaHei", 11))
        header.setStyleSheet(f"color: {color};")
        cl.addWidget(header)

        val = QLabel(value)
        val.setFont(QFont("Consolas", 32, QFont.Bold))
        val.setStyleSheet("color: white;")
        val.setObjectName(f"card_val_{name}")
        cl.addWidget(val)

        d = QLabel(desc)
        d.setStyleSheet("color: #666; font-size: 11px;")
        cl.addWidget(d)

        # 保存值标签引用
        self.__dict__[f"_val_{name}"] = val
        return card

    def refresh_stats(self, stats: dict = None):
        """刷新统计"""
        if stats is None:
            from engines.data_manager import DataManager
            try:
                stats = {
                    "datasets": DBManager.count(Dataset),
                    "labeled": DBManager.count(Image),
                    "models": DBManager.count(Model),
                    "experiments": DBManager.count(Experiment),
                    "inferences": DBManager.count(InferenceTask),
                    "annotations": DBManager.count(Annotation),
                }
            except Exception:
                stats = {}

        for key, val_label_name in [
            ("datasets", "_val_数据集"), ("labeled", "_val_已标注图像"),
            ("models", "_val_模型"), ("experiments", "_val_训练实验"),
            ("inferences", "_val_推理任务"), ("annotations", "_val_标注总数"),
        ]:
            label = getattr(self, val_label_name, None)
            if label:
                label.setText(str(stats.get(key, 0)))
