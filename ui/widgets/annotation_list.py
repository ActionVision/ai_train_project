"""
标注列表面板 — 显示当前图像所有标注 (LabelMe 风格)
"""
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QListWidget,
    QListWidgetItem, QPushButton
)
from PySide6.QtCore import Signal, Qt
from PySide6.QtGui import QFont, QColor, QPixmap, QPainter, QBrush

SHAPE_ICONS = {
    "rectangle": "▭", "polygon": "⬠", "circle": "○",
    "line": "╱", "point": "●",
}


def _make_icon(color: str, shape_type: str) -> QPixmap:
    pix = QPixmap(18, 18)
    pix.fill(Qt.transparent)
    p = QPainter(pix)
    p.setBrush(QBrush(QColor(color)))
    p.setPen(Qt.NoPen)
    if shape_type == "circle":
        p.drawEllipse(2, 2, 14, 14)
    elif shape_type == "point":
        p.drawEllipse(5, 5, 8, 8)
    else:
        p.drawRect(2, 2, 14, 14)
    p.end()
    return pix


class AnnotationList(QWidget):
    """标注列表 (当前图像)"""
    item_clicked = Signal(int)         # shape index
    item_deleted = Signal(int)         # shape index
    item_class_changed = Signal(int, str)  # index, new_class

    def __init__(self, parent=None):
        super().__init__(parent)
        self._shapes_data = []  # [{class_name, shape_type, index}]
        self.setup_ui()

    def setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(6)

        title = QLabel("📋 标注列表")
        title.setFont(QFont("Microsoft YaHei", 12, QFont.Bold))
        title.setStyleSheet("color: #e0e0e0;")
        layout.addWidget(title)

        self.list_widget = QListWidget()
        self.list_widget.itemClicked.connect(self._on_item_clicked)
        self.list_widget.setStyleSheet("""
            QListWidget {
                background: #0d0d1a; border: 1px solid #444;
                border-radius: 4px; color: white; font-size: 12px;
                min-height: 120px;
            }
            QListWidget::item {
                padding: 6px 8px; border-radius: 2px; margin: 1px 2px;
            }
            QListWidget::item:selected {
                background-color: #e94560; color: white;
            }
            QListWidget::item:hover:!selected {
                background-color: #222244;
            }
        """)
        layout.addWidget(self.list_widget)

        # Delete button
        btn_layout = QHBoxLayout()
        self.btn_delete = QPushButton("✕ 删除选中标注")
        self.btn_delete.clicked.connect(self._delete_selected)
        self.btn_delete.setStyleSheet("""
            QPushButton {
                background: #f44336; color: white; padding: 5px 10px;
                border-radius: 4px; font-size: 11px;
            }
            QPushButton:hover { opacity: 0.85; }
        """)
        btn_layout.addWidget(self.btn_delete)
        btn_layout.addStretch()
        layout.addLayout(btn_layout)

    def set_shapes(self, shapes_data: list):
        """更新形状列表"""
        self._shapes_data = shapes_data
        self.list_widget.clear()
        for i, sd in enumerate(shapes_data):
            st = sd.get("shape_type", "rectangle")
            cls = sd.get("class_name", "")
            icon_sym = SHAPE_ICONS.get(st, "▭")
            item = QListWidgetItem(f"{icon_sym}  {cls}")
            item.setIcon(_make_icon(sd.get("color", "#00FF00"), st))
            item.setData(Qt.UserRole, i)
            item.setFont(QFont("Microsoft YaHei", 11))
            self.list_widget.addItem(item)

    def _on_item_clicked(self, item: QListWidgetItem):
        idx = item.data(Qt.UserRole)
        if idx is not None:
            self.item_clicked.emit(idx)

    def _delete_selected(self):
        item = self.list_widget.currentItem()
        if item:
            idx = item.data(Qt.UserRole)
            if idx is not None:
                self.item_deleted.emit(idx)
