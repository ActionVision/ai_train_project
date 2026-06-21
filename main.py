"""
YOLO 一站式 AI 平台 — 主入口
"""
import sys
from PySide6.QtWidgets import QApplication, QMessageBox
from PySide6.QtGui import QFont

from config import config
from database import init_db
from ui.main_window import MainWindow


def main():
    # ---- 初始化数据库 ----
    try:
        init_db()
        print("[OK] 数据库初始化成功")
    except Exception as e:
        print(f"[ERROR] 数据库初始化失败: {e}")

    # ---- 启动 Qt 应用 ----
    app = QApplication(sys.argv)
    app.setApplicationName("YOLO AI Platform")
    app.setOrganizationName("YOLOPlatform")

    # 设置默认字体
    font = QFont("Microsoft YaHei", 10)
    app.setFont(font)

    # 创建主窗口
    window = MainWindow()
    window.show()

    # 运行事件循环
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
