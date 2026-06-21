"""
标注工具栏 — 形状切换 + Undo/Redo
"""
from PySide6.QtWidgets import (
    QWidget, QHBoxLayout, QPushButton, QButtonGroup, QLabel
)
from PySide6.QtCore import Signal
from PySide6.QtGui import QFont

SHAPE_TOOLS = [
    ("rectangle", "▭ 矩形", "R", "拖拽画矩形框"),
    ("polygon", "⬠ 多边形", "P", "单击加点, 双击闭合"),
    ("circle", "○ 圆形", "C", "拖拽画圆"),
    ("line", "╱ 线条", "L", "两点连线"),
    ("point", "● 关键点", "K", "单击标记关键点"),
]


class AnnotationToolbar(QWidget):
    """形状选择工具栏"""
    shape_mode_changed = Signal(str)  # rectangle/polygon/circle/line/point
    undo_requested = Signal()
    redo_requested = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._buttons = {}
        self.setup_ui()

    def setup_ui(self):
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(4)

        layout.addWidget(QLabel("形状:"))
        self._btn_group = QButtonGroup(self)
        self._btn_group.setExclusive(True)

        for key, label, shortcut, tip in SHAPE_TOOLS:
            btn = QPushButton(f"{label} ({shortcut})")
            btn.setCheckable(True)
            btn.setToolTip(tip)
            btn.setFont(QFont("Microsoft YaHei", 10))
            btn.setStyleSheet("""
                QPushButton {
                    background: #1a1a2e; color: #888; border: 1px solid #333;
                    border-radius: 4px; padding: 6px 10px;
                }
                QPushButton:checked {
                    background: #e94560; color: white; border-color: #e94560;
                    font-weight: bold;
                }
                QPushButton:hover:!checked {
                    background: #16213e; color: #ccc;
                }
            """)
            self._btn_group.addButton(btn, SHAPE_TOOLS.index((key, label, shortcut, tip)))
            layout.addWidget(btn)
            self._buttons[key] = btn

        # 默认选中矩形
        self._buttons["rectangle"].setChecked(True)

        self._btn_group.buttonClicked.connect(self._on_button_clicked)

        # Undo/Redo
        layout.addWidget(QLabel("  "))
        btn_undo = QPushButton("↩ 撤销")
        btn_undo.clicked.connect(lambda: self.undo_requested.emit())
        btn_undo.setStyleSheet("background:#333; color:#ccc; padding:6px 10px; border-radius:4px;")
        layout.addWidget(btn_undo)

        btn_redo = QPushButton("↪ 重做")
        btn_redo.clicked.connect(lambda: self.redo_requested.emit())
        btn_redo.setStyleSheet("background:#333; color:#ccc; padding:6px 10px; border-radius:4px;")
        layout.addWidget(btn_redo)

        layout.addStretch()

    def _on_button_clicked(self, btn):
        idx = self._btn_group.id(btn)
        key = SHAPE_TOOLS[idx][0]
        self.shape_mode_changed.emit(key)

    def set_mode(self, shape_type: str):
        """外部设置模式"""
        if shape_type in self._buttons:
            self._buttons[shape_type].setChecked(True)
