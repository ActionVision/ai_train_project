"""
数据集、图像、标注 相关 ORM 模型
"""
import datetime
from sqlalchemy import (
    Column, Integer, String, Float, Text, DateTime, ForeignKey, Enum as SAEnum
)
from sqlalchemy.orm import relationship
from database import Base
from utils.constants import AnnotationStatus, AnnotationSource, DatasetFormat


class Dataset(Base):
    __tablename__ = "dataset"

    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String(255), nullable=False, unique=True)
    description = Column(Text, default="")
    format = Column(String(20), default=DatasetFormat.YOLO.value)
    image_count = Column(Integer, default=0)
    label_count = Column(Integer, default=0)
    created_at = Column(DateTime, default=datetime.datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.datetime.utcnow,
                        onupdate=datetime.datetime.utcnow)

    # 关联
    images = relationship("Image", back_populates="dataset", cascade="all, delete-orphan")
    label_classes = relationship("LabelClass", back_populates="dataset", cascade="all, delete-orphan")
    versions = relationship("DatasetVersion", back_populates="dataset", cascade="all, delete-orphan")
    experiments = relationship("Experiment", back_populates="dataset", cascade="all, delete-orphan")

    def to_dict(self):
        return {
            "id": self.id,
            "name": self.name,
            "description": self.description,
            "format": self.format,
            "image_count": self.image_count,
            "label_count": self.label_count,
            "created_at": self.created_at.strftime("%Y-%m-%d %H:%M:%S") if self.created_at else None,
            "updated_at": self.updated_at.strftime("%Y-%m-%d %H:%M:%S") if self.updated_at else None,
        }


class DatasetVersion(Base):
    """数据集版本快照"""
    __tablename__ = "dataset_version"

    id = Column(Integer, primary_key=True, autoincrement=True)
    dataset_id = Column(Integer, ForeignKey("dataset.id"), nullable=False)
    version_tag = Column(String(100), nullable=False)
    file_hash = Column(Text)  # JSON: {filepath: sha256}
    change_summary = Column(String(500), default="")
    created_at = Column(DateTime, default=datetime.datetime.utcnow)

    dataset = relationship("Dataset", back_populates="versions")


class LabelClass(Base):
    """标签类别"""
    __tablename__ = "label_class"

    id = Column(Integer, primary_key=True, autoincrement=True)
    dataset_id = Column(Integer, ForeignKey("dataset.id"), nullable=False)
    name = Column(String(100), nullable=False)
    color = Column(String(7), default="#FF0000")  # hex color
    sort_order = Column(Integer, default=0)

    dataset = relationship("Dataset", back_populates="label_classes")

    def to_dict(self):
        return {
            "id": self.id,
            "name": self.name,
            "color": self.color,
            "sort_order": self.sort_order,
        }


class Image(Base):
    """图像记录"""
    __tablename__ = "image"

    id = Column(Integer, primary_key=True, autoincrement=True)
    dataset_id = Column(Integer, ForeignKey("dataset.id"), nullable=False)
    filename = Column(String(500), nullable=False)
    width = Column(Integer, default=0)
    height = Column(Integer, default=0)
    file_path = Column(String(1000), nullable=False)
    annotation_status = Column(String(20), default=AnnotationStatus.UNLABELED.value)
    created_at = Column(DateTime, default=datetime.datetime.utcnow)

    dataset = relationship("Dataset", back_populates="images")
    annotations = relationship("Annotation", back_populates="image", cascade="all, delete-orphan")

    def to_dict(self):
        try:
            ac = len(self.annotations) if self.annotations is not None else 0
        except Exception:
            ac = 0
        return {
            "id": self.id,
            "dataset_id": self.dataset_id,
            "filename": self.filename,
            "width": self.width,
            "height": self.height,
            "file_path": self.file_path,
            "annotation_status": self.annotation_status,
            "annotation_count": ac,
            "created_at": self.created_at.strftime("%Y-%m-%d %H:%M:%S") if self.created_at else None,
        }


class Annotation(Base):
    """标注数据 — 支持多种形状类型"""
    __tablename__ = "annotation"

    id = Column(Integer, primary_key=True, autoincrement=True)
    image_id = Column(Integer, ForeignKey("image.id"), nullable=False)
    class_name = Column(String(100), nullable=False)
    shape_type = Column(String(20), default="rectangle")  # rectangle/polygon/circle/line/point
    # 矩形用归一化坐标 (cx,cy,w,h) — 向后兼容
    cx = Column(Float, default=0.0)
    cy = Column(Float, default=0.0)
    width = Column(Float, default=0.0)
    height = Column(Float, default=0.0)
    # 复杂形状数据 JSON: [{x,y},...] for polygon, [{x,y},{x,y}] for line, {cx,cy,r} for circle
    shape_data = Column(Text, default="{}")
    confidence = Column(Float, default=1.0)
    source = Column(String(10), default=AnnotationSource.MANUAL.value)
    created_at = Column(DateTime, default=datetime.datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.datetime.utcnow,
                        onupdate=datetime.datetime.utcnow)

    image = relationship("Image", back_populates="annotations")

    def to_dict(self):
        import json as _json
        return {
            "id": self.id,
            "image_id": self.image_id,
            "class_name": self.class_name,
            "shape_type": self.shape_type,
            "cx": self.cx,
            "cy": self.cy,
            "width": self.width,
            "height": self.height,
            "shape_data": _json.loads(self.shape_data) if isinstance(self.shape_data, str) else self.shape_data,
            "confidence": self.confidence,
            "source": self.source,
        }

    def to_pixel(self, img_w: int, img_h: int) -> dict:
        """将归一化坐标转为像素坐标"""
        x1 = (self.cx - self.width / 2) * img_w
        y1 = (self.cy - self.height / 2) * img_h
        x2 = (self.cx + self.width / 2) * img_w
        y2 = (self.cy + self.height / 2) * img_h
        return {"x1": x1, "y1": y1, "x2": x2, "y2": y2}
