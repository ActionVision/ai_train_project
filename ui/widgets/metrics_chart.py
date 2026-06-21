"""
训练指标图表 — matplotlib 嵌入 PySide6
"""
from PySide6.QtWidgets import QWidget, QVBoxLayout
import matplotlib
matplotlib.use('QtAgg')
from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg as FigureCanvas
from matplotlib.figure import Figure

# 中文字体
matplotlib.rcParams['font.sans-serif'] = ['Microsoft YaHei', 'SimHei', 'DejaVu Sans']
matplotlib.rcParams['axes.unicode_minus'] = False


class MetricsChart(QWidget):
    """实时训练指标折线图"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._epochs = []
        self._losses = []
        self._map50s = []
        self._map50_95s = []

        self.setup_ui()

    def setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)

        self.figure = Figure(figsize=(6, 3.5), dpi=100, facecolor='#0f0f23')
        self.canvas = FigureCanvas(self.figure)

        # 两个子图: loss + mAP
        self.ax_loss = self.figure.add_subplot(1, 2, 1)
        self.ax_map = self.figure.add_subplot(1, 2, 2)

        for ax in [self.ax_loss, self.ax_map]:
            ax.set_facecolor('#1a1a2e')
            ax.tick_params(colors='#888', labelsize=8)
            ax.spines['bottom'].set_color('#333')
            ax.spines['top'].set_color('#333')
            ax.spines['left'].set_color('#333')
            ax.spines['right'].set_color('#333')
            ax.grid(True, alpha=0.2, color='#555')

        self.ax_loss.set_title('Loss', color='#e0e0e0', fontsize=10)
        self.ax_map.set_title('mAP', color='#e0e0e0', fontsize=10)
        self.ax_map.legend(loc='lower right', fontsize=8,
                           facecolor='#1a1a2e', edgecolor='#333',
                           labelcolor='#e0e0e0')

        self.figure.tight_layout(pad=2)
        layout.addWidget(self.canvas)

    def add_epoch(self, info: dict):
        """添加一个 epoch 的数据"""
        epoch = info.get("epoch", 0)
        loss = info.get("train_loss", 0)
        map50 = info.get("mAP50", 0)
        map50_95 = info.get("mAP50_95", 0)

        self._epochs.append(epoch)
        self._losses.append(loss)
        self._map50s.append(map50)
        self._map50_95s.append(map50_95)

        self._redraw()

    def _redraw(self):
        self.ax_loss.clear()
        self.ax_map.clear()

        self.ax_loss.set_facecolor('#1a1a2e')
        self.ax_map.set_facecolor('#1a1a2e')

        self.ax_loss.plot(self._epochs, self._losses, color='#e94560', linewidth=1.5)
        self.ax_loss.set_title('Train Loss', color='#e0e0e0', fontsize=10)
        self.ax_loss.grid(True, alpha=0.2, color='#555')

        if self._map50s and any(m > 0 for m in self._map50s):
            self.ax_map.plot(self._epochs, self._map50s, color='#4CAF50',
                             linewidth=1.5, label='mAP50')
        if self._map50_95s and any(m > 0 for m in self._map50_95s):
            self.ax_map.plot(self._epochs, self._map50_95s, color='#2196F3',
                             linewidth=1.5, label='mAP50-95')
        self.ax_map.set_title('mAP Metrics', color='#e0e0e0', fontsize=10)
        self.ax_map.grid(True, alpha=0.2, color='#555')
        self.ax_map.legend(loc='lower right', fontsize=8,
                           facecolor='#1a1a2e', edgecolor='#333', labelcolor='#e0e0e0')

        self.canvas.draw()

    def clear(self):
        self._epochs.clear()
        self._losses.clear()
        self._map50s.clear()
        self._map50_95s.clear()
        self.ax_loss.clear()
        self.ax_map.clear()
        self.canvas.draw()
