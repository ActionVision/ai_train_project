"""
版本历史控件
"""
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QLabel, QListWidget, QListWidgetItem,
    QPushButton, QHBoxLayout, QMessageBox
)
from PySide6.QtCore import Qt
from PySide6.QtGui import QFont
from engines.data_manager import DataManager
from models.dataset import DatasetVersion


class VersionHistory(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.dataset_id = None
        self.setup_ui()

    def setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)

        header = QHBoxLayout()
        title = QLabel("📋 版本历史")
        title.setFont(QFont("Microsoft YaHei", 12, QFont.Bold))
        header.addWidget(title)
        header.addStretch()

        self.btn_save = QPushButton("保存当前版本")
        self.btn_save.clicked.connect(self._save_version)
        self.btn_save.setStyleSheet(
            "background: #4CAF50; color: white; padding: 5px 12px;"
            "border-radius: 4px; font-size: 12px;"
        )
        header.addWidget(self.btn_save)
        layout.addLayout(header)

        self.version_list = QListWidget()
        self.version_list.setStyleSheet("""
            QListWidget {
                background: transparent; border: 1px solid #333;
                border-radius: 4px; color: #ccc;
            }
            QListWidget::item { padding: 8px; }
            QListWidget::item:selected { background-color: #e94560; }
        """)
        layout.addWidget(self.version_list)

        btn_layout = QHBoxLayout()
        self.btn_restore = QPushButton("回滚到此版本")
        self.btn_restore.clicked.connect(self._restore_version)
        self.btn_restore.setStyleSheet(
            "background: #FF9800; color: white; padding: 5px 12px;"
            "border-radius: 4px; font-size: 12px;"
        )
        btn_layout.addWidget(self.btn_restore)
        btn_layout.addStretch()
        layout.addLayout(btn_layout)

    def load_dataset(self, dataset_id: int):
        self.dataset_id = dataset_id
        self._refresh()

    def _refresh(self):
        self.version_list.clear()
        if self.dataset_id is None:
            return

        versions = DataManager.get_versions(self.dataset_id)
        for ver in sorted(versions, key=lambda v: v.id, reverse=True):
            text = f"{ver.version_tag} — {ver.created_at.strftime('%Y-%m-%d %H:%M')}"
            if ver.change_summary:
                text += f"\n  {ver.change_summary}"
            item = QListWidgetItem(text)
            item.setData(Qt.UserRole, ver.id)
            self.version_list.addItem(item)

    def _save_version(self):
        if self.dataset_id is None:
            return
        from PySide6.QtWidgets import QInputDialog
        tag, ok = QInputDialog.getText(self, "保存版本", "版本标签:")
        if ok and tag.strip():
            DataManager.save_version(self.dataset_id, tag.strip())
            self._refresh()

    def _restore_version(self):
        current = self.version_list.currentItem()
        if not current:
            QMessageBox.information(self, "提示", "请先选择一个版本")
            return
        ver_id = current.data(Qt.UserRole)
        reply = QMessageBox.question(
            self, "确认回滚",
            "回滚会覆盖当前标注数据，是否继续？\n（当前版本会自动保存）",
            QMessageBox.Yes | QMessageBox.No
        )
        if reply == QMessageBox.Yes:
            DataManager.restore_version(self.dataset_id, ver_id)
            self._refresh()
