"""
模型管理引擎 — 注册/版本/导出/对比
"""
import datetime
import json
import shutil
from pathlib import Path
from typing import List, Optional

from config import MODELS_DIR
from db_manager import DBManager
from models.registry import Model, ModelVersion, Experiment, InferenceTask


class ModelManager:
    """模型管理引擎"""

    # ===== 模型 CRUD =====

    @staticmethod
    def get_all_models() -> List[Model]:
        return DBManager.get_all(Model, order_by=Model.updated_at.desc())

    @staticmethod
    def get_model(model_id: int) -> Optional[Model]:
        return DBManager.get_by_id(Model, model_id)

    @staticmethod
    def import_model(file_path: str, name: str = "",
                     model_type: str = "YOLOv8") -> Optional[Model]:
        """导入外部模型文件"""
        src = Path(file_path)
        if not src.exists():
            return None

        dst = MODELS_DIR / src.name
        if dst.exists():
            dst = MODELS_DIR / f"{src.stem}_{datetime.datetime.now().strftime('%m%d%H%M')}{src.suffix}"
        shutil.copy2(file_path, dst)

        if not name:
            name = src.stem

        model = Model(
            name=name,
            model_type=model_type,
            file_path=str(dst),
            status="imported",
        )
        return DBManager.add(model)

    @staticmethod
    def delete_model(model_id: int):
        model = DBManager.get_by_id(Model, model_id)
        if model:
            Path(model.file_path).unlink(missing_ok=True)
            # 删除关联版本文件
            for ver in ModelManager.get_versions(model_id):
                Path(ver.file_path).unlink(missing_ok=True)
            DBManager.delete_by_id(Model, model_id)

    @staticmethod
    def update_model(model_id: int, **kwargs):
        DBManager.update(Model, model_id, **kwargs)

    # ===== 版本管理 =====

    @staticmethod
    def get_versions(model_id: int) -> List[ModelVersion]:
        return DBManager.query(ModelVersion, ModelVersion.model_id == model_id)

    @staticmethod
    def add_version(model_id: int, file_path: str, framework: str = "pytorch",
                    metrics: dict = None) -> ModelVersion:
        """添加新版本"""
        versions = ModelManager.get_versions(model_id)
        next_num = len(versions) + 1

        dst = MODELS_DIR / f"{Path(file_path).stem}_v{next_num}{Path(file_path).suffix}"
        shutil.copy2(file_path, dst)

        ver = ModelVersion(
            model_id=model_id,
            version_number=next_num,
            file_path=str(dst),
            framework=framework,
            metrics=json.dumps(metrics or {}),
        )
        DBManager.add(ver)
        return ver

    @staticmethod
    def set_production(model_id: int, version_id: int):
        """设为生产版本"""
        with DBManager.session() as db:
            db.query(ModelVersion).filter(
                ModelVersion.model_id == model_id
            ).update({"is_production": False})
            db.query(ModelVersion).filter(
                ModelVersion.id == version_id
            ).update({"is_production": True})

    # ===== 模型导出 =====

    @staticmethod
    def export_model(model_id: int, format: str = "onnx") -> Optional[str]:
        """导出模型 (PyTorch → ONNX/TensorRT/OpenVINO)"""
        model = ModelManager.get_model(model_id)
        if not model:
            return None

        from ultralytics import YOLO
        yolo = YOLO(model.file_path)

        export_path = yolo.export(format=format)

        # 更新模型记录
        DBManager.update(Model, model_id, framework=format,
                         file_path=str(export_path),
                         updated_at=datetime.datetime.utcnow())

        return str(export_path)

    # ===== 模型对比 =====

    @staticmethod
    def compare_models(model_ids: List[int]) -> List[dict]:
        """对比多个模型的指标"""
        results = []
        for mid in model_ids:
            m = ModelManager.get_model(mid)
            if m:
                results.append({
                    "id": m.id,
                    "name": m.name,
                    "model_type": m.model_type,
                    "metrics": m.get_metrics(),
                    "class_count": m.num_classes,
                    "status": m.status,
                })
        return results

    # ===== 实验查询 =====

    @staticmethod
    def get_experiments(model_id: int = None) -> List[Experiment]:
        if model_id:
            return DBManager.query(Experiment, Experiment.model_id == model_id)
        return DBManager.get_all(Experiment, order_by=Experiment.id.desc())

    # ===== 统计 =====

    @staticmethod
    def get_stats() -> dict:
        return {
            "total_models": DBManager.count(Model),
            "total_experiments": DBManager.count(Experiment),
            "total_inference": DBManager.count(InferenceTask),
        }
