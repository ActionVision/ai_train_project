"""
推理结果查看器 — 展示检测框叠加图像
"""
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QScrollArea,
    QTableWidget, QTableWidgetItem, QPushButton
)
from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QPixmap, QFont

from utils.image_utils import cv2_to_qpixmap


class ResultViewer(QWidget):
    """推理结果查看器"""
    export_requested = Signal(dict)  # 导出请求

    def __init__(self, parent=None):
        super().__init__(parent)
        self._current_result = None
        self.setup_ui()

    def setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(8)

        # 头部信息
        self.info_label = QLabel("推理结果将在此显示")
        self.info_label.setStyleSheet("color: #888; font-size: 13px;")
        layout.addWidget(self.info_label)

        # 结果图像
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setStyleSheet("background: #0d0d1a; border: 1px solid #333; border-radius: 4px;")

        self.image_label = QLabel()
        self.image_label.setAlignment(Qt.AlignCenter)
        self.image_label.setMinimumSize(400, 300)
        self.image_label.setStyleSheet("background: transparent;")
        self.scroll.setWidget(self.image_label)
        layout.addWidget(self.scroll, 3)

        # 检测结果表格
        self.detection_table = QTableWidget()
        self.detection_table.setColumnCount(5)
        self.detection_table.setHorizontalHeaderLabels(
            ["类别", "置信度", "x1", "y1", "x2", "y2"]
        )
        self.detection_table.setColumnHidden(5, True)  # actually 5 cols
        self.detection_table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.detection_table.setStyleSheet("""
            QTableWidget {
                background: #1a1a2e; border: 1px solid #333;
                gridline-color: #333; color: #ccc;
            }
            QHeaderView::section { background: #16213e; padding: 3px; }
        """)
        self.detection_table.setMaximumHeight(200)
        layout.addWidget(self.detection_table, 1)

        # 操作按钮
        btn_layout = QHBoxLayout()
        self.btn_export = QPushButton("📤 导出结果 JSON")
        self.btn_export.clicked.connect(self._on_export)
        self.btn_export.setStyleSheet(self._btn_style("#2196F3"))
        self.btn_export.setVisible(False)
        btn_layout.addWidget(self.btn_export)
        btn_layout.addStretch()
        layout.addLayout(btn_layout)

    def show_result(self, result: dict):
        """展示推理结果"""
        self._current_result = result

        if "video_output" in result:
            self.info_label.setText(f"✅ 视频处理完成\n输出: {result['video_output']}")
            self.image_label.clear()
            self.detection_table.setRowCount(0)
            self.btn_export.setVisible(False)
            return

        count = result.get("count", 0)
        self.info_label.setText(
            f"📷 {result.get('image_path', '')}  |  检出: {count} 个目标"
        )

        # 显示标注图像
        annotated = result.get("annotated_img")
        if annotated is not None:
            pix = cv2_to_qpixmap(annotated)
            scaled = pix.scaled(self.image_label.width(), self.image_label.height(),
                                Qt.KeepAspectRatio, Qt.SmoothTransformation)
            self.image_label.setPixmap(scaled)

        # 填充表格
        boxes = result.get("boxes", [])
        self.detection_table.setRowCount(len(boxes))
        for i, (x1, y1, x2, y2, conf, cls_name) in enumerate(boxes):
            self.detection_table.setItem(i, 0, QTableWidgetItem(cls_name))
            self.detection_table.setItem(i, 1, QTableWidgetItem(f"{conf:.3f}"))
            self.detection_table.setItem(i, 2, QTableWidgetItem(str(x1)))
            self.detection_table.setItem(i, 3, QTableWidgetItem(str(y1)))
            self.detection_table.setItem(i, 4, QTableWidgetItem(str(x2)))

        self.btn_export.setVisible(count > 0)

    def clear(self):
        self.image_label.clear()
        self.detection_table.setRowCount(0)
        self.info_label.setText("推理结果将在此显示")
        self.btn_export.setVisible(False)

    def _on_export(self):
        if self._current_result:
            self.export_requested.emit(self._current_result)

    def _btn_style(self, color):
        return f"""
            QPushButton {{
                background-color: {color}; color: white; border: none;
                border-radius: 4px; padding: 6px 14px; font-size: 12px;
            }}
            QPushButton:hover {{ opacity: 0.85; }}
        """
