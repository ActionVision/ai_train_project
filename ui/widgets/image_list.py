"""
图像缩略图列表控件 — 支持分页和状态筛选
"""
from pathlib import Path
from PySide6.QtWidgets import (
    QWidget, QListWidget, QListWidgetItem, QVBoxLayout, QHBoxLayout,
    QLabel, QComboBox, QPushButton, QAbstractItemView
)
from PySide6.QtCore import Qt, Signal, QSize, QThread
from PySide6.QtGui import QIcon, QPixmap, QFont
from typing import List, Optional
from models.dataset import Image
from engines.data_manager import DataManager
from utils.image_utils import load_thumbnail
from utils.constants import AnnotationStatus


class ThumbnailLoader(QThread):
    """后台缩略图加载线程"""
    loaded = Signal(int, QPixmap)  # image_id, pixmap

    def __init__(self, images: List[Image], thumb_size: int = 120):
        super().__init__()
        self.images = images
        self.thumb_size = thumb_size
        self._cancelled = False

    def run(self):
        for img in self.images:
            if self._cancelled:
                break
            pix = load_thumbnail(img.file_path, self.thumb_size)
            if pix:
                self.loaded.emit(img.id, pix)

    def cancel(self):
        self._cancelled = True


class ImageList(QWidget):
    """图像缩略图列表"""
    image_selected = Signal(int)     # 选中图像 ID
    page_changed = Signal(int)       # 页码变化

    def __init__(self, parent=None, thumb_size: int = 120):
        super().__init__(parent)
        self.thumb_size = thumb_size
        self.dataset_id = None
        self.current_page = 1
        self.page_size = 50
        self.total_images = 0
        self._thumb_cache = {}  # image_id → QPixmap
        self._loader = None

        self.setup_ui()

    def setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(5)

        # 筛选栏
        filter_layout = QHBoxLayout()
        filter_layout.addWidget(QLabel("状态:"))

        self.filter_combo = QComboBox()
        self.filter_combo.addItems(["全部", "未标注", "已自动标注", "已审核"])
        self.filter_combo.currentIndexChanged.connect(self._on_filter_changed)
        self.filter_combo.setStyleSheet("background: #16213e; color: white; padding: 3px;")
        filter_layout.addWidget(self.filter_combo)

        self.count_label = QLabel("共 0 张")
        self.count_label.setStyleSheet("color: #888; font-size: 11px;")
        filter_layout.addWidget(self.count_label)
        filter_layout.addStretch()
        layout.addLayout(filter_layout)

        # 缩略图列表
        self.list_widget = QListWidget()
        self.list_widget.setViewMode(QListWidget.IconMode)
        self.list_widget.setIconSize(QSize(self.thumb_size, self.thumb_size))
        self.list_widget.setGridSize(QSize(self.thumb_size + 30, self.thumb_size + 40))
        self.list_widget.setResizeMode(QListWidget.Adjust)
        self.list_widget.setMovement(QListWidget.Static)
        self.list_widget.setSelectionMode(QAbstractItemView.SingleSelection)
        self.list_widget.itemClicked.connect(self._on_item_clicked)
        self.list_widget.setStyleSheet("""
            QListWidget {
                background: transparent;
                border: 1px solid #333;
                border-radius: 4px;
            }
            QListWidget::item:selected {
                background-color: #e94560;
                border-radius: 4px;
            }
            QListWidget::item:hover:!selected {
                background-color: #16213e;
                border-radius: 4px;
            }
        """)
        layout.addWidget(self.list_widget)

        # 分页栏
        page_layout = QHBoxLayout()
        self.btn_prev = QPushButton("◀ 上一页")
        self.btn_prev.clicked.connect(self._prev_page)
        self.btn_prev.setStyleSheet("background: #333; color: white; padding: 4px 10px; border-radius: 4px;")

        self.page_label = QLabel("第 1 页")
        self.page_label.setAlignment(Qt.AlignCenter)
        self.page_label.setStyleSheet("color: #888; font-size: 12px;")

        self.btn_next = QPushButton("下一页 ▶")
        self.btn_next.clicked.connect(self._next_page)
        self.btn_next.setStyleSheet("background: #333; color: white; padding: 4px 10px; border-radius: 4px;")

        page_layout.addWidget(self.btn_prev)
        page_layout.addWidget(self.page_label)
        page_layout.addWidget(self.btn_next)
        layout.addLayout(page_layout)

    # ===================== 数据加载 =====================

    def load_dataset(self, dataset_id: int):
        """加载指定数据集的图像"""
        self.dataset_id = dataset_id
        self.current_page = 1
        self._thumb_cache.clear()
        self._load_page()

    def refresh(self):
        """刷新当前页"""
        if self.dataset_id is not None:
            self._load_page()

    def _load_page(self):
        """加载当前页"""
        if self.dataset_id is None:
            return

        # 筛选状态
        status_map = {
            "全部": None,
            "未标注": AnnotationStatus.UNLABELED.value,
            "已自动标注": AnnotationStatus.AUTO_LABELED.value,
            "已审核": AnnotationStatus.REVIEWED.value,
        }
        status = status_map.get(self.filter_combo.currentText())

        self.total_images = DataManager.get_image_count(self.dataset_id, status)
        total_pages = max(1, (self.total_images + self.page_size - 1) // self.page_size)

        images = DataManager.get_images(
            self.dataset_id, status=status,
            page=self.current_page, page_size=self.page_size
        )

        self.list_widget.clear()
        self.count_label.setText(f"共 {self.total_images} 张")
        self.page_label.setText(f"第 {self.current_page}/{total_pages} 页")
        self.btn_prev.setEnabled(self.current_page > 1)
        self.btn_next.setEnabled(self.current_page < total_pages)

        # 先显示占位
        for img in images:
            item = QListWidgetItem()
            item.setData(Qt.UserRole, img.id)
            item.setText(img.filename[:15] + "..." if len(img.filename) > 15 else img.filename)
            item.setFont(QFont("Microsoft YaHei", 8))
            item.setTextAlignment(Qt.AlignCenter)

            # 状态标记
            status_icon = {"unlabeled": "⚪", "auto_labeled": "🟡", "reviewed": "🟢"}
            item.setToolTip(f"{img.filename}\n状态: {img.annotation_status}")

            self.list_widget.addItem(item)

        # 异步加载缩略图
        if self._loader:
            self._loader.cancel()
        self._loader = ThumbnailLoader(images, self.thumb_size)
        self._loader.loaded.connect(self._on_thumbnail_loaded)
        self._loader.start()

    def _on_thumbnail_loaded(self, image_id: int, pixmap: QPixmap):
        """缩略图加载完成回调"""
        self._thumb_cache[image_id] = pixmap
        for i in range(self.list_widget.count()):
            item = self.list_widget.item(i)
            if item.data(Qt.UserRole) == image_id:
                item.setIcon(QIcon(pixmap))
                break

    # ===================== 事件处理 =====================

    def _on_item_clicked(self, item: QListWidgetItem):
        image_id = item.data(Qt.UserRole)
        if image_id:
            self.image_selected.emit(image_id)

    def _on_filter_changed(self):
        self.current_page = 1
        self._load_page()

    def _prev_page(self):
        if self.current_page > 1:
            self.current_page -= 1
            self._load_page()
            self.page_changed.emit(self.current_page)

    def _next_page(self):
        total_pages = max(1, (self.total_images + self.page_size - 1) // self.page_size)
        if self.current_page < total_pages:
            self.current_page += 1
            self._load_page()
            self.page_changed.emit(self.current_page)
