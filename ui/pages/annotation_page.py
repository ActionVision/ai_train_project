"""
智能标注页面 — LabelMe 风格：多形状工具栏 + 画布 + 标注列表 + 标签面板
"""
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QSplitter, QProgressBar, QFileDialog, QMessageBox, QFrame, QComboBox
)
from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QFont

from engines.data_manager import DataManager
from db_manager import DBManager
from models.dataset import Image
from ui.widgets.canvas_widget import CanvasView, SHAPE_CLASSES
from ui.widgets.annotation_toolbar import AnnotationToolbar
from ui.widgets.annotation_list import AnnotationList
from ui.widgets.label_panel import LabelPanel
from ui.widgets.image_list import ImageList
from workers.auto_label_worker import AutoLabelWorker
from utils.image_utils import load_pixmap


class AnnotationPage(QWidget):
    """智能标注页面 — LabelMe 风格"""

    def __init__(self, main_window=None, parent=None):
        super().__init__(parent)
        self._main_window = main_window
        self._current_dataset_id = None
        self._current_image_id = None
        self._current_img_w = 0
        self._current_img_h = 0
        self._worker = None
        self._dirty = False
        self._model_path = None

        # Auto-save timer (5s after last change, like LabelMe)
        self._auto_save_timer = QTimer(self)
        self._auto_save_timer.setSingleShot(True)
        self._auto_save_timer.setInterval(5000)
        self._auto_save_timer.timeout.connect(self._auto_save)

        self.setup_ui()
        self.refresh_dataset_combo()

    def setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(8, 8, 8, 8)
        layout.setSpacing(6)

        # ── 顶部栏 ──
        top = QHBoxLayout()
        title = QLabel("🏷️  智能标注")
        title.setFont(QFont("Microsoft YaHei", 17, QFont.Bold))
        title.setStyleSheet("color: #e94560;")
        top.addWidget(title)

        top.addWidget(QLabel("数据集:"))
        self.combo_dataset = QComboBox()
        self.combo_dataset.setMinimumWidth(250)
        self.combo_dataset.setStyleSheet("""
            QComboBox { background: #16213e; color: white; border: 1px solid #333;
                padding: 6px 10px; border-radius: 4px; font-size: 13px; }
            QComboBox:hover { border-color: #e94560; }
            QComboBox QAbstractItemView { background: #1a1a2e; color: white;
                selection-background-color: #e94560; border: 1px solid #333; }
            QComboBox QAbstractItemView::item { padding: 6px 10px; }
        """)
        self.combo_dataset.currentIndexChanged.connect(self._on_dataset_changed)
        top.addWidget(self.combo_dataset)
        top.addStretch()

        self.btn_load_model = QPushButton("📥 加载模型")
        self.btn_load_model.clicked.connect(self._load_model)
        self.btn_load_model.setStyleSheet(self._btn_style("#FF9800"))
        top.addWidget(self.btn_load_model)
        layout.addLayout(top)

        # ── 形状工具栏 ──
        self.shape_toolbar = AnnotationToolbar()
        self.shape_toolbar.shape_mode_changed.connect(self._on_shape_mode_changed)
        self.shape_toolbar.undo_requested.connect(lambda: self.canvas.undo())
        self.shape_toolbar.redo_requested.connect(lambda: self.canvas.redo())
        layout.addWidget(self.shape_toolbar)

        # ── 三栏布局 ──
        splitter = QSplitter(Qt.Horizontal)

        # 左: 图像列表
        left_frame = QFrame()
        left_frame.setStyleSheet("background-color: #1a1a2e; border-radius: 8px;")
        left_layout = QVBoxLayout(left_frame)
        left_layout.setContentsMargins(5, 5, 5, 5)
        self.image_list = ImageList(thumb_size=100)
        self.image_list.image_selected.connect(self._on_image_selected)
        left_layout.addWidget(self.image_list)
        left_frame.setMinimumWidth(190)
        splitter.addWidget(left_frame)

        # 中: 画布 + 导航
        center_frame = QFrame()
        center_frame.setStyleSheet("background-color: #0f0f23; border-radius: 8px;")
        center_layout = QVBoxLayout(center_frame)
        center_layout.setContentsMargins(5, 5, 5, 5)
        self.canvas = CanvasView()
        self.canvas.annotation_changed.connect(self._on_annotation_changed)
        self.canvas.shape_created.connect(self._on_shape_created)
        self.canvas.shape_deleted.connect(self._on_shape_deleted)
        center_layout.addWidget(self.canvas)

        # 导航栏
        nav = QHBoxLayout()
        self.btn_prev = QPushButton("◀ 上一张")
        self.btn_prev.clicked.connect(self._prev_image)
        self.btn_prev.setStyleSheet(self._btn_small("#333"))
        self.image_info_label = QLabel("未加载图像")
        self.image_info_label.setAlignment(Qt.AlignCenter)
        self.image_info_label.setStyleSheet("color: #888; font-size: 12px;")
        self.btn_next = QPushButton("下一张 ▶")
        self.btn_next.clicked.connect(self._next_image)
        self.btn_next.setStyleSheet(self._btn_small("#333"))
        nav.addWidget(self.btn_prev)
        nav.addWidget(self.image_info_label)
        nav.addWidget(self.btn_next)
        center_layout.addLayout(nav)

        self.btn_save = QPushButton("💾  保存标注 (Ctrl+S)")
        self.btn_save.clicked.connect(self._save_annotations)
        self.btn_save.setStyleSheet(self._btn_small("#4CAF50"))
        center_layout.addWidget(self.btn_save)
        splitter.addWidget(center_frame)

        # 右: 标签面板 + 标注列表
        right_frame = QFrame()
        right_frame.setStyleSheet("background-color: #1a1a2e; border-radius: 8px;")
        right_layout = QVBoxLayout(right_frame)
        right_layout.setContentsMargins(5, 5, 5, 5)

        self.label_panel = LabelPanel()
        self.label_panel.class_selected.connect(self._on_class_selected)
        self.label_panel.classes_changed.connect(self._on_classes_changed)
        self.label_panel.auto_label_requested.connect(self._start_auto_label)
        self.label_panel.export_requested.connect(self._export_labels)
        right_layout.addWidget(self.label_panel)

        # Separator
        sep = QLabel("")
        sep.setMaximumHeight(1)
        sep.setStyleSheet("background-color: #333;")
        right_layout.addWidget(sep)

        self.annotation_list = AnnotationList()
        self.annotation_list.item_clicked.connect(self._on_annotation_list_click)
        self.annotation_list.item_deleted.connect(self._on_annotation_list_delete)
        right_layout.addWidget(self.annotation_list)

        right_frame.setMinimumWidth(220)
        splitter.addWidget(right_frame)

        splitter.setSizes([190, 720, 240])
        layout.addWidget(splitter)

        # ── 进度条 ──
        self.progress_bar = QProgressBar()
        self.progress_bar.setVisible(False)
        self.progress_bar.setMaximumHeight(5)
        self.progress_bar.setStyleSheet("QProgressBar{border:none;background:#333;} QProgressBar::chunk{background:#e94560;}")
        layout.addWidget(self.progress_bar)

    def showEvent(self, event):
        super().showEvent(event)
        self.refresh_dataset_combo()

    # ── 数据集 ──

    def refresh_dataset_combo(self):
        try:
            self.combo_dataset.blockSignals(True)
            self.combo_dataset.clear()
            self.combo_dataset.addItem("— 选择数据集 —", None)
            for ds in DataManager.get_all_datasets():
                self.combo_dataset.addItem(f"{ds.name} [{ds.format}] {ds.image_count}张", ds.id)
            self.combo_dataset.blockSignals(False)
            if self._main_window:
                self._main_window.set_status(f"标注: 已加载 {self.combo_dataset.count() - 1} 个数据集")
        except Exception as e:
            self.combo_dataset.blockSignals(False)
            print(f"[AnnotationPage] 刷新失败: {e}")

    def _on_dataset_changed(self, idx):
        ds_id = self.combo_dataset.currentData()
        if ds_id is None:
            return
        self._save_if_dirty()
        self._current_dataset_id = ds_id
        self._current_image_id = None
        ds = DataManager.get_dataset(ds_id)
        if ds:
            for i in range(self.combo_dataset.count()):
                if self.combo_dataset.itemData(i) == ds_id:
                    self.combo_dataset.setCurrentIndex(i)
                    break
            self.image_list.load_dataset(ds_id)
            self.label_panel.load_dataset(ds_id)
            self.canvas.set_class_colors(self.label_panel.get_all_colors())

    # ── 形状模式 ──

    def _on_shape_mode_changed(self, shape_type: str):
        self.canvas.set_shape_mode(shape_type)
        tips = {"rectangle": "拖拽画矩形框", "polygon": "单击加点, 双击或右键闭合",
                "circle": "拖拽画圆", "line": "点起点→点终点",
                "point": "单击放置关键点"}
        if self._main_window:
            self._main_window.set_status(f"模式: {shape_type} — {tips.get(shape_type, '')}")

    # ── 图像加载 ──

    def _on_image_selected(self, image_id: int):
        self._save_if_dirty()
        self._load_image_to_canvas(image_id)

    def _load_image_to_canvas(self, image_id: int):
        img = DataManager.get_image_by_id(image_id)
        if img is None:
            return
        self._current_image_id = image_id
        self._current_img_w = img.width
        self._current_img_h = img.height

        pixmap = load_pixmap(img.file_path, max_size=2048)
        if pixmap is None:
            QMessageBox.warning(self, "错误", f"无法加载: {img.filename}")
            return

        self.canvas.load_image(pixmap)
        self._dirty = False

        try:
            anns = DataManager.get_annotations(image_id)
            self.canvas.load_shapes([a.to_dict() for a in anns])
            count = len(anns)
        except Exception as e:
            count = 0
            print(f"[AnnotationPage] 加载标注失败: {e}")

        # Refresh annotation list
        self._refresh_annotation_list()

        self.image_info_label.setText(f"{img.filename}  |  {img.width}x{img.height}  |  {count} 个标注")
        self._update_status()

    def _prev_image(self):
        self._save_if_dirty()
        idx = self._get_curr_list_idx()
        if idx > 0:
            self.image_list.list_widget.setCurrentRow(idx - 1)
            item = self.image_list.list_widget.item(idx - 1)
            if item and item.data(Qt.UserRole):
                self._load_image_to_canvas(item.data(Qt.UserRole))

    def _next_image(self):
        self._save_if_dirty()
        idx = self._get_curr_list_idx()
        cnt = self.image_list.list_widget.count()
        if idx < cnt - 1:
            self.image_list.list_widget.setCurrentRow(idx + 1)
            item = self.image_list.list_widget.item(idx + 1)
            if item and item.data(Qt.UserRole):
                self._load_image_to_canvas(item.data(Qt.UserRole))

    def _get_curr_list_idx(self):
        for i in range(self.image_list.list_widget.count()):
            item = self.image_list.list_widget.item(i)
            if item.data(Qt.UserRole) == self._current_image_id:
                return i
        return -1

    # ── 标注变更 ──

    def _on_annotation_changed(self):
        self._dirty = True
        self._refresh_annotation_list()
        self._update_status()
        self._auto_save_timer.start()  # Auto-save 5s after last change

    def _on_shape_created(self, shape):
        self._dirty = True
        self._refresh_annotation_list()
        self._auto_save_timer.start()

    def _on_shape_deleted(self, shape):
        self._dirty = True
        self._refresh_annotation_list()
        self._auto_save_timer.start()

    def _refresh_annotation_list(self):
        shapes = self.canvas.get_shapes()
        colors = self.label_panel.get_all_colors()
        data = []
        for s in shapes:
            data.append({"class_name": s.class_name, "shape_type": s.shape_type(),
                         "color": colors.get(s.class_name, "#00FF00")})
        self.annotation_list.set_shapes(data)

    def _on_annotation_list_click(self, idx: int):
        """点击标注列表 → 画布高亮对应形状"""
        shapes = self.canvas.get_shapes()
        if idx < len(shapes):
            # Deselect all first
            for s in shapes:
                s.setSelected(False)
            # Select + scroll to the target
            target = shapes[idx]
            target.setSelected(True)
            # Flash border effect
            target.setZValue(1)
            target.update()
            # Visual feedback on the list item too
            self._main_window.set_status(f"已选中: {target.class_name} ({target.shape_type()})")

    def _on_annotation_list_delete(self, idx: int):
        shapes = self.canvas.get_shapes()
        if idx < len(shapes):
            self._scene_remove_shape(shapes[idx])

    def _scene_remove_shape(self, shape):
        from PySide6.QtWidgets import QGraphicsScene
        self.canvas._scene.removeItem(shape)
        self._dirty = True
        self._refresh_annotation_list()
        self._update_status()

    # ── 标签类别 ──

    def _on_class_selected(self, name: str, color: str):
        self.canvas.set_current_class(name, color)

    def _on_classes_changed(self):
        self.canvas.set_class_colors(self.label_panel.get_all_colors())
        self._refresh_annotation_list()

    # ── 保存 ──

    def _save_annotations(self):
        if self._current_image_id is None:
            QMessageBox.warning(self, "提示", "请先选择一张图片")
            return
        try:
            ann_data = self.canvas.get_shapes_data()
            # 1. Save to database
            DataManager.save_annotations(self._current_image_id, ann_data, source="manual")
            # 2. Export YOLO .txt files to disk
            export_dir = DataManager.export_yolo_labels(self._current_dataset_id)
            self._dirty = False
            self._auto_save_timer.stop()
            self._update_status()
            self.image_list.refresh()
            # Visual feedback + path display
            self.canvas.setStyleSheet("background-color: #0d0d1a; border: 2px solid #4CAF50;")
            QTimer.singleShot(1500, lambda: self.canvas.setStyleSheet("background-color: #0d0d1a; border: none;"))
            if self._main_window:
                self._main_window.set_status(f"已保存 {len(ann_data)} 个标注 → {export_dir}")
        except Exception as e:
            QMessageBox.critical(self, "保存失败", str(e))

    def _auto_save(self):
        """Auto-save triggered by timer (like LabelMe)"""
        if self._dirty and self._current_image_id:
            try:
                ann_data = self.canvas.get_shapes_data()
                DataManager.save_annotations(self._current_image_id, ann_data, source="manual")
                DataManager.export_yolo_labels(self._current_dataset_id)
                self._dirty = False
                self.image_list.refresh()
                if self._main_window:
                    self._main_window.set_status("自动保存完成")
            except Exception:
                pass  # Silent auto-save failure

    def _save_if_dirty(self):
        if self._dirty and self._current_image_id:
            self._save_annotations()

    def _update_status(self):
        if self._main_window:
            m = self.canvas.get_shape_mode().upper()
            d = " ●" if self._dirty else ""
            from config import DATASETS_DIR
            save_dir = DATASETS_DIR / str(self._current_dataset_id) / "labels" if self._current_dataset_id else ""
            self._main_window.set_status(f"模式:{m} | 保存路径:{save_dir} | {self._current_image_id or 'N/A'}{d}")

    # ── 自动标注 ──

    def _load_model(self):
        path, _ = QFileDialog.getOpenFileName(self, "选择模型", "",
                                               "模型 (*.pt *.onnx);;所有 (*.*)")
        if not path:
            return
        from engines.annotation_engine import AnnotationEngine
        engine = AnnotationEngine()
        if engine.load_model(path):
            QMessageBox.information(self, "成功", f"模型加载成功\n类别: {len(engine.get_class_names())}")
            if self._current_dataset_id:
                classes = DataManager.get_label_classes(self._current_dataset_id)
                if not classes:
                    for name in engine.get_class_names():
                        DataManager.add_label_class(self._current_dataset_id, name)
                    self.label_panel.refresh()
                    self.canvas.set_class_colors(self.label_panel.get_all_colors())
            self._model_path = path
        else:
            QMessageBox.critical(self, "失败", "模型加载失败")

    def _start_auto_label(self, confidence: float):
        if self._current_dataset_id is None:
            return
        if not self._model_path:
            self._load_model()
            if not self._model_path:
                return
        self._worker = AutoLabelWorker(self._current_dataset_id, self._model_path, confidence)
        self._worker.progress.connect(lambda c, t: (self.progress_bar.setVisible(True), self.progress_bar.setRange(0, t), self.progress_bar.setValue(c)))
        self._worker.finished.connect(lambda n: (self.progress_bar.setVisible(False), self.image_list.refresh(), QMessageBox.information(self, "完成", f"处理了 {n} 张")))
        self._worker.error.connect(lambda e: (self.progress_bar.setVisible(False), QMessageBox.critical(self, "失败", e)))
        self._worker.start()

    def _export_labels(self):
        if self._current_dataset_id is None:
            return
        try:
            path = DataManager.export_yolo_labels(self._current_dataset_id)
            QMessageBox.information(self, "导出", f"已导出:\n{path}")
        except Exception as e:
            QMessageBox.critical(self, "导出失败", str(e))

    # ── 样式 ──

    def _btn_style(self, color):
        return f"""QPushButton{{background:{color};color:white;border:none;border-radius:6px;padding:7px 15px;font-size:12px;font-weight:bold;}} QPushButton:hover{{opacity:0.85;}}"""

    def _btn_small(self, color):
        return f"""QPushButton{{background:{color};color:white;border:none;border-radius:4px;padding:6px 12px;font-size:12px;}} QPushButton:hover{{opacity:0.85;}}"""
