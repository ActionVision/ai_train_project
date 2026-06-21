"""
全局配置管理
"""
from pathlib import Path
from dataclasses import dataclass, field
from typing import Optional


# 项目根目录
ROOT_DIR = Path(__file__).parent
DATA_DIR = ROOT_DIR / "data"
DATASETS_DIR = DATA_DIR / "datasets"
MODELS_DIR = DATA_DIR / "models"
EXPORTS_DIR = DATA_DIR / "exports"
EXPERIMENTS_DIR = DATA_DIR / "experiments"

# 确保数据目录存在
for d in [DATA_DIR, DATASETS_DIR, MODELS_DIR, EXPORTS_DIR, EXPERIMENTS_DIR]:
    d.mkdir(parents=True, exist_ok=True)


@dataclass
class AppConfig:
    """应用全局配置"""
    # 数据库
    db_path: str = str(ROOT_DIR / "data" / "platform.db")

    # 默认训练参数
    default_epochs: int = 100
    default_batch_size: int = 16
    default_image_size: int = 640
    default_learning_rate: float = 0.01
    default_optimizer: str = "auto"  # auto / SGD / Adam / AdamW
    default_device: str = "auto"  # auto / cpu / 0 / 0,1

    # 默认推理参数
    default_conf_threshold: float = 0.25
    default_iou_threshold: float = 0.45

    # UI 配置
    window_title: str = "YOLO 一站式 AI 平台"
    window_width: int = 1400
    window_height: int = 900
    sidebar_width: int = 200
    thumbnail_size: int = 120

    # 支持的模型类型
    supported_model_types: list = field(default_factory=lambda: [
        "YOLOv8", "YOLOv11", "YOLOv12"
    ])

    # 支持的导出格式
    supported_export_formats: list = field(default_factory=lambda: [
        "ONNX", "TensorRT", "OpenVINO", "CoreML", "TFLite"
    ])

    # 支持的标注格式
    supported_label_formats: list = field(default_factory=lambda: [
        "YOLO", "COCO", "VOC"
    ])


# 全局单例
config = AppConfig()
