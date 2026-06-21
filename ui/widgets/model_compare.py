"""
模型对比面板
"""
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QTableWidget,
    QTableWidgetItem, QPushButton, QComboBox
)
from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QFont

from engines.model_manager import ModelManager


class ModelCompare(QWidget):
    """模型指标对比"""
    compare_requested = Signal(list)  # 选中对比的 model_ids

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setup_ui()

    def setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(8)

        header = QHBoxLayout()
        title = QLabel("📊 模型对比")
        title.setFont(QFont("Microsoft YaHei", 12, QFont.Bold))
        header.addWidget(title)
        header.addStretch()

        self.btn_compare = QPushButton("添加模型对比")
        self.btn_compare.clicked.connect(self._select_models)
        self.btn_compare.setStyleSheet(self._btn_style("#4CAF50"))
        header.addWidget(self.btn_compare)
        layout.addLayout(header)

        self.compare_table = QTableWidget()
        self.compare_table.setColumnCount(6)
        self.compare_table.setHorizontalHeaderLabels(
            ["模型名称", "类型", "mAP50", "mAP50-95", "best_mAP50", "类别数"]
        )
        self.compare_table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.compare_table.setStyleSheet("""
            QTableWidget {
                background: #1a1a2e; border: 1px solid #333;
                gridline-color: #333; color: #ccc;
            }
            QHeaderView::section {
                background: #16213e; color: #888; padding: 4px;
            }
        """)
        self.compare_table.horizontalHeader().setStretchLastSection(True)
        layout.addWidget(self.compare_table)

        self.btn_clear = QPushButton("清空对比")
        self.btn_clear.clicked.connect(lambda: self.compare_table.setRowCount(0))
        self.btn_clear.setStyleSheet(self._btn_style("#f44336"))
        layout.addWidget(self.btn_clear)

    def add_models(self, model_ids: list):
        """添加模型到对比表"""
        results = ModelManager.compare_models(model_ids)
        for r in results:
            row = self.compare_table.rowCount()
            self.compare_table.insertRow(row)
            m = r["metrics"]
            self.compare_table.setItem(row, 0, QTableWidgetItem(r["name"]))
            self.compare_table.setItem(row, 1, QTableWidgetItem(r["model_type"]))
            self.compare_table.setItem(row, 2, QTableWidgetItem(f"{m.get('mAP50', 'N/A')}"))
            self.compare_table.setItem(row, 3, QTableWidgetItem(f"{m.get('mAP50_95', 'N/A')}"))
            self.compare_table.setItem(row, 4, QTableWidgetItem(f"{m.get('best_mAP50', 'N/A')}"))
            self.compare_table.setItem(row, 5, QTableWidgetItem(str(r["class_count"])))

    def _select_models(self):
        models = ModelManager.get_all_models()
        if not models:
            return
        ids = [m.id for m in models if m is not None]
        self.add_models(ids)

    def _btn_style(self, color):
        return f"""
            QPushButton {{
                background-color: {color}; color: white; border: none;
                border-radius: 4px; padding: 6px 14px; font-size: 12px;
            }}
            QPushButton:hover {{ opacity: 0.85; }}
        """
