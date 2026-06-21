"""
数据集管理页面 — 完整实现
"""
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QFrame, QListWidget, QListWidgetItem, QSplitter, QTabWidget,
    QToolBar, QMessageBox
)
from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QFont, QAction

from engines.data_manager import DataManager
from models.dataset import Dataset
from ui.dialogs.new_dataset_dialog import NewDatasetDialog
from ui.dialogs.import_dialog import ImportDialog
from ui.widgets.image_list import ImageList
from ui.widgets.version_history import VersionHistory


class DatasetPage(QWidget):
    """数据集管理页面"""
    stats_changed = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._current_dataset_id = None
        self.setup_ui()

    def showEvent(self, event):
        super().showEvent(event)
        self._refresh_dataset_list()

    def setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(15, 15, 15, 15)
        layout.setSpacing(10)

        # ---- 标题栏 ----
        header = QHBoxLayout()
        title = QLabel("📁 数据管理")
        title.setFont(QFont("Microsoft YaHei", 18, QFont.Bold))
        title.setStyleSheet("color: #e94560;")

        self.btn_new = QPushButton("+ 新建数据集")
        self.btn_new.clicked.connect(self._on_new_dataset)
        self.btn_new.setStyleSheet(self._btn_style("#4CAF50"))

        self.btn_import = QPushButton("📥 导入数据")
        self.btn_import.clicked.connect(self._on_import)
        self.btn_import.setEnabled(False)
        self.btn_import.setStyleSheet(self._btn_style("#2196F3"))

        self.btn_export = QPushButton("📤 导出标注")
        self.btn_export.clicked.connect(self._on_export)
        self.btn_export.setEnabled(False)
        self.btn_export.setStyleSheet(self._btn_style("#FF9800"))

        self.btn_delete = QPushButton("🗑️ 删除")
        self.btn_delete.clicked.connect(self._on_delete_dataset)
        self.btn_delete.setEnabled(False)
        self.btn_delete.setStyleSheet(self._btn_style("#f44336"))

        header.addWidget(title)
        header.addStretch()
        header.addWidget(self.btn_new)
        header.addWidget(self.btn_import)
        header.addWidget(self.btn_export)
        header.addWidget(self.btn_delete)
        layout.addLayout(header)

        # ---- 主内容区 ----
        splitter = QSplitter(Qt.Horizontal)

        # 左侧：数据集列表
        left_panel = self._create_left_panel()
        splitter.addWidget(left_panel)

        # 右侧：数据集详情 (Tab 切换)
        right_panel = self._create_right_panel()
        splitter.addWidget(right_panel)

        splitter.setSizes([220, 900])
        layout.addWidget(splitter)

        # 初始加载
        self._refresh_dataset_list()

    # ===================== 左侧面板 =====================

    def _create_left_panel(self) -> QFrame:
        frame = QFrame()
        frame.setStyleSheet("background-color: #1a1a2e; border-radius: 8px; padding: 5px;")
        layout = QVBoxLayout(frame)

        layout.addWidget(QLabel("📋 数据集列表"))

        self.dataset_list = QListWidget()
        self.dataset_list.currentRowChanged.connect(self._on_dataset_selected)
        self.dataset_list.setStyleSheet("""
            QListWidget { background: transparent; border: 1px solid #333; border-radius: 4px; }
            QListWidget::item { padding: 10px 12px; border-radius: 4px; margin: 2px 4px; }
            QListWidget::item:selected { background-color: #e94560; }
            QListWidget::item:hover:!selected { background-color: #16213e; }
        """)
        layout.addWidget(self.dataset_list)

        return frame

    # ===================== 右侧面板 =====================

    def _create_right_panel(self) -> QTabWidget:
        self.tabs = QTabWidget()
        self.tabs.setStyleSheet("""
            QTabWidget::pane { background: #16213e; border: 1px solid #333; border-radius: 4px; }
            QTabBar::tab { background: #1a1a2e; color: #888; padding: 8px 16px; }
            QTabBar::tab:selected { background: #16213e; color: #e94560; font-weight: bold; }
        """)

        # Tab 1: 图像浏览
        self.image_list = ImageList()
        self.image_list.image_selected.connect(self._on_image_selected)
        self.tabs.addTab(self.image_list, "🖼️ 图像浏览")

        # Tab 2: 统计信息
        self.stats_frame = QFrame()
        self.stats_frame.setStyleSheet("background-color: #16213e;")
        stats_layout = QVBoxLayout(self.stats_frame)
        self.stats_label = QLabel("请选择一个数据集")
        self.stats_label.setAlignment(Qt.AlignCenter)
        self.stats_label.setStyleSheet("color: #888; font-size: 14px;")
        self.stats_label.setWordWrap(True)
        stats_layout.addWidget(self.stats_label)
        stats_layout.addStretch()
        self.tabs.addTab(self.stats_frame, "📊 统计信息")

        # Tab 3: 版本历史
        self.version_history = VersionHistory()
        self.tabs.addTab(self.version_history, "📋 版本历史")

        return self.tabs

    # ===================== 数据集 CRUD =====================

    def _refresh_dataset_list(self):
        """刷新数据集列表"""
        self.dataset_list.clear()
        datasets = DataManager.get_all_datasets()
        for ds in datasets:
            text = f"{ds.name}\n  [{ds.format}] {ds.image_count} 张图"
            item = QListWidgetItem(text)
            item.setData(Qt.UserRole, ds.id)
            self.dataset_list.addItem(item)

        if not datasets:
            self.dataset_list.addItem(QListWidgetItem("（无数据集）"))

    def _on_new_dataset(self):
        """新建数据集"""
        dlg = NewDatasetDialog(self)
        if dlg.exec():
            ds = dlg.get_dataset()
            if ds:
                self._refresh_dataset_list()
                # 自动选中新建的数据集
                for i in range(self.dataset_list.count()):
                    item = self.dataset_list.item(i)
                    if item.data(Qt.UserRole) == ds.id:
                        self.dataset_list.setCurrentRow(i)
                        break
                self.stats_changed.emit()

    def _on_delete_dataset(self):
        """删除数据集"""
        if self._current_dataset_id is None:
            return
        ds = DataManager.get_dataset(self._current_dataset_id)
        if not ds:
            return

        reply = QMessageBox.question(
            self, "确认删除",
            f"确定要删除数据集「{ds.name}」吗？\n"
            f"（将同时删除 {ds.image_count} 张图像和所有标注数据）",
            QMessageBox.Yes | QMessageBox.No
        )
        if reply == QMessageBox.Yes:
            DataManager.delete_dataset(self._current_dataset_id)
            self._current_dataset_id = None
            self._clear_detail()
            self._refresh_dataset_list()
            self.stats_changed.emit()

    # ===================== 导入导出 =====================

    def _on_import(self):
        """导入数据"""
        if self._current_dataset_id is None:
            return
        dlg = ImportDialog(self._current_dataset_id, self)
        if dlg.exec():
            self._refresh_dataset_list()   # 刷新左侧列表的计数
            self.image_list.refresh()
            self._refresh_stats()
            self.stats_changed.emit()

    def _on_export(self):
        """导出 YOLO 标注"""
        if self._current_dataset_id is None:
            return
        try:
            path = DataManager.export_yolo_labels(self._current_dataset_id)
            QMessageBox.information(self, "导出成功", f"标注已导出到:\n{path}")
        except Exception as e:
            QMessageBox.critical(self, "导出失败", str(e))

    # ===================== 事件处理 =====================

    def _on_dataset_selected(self, row: int):
        """数据集选中"""
        if row < 0:
            return

        item = self.dataset_list.item(row)
        ds_id = item.data(Qt.UserRole)
        if ds_id is None:
            self._clear_detail()
            return

        self._current_dataset_id = ds_id
        self.btn_import.setEnabled(True)
        self.btn_export.setEnabled(True)
        self.btn_delete.setEnabled(True)

        # 加载图像列表
        self.image_list.load_dataset(ds_id)

        # 加载版本历史
        self.version_history.load_dataset(ds_id)

        # 刷新统计
        self._refresh_stats()

    def _on_image_selected(self, image_id: int):
        """图像选中 — 预留 (第 3 章标注模块使用)"""
        # 第 3 章将切换到标注页面或弹出预览
        pass

    def _refresh_stats(self):
        """刷新统计信息"""
        if self._current_dataset_id is None:
            return

        stats = DataManager.get_stats(self._current_dataset_id)
        ds = DataManager.get_dataset(self._current_dataset_id)

        text = f"""
        <h3>📊 {ds.name if ds else ''} — 统计信息</h3>
        <table style="width:100%; color:#e0e0e0; font-size:14px;">
        <tr><td>📁 图像总数:</td><td><b>{stats['total_images']}</b></td></tr>
        <tr><td>⚪ 未标注:</td><td>{stats['unlabeled']}</td></tr>
        <tr><td>🟡 已自动标注:</td><td>{stats['auto_labeled']}</td></tr>
        <tr><td>🟢 已审核:</td><td>{stats['reviewed']}</td></tr>
        <tr><td>🏷️ 类别数:</td><td><b>{stats['class_count']}</b></td></tr>
        <tr><td>📝 标注总数:</td><td><b>{stats['annotation_count']}</b></td></tr>
        </table>
        <br>
        <h4>类别分布:</h4>
        """
        for cls, cnt in stats.get("class_counts", {}).items():
            text += f"  • {cls}: {cnt}<br>"

        self.stats_label.setText(text)

    def _clear_detail(self):
        """清空详情区域"""
        self._current_dataset_id = None
        self.btn_import.setEnabled(False)
        self.btn_export.setEnabled(False)
        self.btn_delete.setEnabled(False)
        self.stats_label.setText("请选择一个数据集")

    # ===================== 样式 =====================

    def _btn_style(self, color):
        return f"""
            QPushButton {{
                background-color: {color}; color: white; border: none;
                border-radius: 6px; padding: 8px 16px; font-size: 13px; font-weight: bold;
            }}
            QPushButton:hover {{ opacity: 0.85; }}
            QPushButton:disabled {{ background-color: #555; color: #888; }}
        """
