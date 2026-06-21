"""
导入数据对话框 — 明确的导入类型、格式说明、文件筛选
"""
from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit,
    QPushButton, QFileDialog, QButtonGroup, QRadioButton,
    QProgressBar, QGroupBox, QMessageBox
)
from PySide6.QtCore import Qt, QThread, Signal
from engines.data_manager import DataManager
from engines.format_converter import FormatConverter


class ImportWorker(QThread):
    progress = Signal(int)
    finished = Signal(int)
    error = Signal(str)

    def __init__(self, dataset_id, task_type, source_path, class_names=None):
        super().__init__()
        self.dataset_id = dataset_id
        self.task_type = task_type
        self.source_path = source_path
        self.class_names = class_names or []

    def run(self):
        try:
            count = 0
            if self.task_type == "images":
                count = DataManager.import_folder(self.dataset_id, self.source_path)
            elif self.task_type == "yolo":
                count = DataManager.import_yolo_labels(
                    self.dataset_id, self.source_path, self.class_names
                )
            elif self.task_type == "coco":
                data_list, class_names = FormatConverter.load_coco(self.source_path)
                DataManager._ensure_classes(self.dataset_id, class_names)
                count = len(data_list)
            elif self.task_type == "voc":
                data_list = FormatConverter.load_voc(self.source_path)
                count = len(data_list)
            self.finished.emit(count)
        except Exception as e:
            self.error.emit(str(e))


# 导入类型定义
IMPORT_TYPES = [
    {
        "key": "images",
        "title": "🖼️  导入图像文件",
        "desc": "将图片(.jpg/.png/.bmp)复制到数据集，自动识别宽高",
        "filter": "图片文件夹",
        "mode": "folder",
    },
    {
        "key": "yolo",
        "title": "🏷️  导入 YOLO 标注文件",
        "desc": "从已有的 YOLO .txt 标注导入，需填写类别名称（逗号分隔），"
                "每张图片需有同名 .txt 文件",
        "filter": "YOLO labels 文件夹",
        "mode": "folder",
        "need_classes": True,
    },
    {
        "key": "coco",
        "title": "📦  导入 COCO JSON 标注",
        "desc": "从 COCO 格式的 .json 文件导入标注（bbox 像素坐标），"
                "自动解析类别",
        "filter": "COCO JSON (*.json)",
        "mode": "file",
    },
    {
        "key": "voc",
        "title": "📋  导入 VOC XML 标注",
        "desc": "从 Pascal VOC 格式的 .xml 标注文件导入（xmin/ymin/xmax/ymax）",
        "filter": "VOC Annotations 文件夹",
        "mode": "folder",
    },
]


class ImportDialog(QDialog):
    def __init__(self, dataset_id: int, parent=None):
        super().__init__(parent)
        self.dataset_id = dataset_id
        self._worker = None
        self.setWindowTitle("导入数据到数据集")
        self.setMinimumSize(560, 480)
        self.setup_ui()

    def setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setSpacing(12)

        # ---- 导入类型选择 ----
        type_group = QGroupBox("步骤 1：选择要导入的数据类型")
        type_group.setStyleSheet("QGroupBox { color: #e94560; font-weight: bold; }")
        type_layout = QVBoxLayout(type_group)

        self.btn_group = QButtonGroup(self)
        radio_style = """
            QRadioButton {
                color: #e0e0e0; padding: 5px 8px; font-size: 13px;
            }
            QRadioButton::indicator { width: 16px; height: 16px; }
        """

        for i, it in enumerate(IMPORT_TYPES):
            radio = QRadioButton(it["title"])
            radio.setToolTip(it["desc"])
            radio.setStyleSheet(radio_style)
            if i == 0:
                radio.setChecked(True)
            self.btn_group.addButton(radio, i)
            type_layout.addWidget(radio)

        layout.addWidget(type_group)

        # ---- 说明文字 ----
        self.desc_label = QLabel(IMPORT_TYPES[0]["desc"])
        self.desc_label.setWordWrap(True)
        self.desc_label.setStyleSheet(
            "color: #888; font-size: 12px; padding: 5px 10px;"
            "background: #16213e; border-radius: 4px;"
        )
        layout.addWidget(self.desc_label)

        # ---- 类别名称 ----
        class_group = QGroupBox("步骤 2：类别名称（YOLO 导入时需要）")
        class_group.setStyleSheet("QGroupBox { color: #e94560; font-weight: bold; }")
        class_layout = QHBoxLayout(class_group)
        self.edit_classes = QLineEdit()
        self.edit_classes.setPlaceholderText("例: cat,dog,person,car   （逗号分隔，不要空格）")
        self.edit_classes.setStyleSheet(
            "background: #16213e; color: white; border: 1px solid #333;"
            "  padding: 6px; border-radius: 4px; font-size: 13px;"
        )
        class_layout.addWidget(self.edit_classes)
        layout.addWidget(class_group)

        # ---- 路径选择 ----
        path_group = QGroupBox("步骤 3：选择文件或文件夹")
        path_group.setStyleSheet("QGroupBox { color: #e94560; font-weight: bold; }")
        path_layout = QHBoxLayout(path_group)
        self.edit_path = QLineEdit()
        self.edit_path.setReadOnly(True)
        self.edit_path.setPlaceholderText("...")
        self.edit_path.setStyleSheet(
            "background: #16213e; color: white; border: 1px solid #333;"
            "  padding: 6px; border-radius: 4px; font-size: 13px;"
        )
        path_layout.addWidget(self.edit_path)

        self.btn_browse = QPushButton("浏览...")
        self.btn_browse.clicked.connect(self._browse)
        self.btn_browse.setStyleSheet(
            "background: #2196F3; color: white; padding: 8px 20px;"
            "  border-radius: 4px; font-size: 13px;"
        )
        path_layout.addWidget(self.btn_browse)
        layout.addWidget(path_group)

        # ---- 进度条 ----
        self.progress_bar = QProgressBar()
        self.progress_bar.setVisible(False)
        layout.addWidget(self.progress_bar)

        self.info_label = QLabel("")
        self.info_label.setStyleSheet("color: #888; font-size: 12px;")
        layout.addWidget(self.info_label)

        layout.addStretch()

        # ---- 按钮 ----
        btn_layout = QHBoxLayout()
        btn_layout.addStretch()

        btn_cancel = QPushButton("取消")
        btn_cancel.clicked.connect(self.reject)
        btn_cancel.setStyleSheet(
            "background: #333; color: white; padding: 8px 20px; border-radius: 6px;"
        )
        btn_layout.addWidget(btn_cancel)

        self.btn_import = QPushButton("开始导入")
        self.btn_import.clicked.connect(self._start_import)
        self.btn_import.setStyleSheet(
            "background: #e94560; color: white; padding: 8px 25px;"
            "  border-radius: 6px; font-weight: bold; font-size: 14px;"
        )
        btn_layout.addWidget(self.btn_import)
        layout.addLayout(btn_layout)

        # 监听类型切换 → 更新说明
        self.btn_group.buttonClicked.connect(self._on_type_changed)

    def _on_type_changed(self, btn):
        idx = self.btn_group.id(btn)
        info = IMPORT_TYPES[idx]
        self.desc_label.setText(info["desc"])

    def _get_current_type(self) -> dict:
        idx = self.btn_group.checkedId()
        if idx < 0:
            idx = 0
        return IMPORT_TYPES[idx]

    def _browse(self):
        info = self._get_current_type()
        path = ""
        if info["mode"] == "folder":
            path = QFileDialog.getExistingDirectory(self, info["filter"])
        else:
            path, _ = QFileDialog.getOpenFileName(self, "选择文件", "", info["filter"])
        if path:
            self.edit_path.setText(path)

    def _start_import(self):
        source = self.edit_path.text().strip()
        if not source:
            QMessageBox.warning(self, "提示", "请先选择要导入的文件或文件夹")
            return

        info = self._get_current_type()
        task_type = info["key"]

        # YOLO 导入必须提供类别名
        class_names = []
        if info.get("need_classes"):
            raw = self.edit_classes.text().strip()
            if not raw:
                QMessageBox.warning(
                    self, "缺少类别名称",
                    "YOLO 标注导入需要填写类别名称\n"
                    "格式：cat,dog,person,car  （逗号分隔）"
                )
                return
            class_names = [s.strip() for s in raw.split(",") if s.strip()]

        self._worker = ImportWorker(self.dataset_id, task_type, source, class_names)
        self._worker.finished.connect(self._on_finished)
        self._worker.error.connect(self._on_error)
        self._worker.progress.connect(self.progress_bar.setValue)

        self.progress_bar.setVisible(True)
        self.progress_bar.setRange(0, 0)
        self.info_label.setText("导入中，请稍候...")
        self.btn_import.setEnabled(False)
        self.btn_browse.setEnabled(False)
        self._worker.start()

    def _on_finished(self, count: int):
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(100)
        if count > 0:
            self.info_label.setText(f"✅ 导入成功！共处理 {count} 项数据")
            self.accept()
        else:
            self.info_label.setText("⚠️ 未找到可导入的数据，请检查路径和格式")
        self.btn_import.setEnabled(True)
        self.btn_browse.setEnabled(True)

    def _on_error(self, msg: str):
        self.progress_bar.setVisible(False)
        self.info_label.setText(f"❌ 导入失败: {msg[:200]}")
        self.btn_import.setEnabled(True)
        self.btn_browse.setEnabled(True)
