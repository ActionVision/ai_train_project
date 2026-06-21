"""
新建数据集对话框
"""
from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit,
    QTextEdit, QComboBox, QPushButton, QFormLayout, QMessageBox
)
from PySide6.QtCore import Qt
from engines.data_manager import DataManager


class NewDatasetDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("新建数据集")
        self.setFixedSize(450, 350)
        self._dataset = None
        self.setup_ui()

    def setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setSpacing(15)

        title = QLabel("📁 新建数据集")
        title.setStyleSheet("font-size: 16px; font-weight: bold; color: #e94560;")
        layout.addWidget(title)

        form = QFormLayout()
        form.setSpacing(10)

        input_style = """
            QLineEdit, QTextEdit, QComboBox {
                background-color: #16213e; color: white;
                border: 1px solid #333; border-radius: 4px; padding: 6px;
            }
        """

        self.edit_name = QLineEdit()
        self.edit_name.setPlaceholderText("数据集名称（必填）")
        self.edit_name.setStyleSheet(input_style)
        form.addRow("名称:", self.edit_name)

        self.edit_desc = QTextEdit()
        self.edit_desc.setMaximumHeight(80)
        self.edit_desc.setPlaceholderText("数据集描述（可选）")
        self.edit_desc.setStyleSheet(input_style)
        form.addRow("描述:", self.edit_desc)

        self.combo_format = QComboBox()
        self.combo_format.addItems(["YOLO", "COCO", "VOC", "CUSTOM"])
        self.combo_format.setStyleSheet(input_style)
        form.addRow("标注格式:", self.combo_format)

        layout.addLayout(form)
        layout.addStretch()

        # 按钮
        btn_layout = QHBoxLayout()
        btn_layout.addStretch()

        btn_cancel = QPushButton("取消")
        btn_cancel.clicked.connect(self.reject)
        btn_cancel.setStyleSheet("""
            QPushButton { background: #333; color: white; padding: 8px 20px;
            border-radius: 6px; font-size: 13px; }
            QPushButton:hover { background: #444; }
        """)
        btn_layout.addWidget(btn_cancel)

        btn_ok = QPushButton("创建")
        btn_ok.clicked.connect(self._on_create)
        btn_ok.setStyleSheet("""
            QPushButton { background: #e94560; color: white; padding: 8px 20px;
            border-radius: 6px; font-size: 13px; font-weight: bold; }
            QPushButton:hover { background: #c73e54; }
        """)
        btn_layout.addWidget(btn_ok)

        layout.addLayout(btn_layout)

    def _on_create(self):
        name = self.edit_name.text().strip()
        if not name:
            QMessageBox.warning(self, "提示", "请输入数据集名称")
            return

        try:
            self._dataset = DataManager.create_dataset(
                name=name,
                description=self.edit_desc.toPlainText().strip(),
                format=self.combo_format.currentText(),
            )
            self.accept()
        except Exception as e:
            QMessageBox.critical(self, "创建失败", str(e))

    def get_dataset(self):
        return self._dataset
