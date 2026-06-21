"""
训练进度监控控件
"""
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QProgressBar,
    QTableWidget, QTableWidgetItem, QTextEdit, QPushButton
)
from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QFont, QColor


class TrainingMonitor(QWidget):
    """实时训练进度监控"""
    stop_requested = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setup_ui()

    def setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(8)

        # 进度条
        progress_layout = QHBoxLayout()
        self.status_label = QLabel("等待训练...")
        self.status_label.setFont(QFont("Microsoft YaHei", 10))
        self.status_label.setStyleSheet("color: #888;")
        progress_layout.addWidget(self.status_label)
        progress_layout.addStretch()

        self.btn_stop = QPushButton("⏹ 停止")
        self.btn_stop.clicked.connect(lambda: self.stop_requested.emit())
        self.btn_stop.setStyleSheet(
            "background: #f44336; color: white; padding: 5px 12px; border-radius: 4px;"
        )
        self.btn_stop.setVisible(False)
        progress_layout.addWidget(self.btn_stop)
        layout.addLayout(progress_layout)

        self.progress_bar = QProgressBar()
        self.progress_bar.setStyleSheet(
            "QProgressBar { border: none; background: #333; border-radius: 4px; height: 20px; }"
            "QProgressBar::chunk { background: qlineargradient(x1:0,y1:0,x2:1,y2:0,"
            "  stop:0 #e94560, stop:1 #4CAF50); border-radius: 4px; }"
        )
        layout.addWidget(self.progress_bar)

        # 当前指标
        info_layout = QHBoxLayout()
        info_layout.setSpacing(20)
        self.epoch_label = QLabel("Epoch: -/-")
        self.epoch_label.setStyleSheet("color: #e0e0e0; font-size: 13px;")
        self.loss_label = QLabel("Loss: -")
        self.loss_label.setStyleSheet("color: #e0e0e0; font-size: 13px;")
        self.map_label = QLabel("mAP50: -")
        self.map_label.setStyleSheet("color: #4CAF50; font-size: 13px; font-weight: bold;")
        self.map95_label = QLabel("mAP50-95: -")
        self.map95_label.setStyleSheet("color: #2196F3; font-size: 13px; font-weight: bold;")

        info_layout.addWidget(self.epoch_label)
        info_layout.addWidget(self.loss_label)
        info_layout.addWidget(self.map_label)
        info_layout.addWidget(self.map95_label)
        info_layout.addStretch()
        layout.addLayout(info_layout)

        # 历史记录表
        self.metrics_table = QTableWidget()
        self.metrics_table.setColumnCount(5)
        self.metrics_table.setHorizontalHeaderLabels(
            ["Epoch", "Train Loss", "mAP50", "mAP50-95", "Status"]
        )
        self.metrics_table.setStyleSheet("""
            QTableWidget {
                background: #1a1a2e; border: 1px solid #333; border-radius: 4px;
                gridline-color: #333; color: #ccc;
            }
            QHeaderView::section {
                background: #16213e; color: #888; padding: 4px;
                border: none; border-bottom: 1px solid #333;
            }
        """)
        self.metrics_table.horizontalHeader().setStretchLastSection(True)
        self.metrics_table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.metrics_table.setSelectionBehavior(QTableWidget.SelectRows)
        layout.addWidget(self.metrics_table)

        # 日志
        self.log_text = QTextEdit()
        self.log_text.setReadOnly(True)
        self.log_text.setMaximumHeight(80)
        self.log_text.setStyleSheet(
            "background: #0d0d1a; color: #888; border: 1px solid #333;"
            "border-radius: 4px; font-family: Consolas; font-size: 10px;"
        )
        layout.addWidget(self.log_text)

    def set_running(self, running: bool):
        self.btn_stop.setVisible(running)
        if running:
            self.status_label.setText("🔴 训练中...")
            self.status_label.setStyleSheet("color: #e94560; font-weight: bold;")
        else:
            self.status_label.setText("🟢 就绪")
            self.status_label.setStyleSheet("color: #4CAF50; font-weight: bold;")

    def on_epoch_update(self, info: dict):
        """收到 epoch 更新"""
        epoch = info.get("epoch", 0)
        total = info.get("total_epochs", 0)
        train_loss = info.get("train_loss", 0)
        mAP50 = info.get("mAP50", 0)
        mAP50_95 = info.get("mAP50_95", 0)

        self.progress_bar.setRange(0, total)
        self.progress_bar.setValue(epoch)
        self.epoch_label.setText(f"Epoch: {epoch}/{total}")
        self.loss_label.setText(f"Loss: {train_loss:.4f}")
        self.map_label.setText(f"mAP50: {mAP50:.4f}")
        self.map95_label.setText(f"mAP50-95: {mAP50_95:.4f}")

        # 追加到表格
        row = self.metrics_table.rowCount()
        self.metrics_table.insertRow(row)
        self.metrics_table.setItem(row, 0, QTableWidgetItem(str(epoch)))
        self.metrics_table.setItem(row, 1, QTableWidgetItem(f"{train_loss:.4f}"))
        self.metrics_table.setItem(row, 2, QTableWidgetItem(f"{mAP50:.4f}"))
        self.metrics_table.setItem(row, 3, QTableWidgetItem(f"{mAP50_95:.4f}"))

        status = "🟢" if mAP50 > 0.5 else ("🟡" if mAP50 > 0.3 else "🔴")
        self.metrics_table.setItem(row, 4, QTableWidgetItem(status))

        self.metrics_table.scrollToBottom()

    def append_log(self, msg: str):
        self.log_text.append(msg)

    def clear(self):
        self.progress_bar.setValue(0)
        self.metrics_table.setRowCount(0)
        self.log_text.clear()
        self.epoch_label.setText("Epoch: -/-")
        self.loss_label.setText("Loss: -")
        self.map_label.setText("mAP50: -")
        self.map95_label.setText("mAP50-95: -")
