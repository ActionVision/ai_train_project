"""
标签类别管理面板 — 高对比度列表 + 对话框确认
"""
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QListWidget, QListWidgetItem, QColorDialog,
    QMessageBox, QDialog, QFormLayout, QLineEdit
)
from PySide6.QtCore import Signal, Qt
from PySide6.QtGui import QFont, QPixmap, QColor, QPainter, QBrush
from engines.data_manager import DataManager
from db_manager import DBManager
from models.dataset import LabelClass


def _make_color_icon(color: str, size: int = 20) -> QPixmap:
    pix = QPixmap(size, size)
    pix.fill(QColor(color))
    return pix


class AddClassDialog(QDialog):
    """添加/编辑类别对话框"""
    def __init__(self, parent=None, name="", color="#00FF00"):
        super().__init__(parent)
        self.setWindowTitle("添加标签类别")
        self.setFixedSize(320, 200)
        self.setStyleSheet("background-color: #1a1a2e;")

        layout = QVBoxLayout(self)
        layout.setSpacing(15)

        title = QLabel("🏷️ 标签类别")
        title.setFont(QFont("Microsoft YaHei", 13, QFont.Bold))
        title.setStyleSheet("color: #e94560;")
        layout.addWidget(title)

        form = QFormLayout()
        form.setSpacing(10)

        self.edit_name = QLineEdit(name)
        self.edit_name.setPlaceholderText("例: person, car, dog")
        self.edit_name.setStyleSheet("""
            QLineEdit {
                background: #16213e; color: white; border: 1px solid #333;
                padding: 8px; border-radius: 4px; font-size: 14px;
            }
            QLineEdit:focus { border-color: #e94560; }
        """)
        form.addRow(QLabel("名称:"), self.edit_name)

        self.color_btn = QPushButton()
        self.color_btn.setFixedSize(36, 36)
        self.color_btn.setStyleSheet(f"""
            QPushButton {{
                background-color: {color}; border: 2px solid white;
                border-radius: 4px;
            }}
            QPushButton:hover {{ border-color: #e94560; }}
        """)
        self.color_btn.clicked.connect(self._pick_color)
        self._color = color
        form.addRow(QLabel("颜色:"), self.color_btn)

        layout.addLayout(form)
        layout.addStretch()

        btn_layout = QHBoxLayout()
        btn_layout.addStretch()
        cancel = QPushButton("取消")
        cancel.clicked.connect(self.reject)
        cancel.setStyleSheet("background: #333; color: white; padding: 8px 20px; border-radius: 6px;")
        btn_layout.addWidget(cancel)

        ok = QPushButton("确定")
        ok.clicked.connect(self._validate)
        ok.setStyleSheet("""
            QPushButton {
                background: #e94560; color: white; padding: 8px 25px;
                border-radius: 6px; font-weight: bold; font-size: 13px;
            }
            QPushButton:hover { background: #c73e54; }
        """)
        btn_layout.addWidget(ok)
        layout.addLayout(btn_layout)

    def _pick_color(self):
        c = QColorDialog.getColor(QColor(self._color), self, "选择颜色")
        if c.isValid():
            self._color = c.name()
            self.color_btn.setStyleSheet(f"""
                QPushButton {{
                    background-color: {self._color}; border: 2px solid white;
                    border-radius: 4px;
                }}
            """)

    def _validate(self):
        if not self.edit_name.text().strip():
            QMessageBox.warning(self, "提示", "请输入类别名称")
            return
        self.accept()

    def get_result(self):
        return self.edit_name.text().strip(), self._color


class LabelPanel(QWidget):
    """标签类别管理面板"""
    class_selected = Signal(str, str)
    classes_changed = Signal()
    auto_label_requested = Signal(float)
    export_requested = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.dataset_id = None
        self._classes = []
        self.setup_ui()

    def setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(10)

        # Header
        title = QLabel("🏷️ 标签类别")
        title.setFont(QFont("Microsoft YaHei", 13, QFont.Bold))
        title.setStyleSheet("color: #e0e0e0;")
        layout.addWidget(title)

        # Class list
        self.class_list = QListWidget()
        self.class_list.itemClicked.connect(self._on_class_clicked)
        self.class_list.setMinimumHeight(140)
        self.class_list.setStyleSheet("""
            QListWidget {
                background: #0d0d1a; border: 1px solid #444;
                border-radius: 4px; color: white; font-size: 13px;
            }
            QListWidget::item {
                padding: 10px 12px; border-radius: 4px; margin: 2px 4px;
                color: white; font-weight: bold;
            }
            QListWidget::item:selected {
                background-color: #e94560; color: white;
            }
            QListWidget::item:hover:!selected {
                background-color: #222244;
            }
        """)
        layout.addWidget(self.class_list)

        # Buttons
        btn_layout = QVBoxLayout()
        btn_layout.setSpacing(5)

        self.btn_add = QPushButton("＋ 添加类别")
        self.btn_add.clicked.connect(self._add_class)
        self.btn_add.setStyleSheet(self._btn_style("#4CAF50"))
        btn_layout.addWidget(self.btn_add)

        edit_row = QHBoxLayout()
        self.btn_rename = QPushButton("✎ 重命名")
        self.btn_rename.clicked.connect(self._rename_class)
        self.btn_rename.setStyleSheet(self._btn_style("#2196F3"))
        edit_row.addWidget(self.btn_rename)

        self.btn_color = QPushButton("🎨 颜色")
        self.btn_color.clicked.connect(self._change_color)
        self.btn_color.setStyleSheet(self._btn_style("#FF9800"))
        edit_row.addWidget(self.btn_color)
        btn_layout.addLayout(edit_row)

        self.btn_delete = QPushButton("✕ 删除类别")
        self.btn_delete.clicked.connect(self._delete_class)
        self.btn_delete.setStyleSheet(self._btn_style("#f44336"))
        btn_layout.addWidget(self.btn_delete)

        layout.addLayout(btn_layout)

        # Separator
        sep = QLabel("")
        sep.setMaximumHeight(1)
        sep.setStyleSheet("background-color: #333;")
        layout.addWidget(sep)

        # Auto-label section
        auto_title = QLabel("🤖 自动标注")
        auto_title.setFont(QFont("Microsoft YaHei", 12, QFont.Bold))
        auto_title.setStyleSheet("color: #e0e0e0;")
        layout.addWidget(auto_title)

        self.btn_auto_label = QPushButton("▶ 启动自动标注")
        self.btn_auto_label.clicked.connect(self._request_auto_label)
        self.btn_auto_label.setEnabled(False)
        self.btn_auto_label.setStyleSheet("""
            QPushButton {
                background-color: #e94560; color: white; border: none;
                border-radius: 6px; padding: 10px; font-size: 13px; font-weight: bold;
            }
            QPushButton:hover { background-color: #c73e54; }
            QPushButton:disabled { background-color: #444; color: #777; }
        """)
        layout.addWidget(self.btn_auto_label)

        self.btn_export = QPushButton("📤 导出 YOLO 标注")
        self.btn_export.clicked.connect(lambda: self.export_requested.emit())
        self.btn_export.setEnabled(False)
        self.btn_export.setStyleSheet(self._btn_style("#607D8B"))
        layout.addWidget(self.btn_export)

        layout.addStretch()

    # ---- Data ----

    def load_dataset(self, dataset_id: int):
        self.dataset_id = dataset_id
        self.refresh()

    def refresh(self):
        self.class_list.clear()
        if self.dataset_id is None:
            return

        self._classes = DataManager.get_label_classes(self.dataset_id)
        for cls in sorted(self._classes, key=lambda c: c.sort_order):
            item = QListWidgetItem(f"  ● {cls.name}")
            item.setIcon(_make_color_icon(cls.color))
            item.setData(Qt.UserRole, cls.id)
            item.setFont(QFont("Microsoft YaHei", 12, QFont.Bold))
            # Set text color from the class color for high contrast
            item.setForeground(QColor(cls.color))
            self.class_list.addItem(item)

        has = len(self._classes) > 0
        self.btn_auto_label.setEnabled(has)
        self.btn_export.setEnabled(has)

        if not self._classes:
            hint = QListWidgetItem("（请添加类别）")
            hint.setForeground(QColor("#666"))
            self.class_list.addItem(hint)

    def get_class_name_color(self, name: str) -> str:
        for cls in self._classes:
            if cls.name == name:
                return cls.color
        return "#00FF00"

    def get_all_colors(self) -> dict:
        return {cls.name: cls.color for cls in self._classes}

    # ---- Events ----

    def _on_class_clicked(self, item: QListWidgetItem):
        cls_id = item.data(Qt.UserRole)
        if cls_id is None:
            return
        for cls in self._classes:
            if cls.id == cls_id:
                self.class_selected.emit(cls.name, cls.color)
                return

    def _add_class(self):
        if self.dataset_id is None:
            return
        dlg = AddClassDialog(self)
        if dlg.exec():
            name, color = dlg.get_result()
            DataManager.add_label_class(self.dataset_id, name, color)
            self.refresh()
            self.classes_changed.emit()

    def _rename_class(self):
        item = self.class_list.currentItem()
        if not item or item.data(Qt.UserRole) is None:
            QMessageBox.information(self, "提示", "请先选择一个类别")
            return
        cls_id = item.data(Qt.UserRole)
        current = next((c for c in self._classes if c.id == cls_id), None)
        if not current:
            return

        dlg = AddClassDialog(self, name=current.name, color=current.color)
        dlg.setWindowTitle("编辑类别")
        if dlg.exec():
            name, color = dlg.get_result()
            DBManager.update(LabelClass, cls_id, name=name, color=color)
            self.refresh()
            self.classes_changed.emit()

    def _change_color(self):
        item = self.class_list.currentItem()
        if not item or item.data(Qt.UserRole) is None:
            QMessageBox.information(self, "提示", "请先选择一个类别")
            return
        cls_id = item.data(Qt.UserRole)
        c = QColorDialog.getColor(QColor("#00FF00"), self, "选择颜色")
        if c.isValid():
            DBManager.update(LabelClass, cls_id, color=c.name())
            self.refresh()
            self.classes_changed.emit()

    def _delete_class(self):
        item = self.class_list.currentItem()
        if not item or item.data(Qt.UserRole) is None:
            QMessageBox.information(self, "提示", "请先在列表中选中一个类别")
            return
        cls_id = item.data(Qt.UserRole)
        cls_name = ""
        for c in self._classes:
            if c.id == cls_id:
                cls_name = c.name
                break
        # Use standard QMessageBox.question with Yes/No (always shows buttons)
        reply = QMessageBox.question(
            self.window(), "确认删除",
            f"确定要删除类别「{cls_name}」吗？\n\n此操作不会删除已有的标注数据。",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No
        )
        if reply == QMessageBox.Yes:
            DataManager.delete_label_class(cls_id)
            self.refresh()
            self.classes_changed.emit()

    def _request_auto_label(self):
        from PySide6.QtWidgets import QInputDialog
        conf, ok = QInputDialog.getDouble(
            self, "自动标注", "置信度阈值 (0-1, 越高越严格):",
            0.25, 0.0, 1.0, 2
        )
        if ok:
            self.auto_label_requested.emit(conf)

    def _btn_style(self, color):
        return f"""
            QPushButton {{
                background-color: {color}; color: white; border: none;
                border-radius: 4px; padding: 7px 12px; font-size: 12px;
                font-weight: bold;
            }}
            QPushButton:hover {{ opacity: 0.85; }}
            QPushButton:disabled {{ background-color: #333; color: #666; }}
        """
