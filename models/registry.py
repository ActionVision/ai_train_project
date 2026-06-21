"""
模型注册、实验、推理任务 相关 ORM 模型
"""
import datetime
import json
from sqlalchemy import (
    Column, Integer, String, Float, Text, DateTime, ForeignKey, Boolean, JSON
)
from sqlalchemy.orm import relationship
from database import Base
from utils.constants import ExperimentStatus, ModelStatus


class Model(Base):
    """模型注册记录"""
    __tablename__ = "model"

    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String(255), nullable=False)
    description = Column(Text, default="")
    model_type = Column(String(50), default="YOLOv8")  # YOLOv8/YOLOv11/YOLOv12
    framework = Column(String(20), default="pytorch")  # pytorch/onnx/tensorrt
    file_path = Column(String(1000), nullable=False)  # 模型文件路径
    input_size = Column(Integer, default=640)
    num_classes = Column(Integer, default=0)
    class_names = Column(Text, default="[]")  # JSON: ["cat", "dog", ...]
    metrics = Column(Text, default="{}")  # JSON: {mAP50, mAP50-95, precision, recall}
    status = Column(String(20), default=ModelStatus.TRAINED.value)
    created_at = Column(DateTime, default=datetime.datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.datetime.utcnow,
                        onupdate=datetime.datetime.utcnow)

    versions = relationship("ModelVersion", back_populates="model", cascade="all, delete-orphan")
    experiments = relationship("Experiment", back_populates="model")
    inference_tasks = relationship("InferenceTask", back_populates="model")

    def get_class_names(self) -> list:
        return json.loads(self.class_names)

    def get_metrics(self) -> dict:
        return json.loads(self.metrics)

    def to_dict(self):
        try:
            vc = len(self.versions) if self.versions is not None else 0
        except Exception:
            vc = 0
        return {
            "id": self.id,
            "name": self.name,
            "description": self.description,
            "model_type": self.model_type,
            "framework": self.framework,
            "file_path": self.file_path,
            "input_size": self.input_size,
            "num_classes": self.num_classes,
            "class_names": self.get_class_names(),
            "metrics": self.get_metrics(),
            "status": self.status,
            "version_count": vc,
            "created_at": self.created_at.strftime("%Y-%m-%d %H:%M:%S") if self.created_at else None,
        }


class ModelVersion(Base):
    """模型版本"""
    __tablename__ = "model_version"

    id = Column(Integer, primary_key=True, autoincrement=True)
    model_id = Column(Integer, ForeignKey("model.id"), nullable=False)
    version_number = Column(Integer, nullable=False)
    file_path = Column(String(1000), nullable=False)
    framework = Column(String(20), default="pytorch")
    metrics = Column(Text, default="{}")  # JSON
    changelog = Column(String(500), default="")
    is_production = Column(Boolean, default=False)
    created_at = Column(DateTime, default=datetime.datetime.utcnow)

    model = relationship("Model", back_populates="versions")

    def get_metrics(self) -> dict:
        return json.loads(self.metrics)


class Experiment(Base):
    """训练实验记录"""
    __tablename__ = "experiment"

    id = Column(Integer, primary_key=True, autoincrement=True)
    model_id = Column(Integer, ForeignKey("model.id"), nullable=True)  # 可为空（新建训练）
    dataset_id = Column(Integer, ForeignKey("dataset.id"), nullable=False)
    name = Column(String(255), default="")
    status = Column(String(20), default=ExperimentStatus.QUEUED.value)
    config = Column(Text, default="{}")  # JSON: {epochs, batch_size, imgsz, lr, ...}
    metrics_history = Column(Text, default="[]")  # JSON: [{epoch, mAP50, ...}, ...]
    log_path = Column(String(1000), default="")
    start_time = Column(DateTime, nullable=True)
    end_time = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=datetime.datetime.utcnow)

    model = relationship("Model", back_populates="experiments")
    dataset = relationship("Dataset", back_populates="experiments")

    def get_config(self) -> dict:
        return json.loads(self.config)

    def get_metrics_history(self) -> list:
        return json.loads(self.metrics_history)

    def to_dict(self):
        return {
            "id": self.id,
            "model_id": self.model_id,
            "dataset_id": self.dataset_id,
            "name": self.name,
            "status": self.status,
            "config": self.get_config(),
            "metrics_history": self.get_metrics_history(),
            "start_time": self.start_time.strftime("%Y-%m-%d %H:%M:%S") if self.start_time else None,
            "end_time": self.end_time.strftime("%Y-%m-%d %H:%M:%S") if self.end_time else None,
            "created_at": self.created_at.strftime("%Y-%m-%d %H:%M:%S") if self.created_at else None,
        }


class InferenceTask(Base):
    """推理任务记录"""
    __tablename__ = "inference_task"

    id = Column(Integer, primary_key=True, autoincrement=True)
    model_id = Column(Integer, ForeignKey("model.id"), nullable=False)
    source_type = Column(String(10), nullable=False)  # image/video/folder
    source_path = Column(String(1000), nullable=False)
    output_path = Column(String(1000), default="")
    conf_threshold = Column(Float, default=0.25)
    iou_threshold = Column(Float, default=0.45)
    status = Column(String(20), default="completed")
    result_count = Column(Integer, default=0)
    created_at = Column(DateTime, default=datetime.datetime.utcnow)

    model = relationship("Model", back_populates="inference_tasks")

    def to_dict(self):
        return {
            "id": self.id,
            "model_id": self.model_id,
            "source_type": self.source_type,
            "source_path": self.source_path,
            "output_path": self.output_path,
            "conf_threshold": self.conf_threshold,
            "iou_threshold": self.iou_threshold,
            "status": self.status,
            "result_count": self.result_count,
            "created_at": self.created_at.strftime("%Y-%m-%d %H:%M:%S") if self.created_at else None,
        }
