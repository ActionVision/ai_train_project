"""
模型管理页面 — 注册/版本/导出/对比
"""
import json
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QListWidget, QListWidgetItem, QTabWidget, QTableWidget,
    QTableWidgetItem, QFileDialog, QMessageBox, QFrame,
    QInputDialog, QSplitter
)
from PySide6.QtCore import Qt
from PySide6.QtGui import QFont

from engines.model_manager import ModelManager
from ui.widgets.model_compare import ModelCompare


class ModelPage(QWidget):
    """模型管理页面"""

    def __init__(self, main_window=None, parent=None):
        super().__init__(parent)
        self._main_window = main_window
        self._current_model_id = None
        self.setup_ui()

    def setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(15, 15, 15, 15)
        layout.setSpacing(10)

        # 标题
        header = QHBoxLayout()
        title = QLabel("📦  模型管理")
        title.setFont(QFont("Microsoft YaHei", 18, QFont.Bold))
        title.setStyleSheet("color: #e94560;")
        header.addWidget(title)
        header.addStretch()

        self.btn_import = QPushButton("📥 导入模型")
        self.btn_import.clicked.connect(self._import_model)
        self.btn_import.setStyleSheet(self._btn_style("#4CAF50"))
        header.addWidget(self.btn_import)

        self.btn_export = QPushButton("📤 导出 ONNX")
        self.btn_export.clicked.connect(self._export_onnx)
        self.btn_export.setEnabled(False)
        self.btn_export.setStyleSheet(self._btn_style("#FF9800"))
        header.addWidget(self.btn_export)

        self.btn_delete = QPushButton("🗑️ 删除")
        self.btn_delete.clicked.connect(self._delete_model)
        self.btn_delete.setEnabled(False)
        self.btn_delete.setStyleSheet(self._btn_style("#f44336"))
        header.addWidget(self.btn_delete)
        layout.addLayout(header)

        # 主区域
        splitter = QSplitter(Qt.Horizontal)

        # 左侧：模型列表
        left = QFrame()
        left.setStyleSheet("background-color: #1a1a2e; border-radius: 8px;")
        left_layout = QVBoxLayout(left)
        left_layout.addWidget(QLabel("📋 已注册模型"))

        self.model_list = QListWidget()
        self.model_list.currentRowChanged.connect(self._on_model_selected)
        self.model_list.setStyleSheet("""
            QListWidget { background: transparent; border: 1px solid #333; border-radius: 4px; }
            QListWidget::item { padding: 10px; border-radius: 4px; margin: 2px 4px; }
            QListWidget::item:selected { background-color: #e94560; }
            QListWidget::item:hover:!selected { background-color: #16213e; }
        """)
        left_layout.addWidget(self.model_list)
        splitter.addWidget(left)

        # 右侧：详情
        right = QTabWidget()
        right.setStyleSheet("""
            QTabWidget::pane { background: #16213e; border: 1px solid #333; }
            QTabBar::tab { background: #1a1a2e; color: #888; padding: 8px 16px; }
            QTabBar::tab:selected { background: #16213e; color: #e94560; font-weight: bold; }
        """)

        # Tab 1: 模型详情
        self.detail_frame = QFrame()
        self.detail_frame.setStyleSheet("background-color: #16213e;")
        detail_layout = QVBoxLayout(self.detail_frame)
        self.detail_label = QLabel("选择一个模型查看详情")
        self.detail_label.setAlignment(Qt.AlignTop)
        self.detail_label.setWordWrap(True)
        self.detail_label.setStyleSheet("color: #e0e0e0; font-size: 13px; padding: 10px;")
        self.detail_label.setMinimumWidth(400)
        detail_layout.addWidget(self.detail_label)
        detail_layout.addStretch()
        right.addTab(self.detail_frame, "📋 详情")

        # Tab 2: 版本列表
        self.version_table = QTableWidget()
        self.version_table.setColumnCount(5)
        self.version_table.setHorizontalHeaderLabels(
            ["版本号", "框架", "mAP50", "mAP50-95", "生产版本"]
        )
        self.version_table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.version_table.setStyleSheet("""
            QTableWidget { background: #1a1a2e; border: 1px solid #333; gridline-color: #333; }
            QHeaderView::section { background: #16213e; color: #888; padding: 3px; }
        """)
        right.addTab(self.version_table, "📦 版本")

        # Tab 3: 模型对比
        self.compare_panel = ModelCompare()
        right.addTab(self.compare_panel, "📊 对比")

        splitter.addWidget(right)
        splitter.setSizes([220, 700])
        layout.addWidget(splitter)

        self._refresh()

    def showEvent(self, event):
        super().showEvent(event)
        self._refresh()

    # ===== 数据刷新 =====

    def _refresh(self):
        self.model_list.clear()
        for m in ModelManager.get_all_models():
            if m:
                status_icon = {"trained": "🟢", "imported": "⚪", "exported": "🔵"}
                icon = status_icon.get(m.status, "⚪")
                text = f"{icon} {m.name}\n  [{m.model_type}] classes={m.num_classes}"
                item = QListWidgetItem(text)
                item.setData(Qt.UserRole, m.id)
                self.model_list.addItem(item)

        if self.model_list.count() == 0:
            self.model_list.addItem(QListWidgetItem("（暂无模型）"))

    def _on_model_selected(self, row: int):
        if row < 0:
            return
        item = self.model_list.item(row)
        model_id = item.data(Qt.UserRole)
        if model_id is None:
            return

        self._current_model_id = model_id
        self.btn_export.setEnabled(True)
        self.btn_delete.setEnabled(True)

        model = ModelManager.get_model(model_id)
        if not model:
            return

        metrics = model.get_metrics()
        detail_text = f"""
        <h3>📋 {model.name}</h3>
        <table style="width:100%; color:#e0e0e0; font-size:13px;">
        <tr><td>类型:</td><td><b>{model.model_type}</b></td></tr>
        <tr><td>框架:</td><td>{model.framework}</td></tr>
        <tr><td>类别数:</td><td><b>{model.num_classes}</b></td></tr>
        <tr><td>输入尺寸:</td><td>{model.input_size}</td></tr>
        <tr><td>状态:</td><td>{model.status}</td></tr>
        <tr><td>创建时间:</td><td>{model.created_at.strftime('%Y-%m-%d %H:%M') if model.created_at else 'N/A'}</td></tr>
        </table>
        <br><h4>📊 指标:</h4>
        <table style="width:100%; color:#e0e0e0; font-size:13px;">
        <tr><td>mAP50:</td><td><b style="color:#4CAF50;">{metrics.get('mAP50', 'N/A')}</b></td></tr>
        <tr><td>mAP50-95:</td><td><b style="color:#2196F3;">{metrics.get('mAP50_95', 'N/A')}</b></td></tr>
        <tr><td>best_mAP50:</td><td>{metrics.get('best_mAP50', 'N/A')}</td></tr>
        <tr><td>best_mAP50-95:</td><td>{metrics.get('best_mAP50_95', 'N/A')}</td></tr>
        </table>
        <br><h4>🏷️ 类别:</h4>
        <p>{', '.join(model.get_class_names())}</p>
        """
        self.detail_label.setText(detail_text)

        # 刷新版本表
        self._refresh_versions(model_id)

    def _refresh_versions(self, model_id: int):
        versions = ModelManager.get_versions(model_id)
        self.version_table.setRowCount(len(versions))
        for i, v in enumerate(sorted(versions, key=lambda x: x.version_number)):
            m = json.loads(v.metrics) if isinstance(v.metrics, str) else v.metrics
            self.version_table.setItem(i, 0, QTableWidgetItem(str(v.version_number)))
            self.version_table.setItem(i, 1, QTableWidgetItem(v.framework))
            self.version_table.setItem(i, 2, QTableWidgetItem(str(m.get('mAP50', '-'))))
            self.version_table.setItem(i, 3, QTableWidgetItem(str(m.get('mAP50_95', '-'))))
            self.version_table.setItem(i, 4, QTableWidgetItem("✅" if v.is_production else ""))

    # ===== 操作 =====

    def _import_model(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "选择模型文件", "", "模型文件 (*.pt *.onnx);;所有文件 (*.*)"
        )
        if not path:
            return
        name, ok = QInputDialog.getText(self, "模型名称", "模型名称:")
        if ok:
            model = ModelManager.import_model(path, name.strip() if name.strip() else "")
            if model:
                self._refresh()
                QMessageBox.information(self, "成功", f"模型已导入:\n{model.name}")

    def _export_onnx(self):
        if self._current_model_id is None:
            return
        try:
            path = ModelManager.export_model(self._current_model_id, "onnx")
            self._refresh()
            QMessageBox.information(self, "导出成功", f"ONNX 模型:\n{path}")
        except Exception as e:
            QMessageBox.critical(self, "导出失败", str(e)[-400:])

    def _delete_model(self):
        if self._current_model_id is None:
            return
        model = ModelManager.get_model(self._current_model_id)
        reply = QMessageBox.question(self, "确认", f"删除模型「{model.name}」？")
        if reply == QMessageBox.Yes:
            ModelManager.delete_model(self._current_model_id)
            self._current_model_id = None
            self._refresh()
            self.detail_label.setText("选择一个模型查看详情")
            self.btn_export.setEnabled(False)
            self.btn_delete.setEnabled(False)

    def _btn_style(self, color):
        return f"""
            QPushButton {{
                background-color: {color}; color: white; border: none;
                border-radius: 6px; padding: 8px 16px; font-size: 13px; font-weight: bold;
            }}
            QPushButton:hover {{ opacity: 0.85; }}
            QPushButton:disabled {{ background-color: #444; color: #777; }}
        """
