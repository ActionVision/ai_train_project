"""
常量定义
"""
from enum import Enum


class AnnotationStatus(str, Enum):
    UNLABELED = "unlabeled"        # 未标注
    AUTO_LABELED = "auto_labeled"  # 自动标注
    REVIEWED = "reviewed"          # 人工审核


class AnnotationSource(str, Enum):
    AUTO = "auto"
    MANUAL = "manual"


class ExperimentStatus(str, Enum):
    QUEUED = "queued"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    STOPPED = "stopped"


class ModelStatus(str, Enum):
    TRAINING = "training"
    TRAINED = "trained"
    EXPORTED = "exported"
    DEPLOYED = "deployed"


class DatasetFormat(str, Enum):
    YOLO = "YOLO"
    COCO = "COCO"
    VOC = "VOC"
    CUSTOM = "CUSTOM"


class InferenceSourceType(str, Enum):
    IMAGE = "image"
    VIDEO = "video"
    FOLDER = "folder"
