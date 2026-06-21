"""
侧边导航栏
"""
from PySide6.QtWidgets import QWidget, QVBoxLayout, QListWidget, QListWidgetItem, QLabel
from PySide6.QtCore import Signal, Qt
from PySide6.QtGui import QFont, QIcon


NAV_ITEMS = [
    {"key": "dashboard", "label": "📊  总览仪表盘", "icon": ""},
    {"key": "dataset",   "label": "📁  数据管理",   "icon": ""},
    {"key": "annotation","label": "🏷️  智能标注",   "icon": ""},
    {"key": "training",  "label": "🚀  YOLO 训练",  "icon": ""},
    {"key": "inference", "label": "🔮  离线预测",   "icon": ""},
    {"key": "model",     "label": "📦  模型管理",   "icon": ""},
]


class Sidebar(QWidget):
    """侧边导航栏"""
    page_changed = Signal(str)  # 发射页面 key

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedWidth(200)
        self.setup_ui()

    def setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        # 标题
        title = QLabel("YOLO AI 平台")
        title.setAlignment(Qt.AlignCenter)
        title.setFont(QFont("Microsoft YaHei", 14, QFont.Bold))
        title.setStyleSheet("""
            QLabel {
                padding: 20px 10px;
                background-color: #1a1a2e;
                color: #e94560;
                border-bottom: 2px solid #16213e;
            }
        """)
        layout.addWidget(title)

        # 导航列表
        self.nav_list = QListWidget()
        self.nav_list.setFont(QFont("Microsoft YaHei", 10))
        self.nav_list.setSpacing(2)
        self.nav_list.currentRowChanged.connect(self._on_item_changed)
        self.nav_list.setStyleSheet("""
            QListWidget {
                background-color: #1a1a2e;
                color: #ccc;
                border: none;
                outline: none;
                padding: 10px 5px;
            }
            QListWidget::item {
                padding: 12px 15px;
                border-radius: 8px;
                margin: 2px 8px;
            }
            QListWidget::item:selected {
                background-color: #e94560;
                color: white;
                font-weight: bold;
            }
            QListWidget::item:hover:!selected {
                background-color: #16213e;
            }
        """)

        for item in NAV_ITEMS:
            list_item = QListWidgetItem(item["label"])
            list_item.setData(Qt.UserRole, item["key"])
            self.nav_list.addItem(list_item)

        layout.addWidget(self.nav_list)
        layout.addStretch()

        # 底部版本信息
        version_label = QLabel("v1.0.0")
        version_label.setAlignment(Qt.AlignCenter)
        version_label.setStyleSheet("color: #666; padding: 10px; font-size: 11px;")
        layout.addWidget(version_label)

    def _on_item_changed(self, row: int):
        if row >= 0:
            key = self.nav_list.item(row).data(Qt.UserRole)
            self.page_changed.emit(key)

    def select_key(self, key: str):
        """通过 key 选中导航项"""
        for i in range(self.nav_list.count()):
            item = self.nav_list.item(i)
            if item.data(Qt.UserRole) == key:
                self.nav_list.setCurrentRow(i)
                break
