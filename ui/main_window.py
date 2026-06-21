"""
主窗口：侧边栏 + 页面容器 + 全局导航串联
"""
from PySide6.QtWidgets import (
    QMainWindow, QWidget, QHBoxLayout, QStackedWidget, QStatusBar, QLabel
)
from PySide6.QtCore import Qt
from PySide6.QtGui import QFont

from config import config
from ui.sidebar import Sidebar
from ui.pages.dashboard_page import DashboardPage
from ui.pages.dataset_page import DatasetPage
from ui.pages.annotation_page import AnnotationPage
from ui.pages.training_page import TrainingPage
from ui.pages.inference_page import InferencePage
from ui.pages.model_page import ModelPage


class MainWindow(QMainWindow):
    """主窗口"""

    def __init__(self):
        super().__init__()
        self.setWindowTitle(config.window_title)
        self.resize(config.window_width, config.window_height)
        self.setMinimumSize(1000, 600)

        self.setStyleSheet("""
            QMainWindow { background-color: #0f0f23; color: #e0e0e0; }
            QWidget { font-family: "Microsoft YaHei", "Segoe UI", sans-serif; }
            QLabel { color: #e0e0e0; }
            QStatusBar { background-color: #1a1a2e; color: #888; border-top: 1px solid #16213e; }
        """)

        self._setup_statusbar()
        self._setup_ui()

    def _setup_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        main_layout = QHBoxLayout(central)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)

        # 侧边栏
        self.sidebar = Sidebar()
        self.sidebar.page_changed.connect(self._on_page_changed)
        main_layout.addWidget(self.sidebar)

        # 页面容器
        self.stack = QStackedWidget()
        self.stack.setStyleSheet("background-color: #0f0f23;")

        # 创建所有页面 (传入 main_window 引用)
        self.pages = {
            "dashboard":  (0, DashboardPage()),
            "dataset":    (1, DatasetPage()),
            "annotation": (2, AnnotationPage(main_window=self)),
            "training":   (3, TrainingPage(main_window=self)),
            "inference":  (4, InferencePage(main_window=self)),
            "model":      (5, ModelPage(main_window=self)),
        }

        for key, (idx, page) in self.pages.items():
            self.stack.insertWidget(idx, page)

        main_layout.addWidget(self.stack)

        # 仪表盘快速导航 → 侧边栏切换
        dashboard = self.get_page("dashboard")
        if dashboard:
            dashboard.navigate_to.connect(self.sidebar.select_key)

        # 数据集页面统计变更 → 仪表盘刷新
        dataset_page = self.get_page("dataset")
        if dataset_page:
            dataset_page.stats_changed.connect(self._refresh_dashboard)

        # 默认选中仪表盘
        self.sidebar.select_key("dashboard")

    def _setup_statusbar(self):
        self.status_bar = QStatusBar()
        self.setStatusBar(self.status_bar)
        self.status_label = QLabel("就绪")
        self.status_label.setStyleSheet("color: #888;")
        self.status_bar.addWidget(self.status_label)

    def _on_page_changed(self, key: str):
        """切换页面"""
        if key not in self.pages:
            return
        idx, page = self.pages[key]
        self.stack.setCurrentIndex(idx)
        self.status_label.setText(f"当前页面: {key}")

        # 页面切到标注/训练/预测时自动刷新下拉列表
        if key == "dataset":
            dataset_page = self.get_page("dataset")
            if dataset_page:
                dataset_page._refresh_dataset_list()
        elif key == "annotation":
            page.refresh_dataset_combo()
        elif key == "training":
            page._refresh_dataset_combo()
        elif key == "dashboard":
            page.refresh_stats(self._get_global_stats())
        elif key == "inference":
            page._refresh_models()
        elif key == "model":
            page._refresh()

    def get_page(self, key: str):
        if key in self.pages:
            return self.pages[key][1]
        return None

    def set_status(self, message: str):
        self.status_label.setText(message)

    def _refresh_dashboard(self):
        """外部触发的仪表盘刷新"""
        dashboard = self.get_page("dashboard")
        if dashboard:
            dashboard.refresh_stats(self._get_global_stats())

    def _get_global_stats(self) -> dict:
        from db_manager import DBManager
        from models.dataset import Dataset, Image, Annotation
        from models.registry import Model, Experiment, InferenceTask
        try:
            return {
                "datasets": DBManager.count(Dataset),
                "labeled": DBManager.count(Image),
                "models": DBManager.count(Model),
                "experiments": DBManager.count(Experiment),
                "inferences": DBManager.count(InferenceTask),
                "annotations": DBManager.count(Annotation),
            }
        except Exception:
            return {}
