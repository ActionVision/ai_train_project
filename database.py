"""
数据库引擎和 Session 管理
"""
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, DeclarativeBase
from config import config


class Base(DeclarativeBase):
    pass


# SQLite 引擎 (check_same_thread=False 允许多线程访问)
engine = create_engine(
    f"sqlite:///{config.db_path}",
    echo=False,
    connect_args={"check_same_thread": False}
)

# Session 工厂
SessionLocal = sessionmaker(bind=engine, autocommit=False, autoflush=False)


def init_db():
    """初始化数据库 (创建所有表)"""
    from models.dataset import Dataset, DatasetVersion, Image, Annotation, LabelClass  # noqa
    from models.registry import Model, ModelVersion, Experiment, InferenceTask  # noqa
    Base.metadata.create_all(bind=engine)
