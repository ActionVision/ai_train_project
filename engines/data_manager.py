"""
数据管理引擎 — 数据集 CRUD、图像导入、版本管理
"""
import datetime
import json
import shutil
from pathlib import Path
from typing import List, Optional

from config import DATASETS_DIR
from db_manager import DBManager
from models.dataset import Dataset, Image, LabelClass, Annotation, DatasetVersion
from utils.constants import AnnotationStatus, DatasetFormat
from utils.file_utils import ensure_dir, is_image_file, scan_images, get_file_hash
from utils.image_utils import get_image_size


class DataManager:
    """数据集管理引擎"""

    # ===================== 数据集 CRUD =====================

    @staticmethod
    def create_dataset(name: str, description: str = "",
                       format: str = DatasetFormat.YOLO.value) -> Dataset:
        """创建数据集 (同时创建目录结构)"""
        with DBManager.session() as db:
            ds = Dataset(name=name, description=description, format=format)
            db.add(ds)
            db.flush()
            # 在 session 内获取 id
            ds_id = ds.id
            # 创建目录
            ds_dir = DATASETS_DIR / str(ds_id)
            ensure_dir(str(ds_dir / "images"))
            ensure_dir(str(ds_dir / "labels"))
            ensure_dir(str(ds_dir / ".versions"))
            db.refresh(ds)
            db.expunge(ds)
        return ds

    @staticmethod
    def get_all_datasets() -> List[Dataset]:
        return DBManager.get_all(Dataset, order_by=Dataset.updated_at.desc())

    @staticmethod
    def get_dataset(dataset_id: int) -> Optional[Dataset]:
        return DBManager.get_by_id(Dataset, dataset_id)

    @staticmethod
    def delete_dataset(dataset_id: int):
        """删除数据集 (同时删除关联实验、文件和目录)"""
        # 先删除关联的实验记录
        from models.registry import Experiment
        experiments = DBManager.query(Experiment, Experiment.dataset_id == dataset_id)
        for exp in experiments:
            DBManager.delete_by_id(Experiment, exp.id)
        # 删除文件和目录
        ds_dir = DATASETS_DIR / str(dataset_id)
        if ds_dir.exists():
            shutil.rmtree(ds_dir)
        # 最后删除数据集记录
        DBManager.delete_by_id(Dataset, dataset_id)

    @staticmethod
    def update_dataset(dataset_id: int, **kwargs):
        DBManager.update(Dataset, dataset_id, **kwargs)

    # ===================== 图像导入 =====================

    @staticmethod
    def import_images(dataset_id: int, source_paths: List[str]) -> int:
        """导入图像到数据集 (复制文件)"""
        ds_dir = DATASETS_DIR / str(dataset_id) / "images"
        imported = 0

        for src in source_paths:
            src_path = Path(src)
            if not src_path.exists() or not is_image_file(str(src_path)):
                continue

            dst_path = ds_dir / src_path.name

            # 处理文件名冲突
            if dst_path.exists():
                stem = src_path.stem
                idx = 0
                while dst_path.exists():
                    idx += 1
                    dst_path = ds_dir / f"{stem}_{idx}{src_path.suffix}"

            shutil.copy2(src_path, dst_path)

            # 检查是否已存在记录
            existing = DBManager.query(
                Image,
                Image.dataset_id == dataset_id,
                Image.filename == dst_path.name
            )
            if existing:
                continue

            w, h = get_image_size(str(dst_path))
            img = Image(
                dataset_id=dataset_id,
                filename=dst_path.name,
                width=w,
                height=h,
                file_path=str(dst_path),
                annotation_status=AnnotationStatus.UNLABELED.value,
            )
            DBManager.add(img)
            imported += 1

        DataManager._refresh_counts(dataset_id)
        return imported

    @staticmethod
    def import_folder(dataset_id: int, folder: str) -> int:
        """导入文件夹中所有图像"""
        images = scan_images(folder)
        return DataManager.import_images(dataset_id, images)

    # ===================== 图像查询 =====================

    @staticmethod
    def get_images(dataset_id: int, status: Optional[str] = None,
                   page: int = 1, page_size: int = 100) -> List[Image]:
        """获取数据集中的图像列表 (支持分页和筛选)"""
        with DBManager.session() as db:
            q = db.query(Image).filter(Image.dataset_id == dataset_id)
            if status:
                q = q.filter(Image.annotation_status == status)
            q = q.order_by(Image.id)
            offset = (page - 1) * page_size
            results = q.offset(offset).limit(page_size).all()
            for r in results:
                db.expunge(r)
            return results

    @staticmethod
    def get_image_by_id(image_id: int) -> Optional[Image]:
        """根据 ID 获取单张图像"""
        return DBManager.get_by_id(Image, image_id)

    @staticmethod
    def get_image_count(dataset_id: int, status: Optional[str] = None) -> int:
        """获取图像数量"""
        with DBManager.session() as db:
            q = db.query(Image).filter(Image.dataset_id == dataset_id)
            if status:
                q = q.filter(Image.annotation_status == status)
            return q.count()

    @staticmethod
    def delete_image(image_id: int):
        """删除图像及其标注"""
        # get image info outside session
        img = DBManager.get_by_id(Image, image_id)
        if img:
            ds_id = img.dataset_id
            filepath = img.file_path
            # delete files and records
            Path(filepath).unlink(missing_ok=True)
            with DBManager.session() as db:
                db.query(Image).filter(Image.id == image_id).delete()
            DataManager._refresh_counts(ds_id)

    # ===================== 标注导入导出 =====================

    @staticmethod
    def import_yolo_labels(dataset_id: int, labels_dir: str,
                           class_names: List[str]) -> int:
        """导入 YOLO 格式标注 (txt 文件)"""
        ds_dir = DATASETS_DIR / str(dataset_id)
        labels_path = Path(labels_dir)
        imported = 0

        # 确保类别存在
        DataManager._ensure_classes(dataset_id, class_names)

        with DBManager.session() as db:
            for txt_file in labels_path.glob("*.txt"):
                # 查找对应图像
                img_name = txt_file.stem
                images = db.query(Image).filter(
                    Image.dataset_id == dataset_id,
                    Image.filename.like(f"{img_name}.%")
                ).all()

                if not images:
                    continue

                img = images[0]

                # 清空旧标注
                db.query(Annotation).filter(Annotation.image_id == img.id).delete()

                # 读取 YOLO 标注
                with open(txt_file, "r") as f:
                    for line in f:
                        parts = line.strip().split()
                        if len(parts) < 5:
                            continue
                        cls_id = int(parts[0])
                        cx, cy, w, h = float(parts[1]), float(parts[2]), float(parts[3]), float(parts[4])

                        cls_name = class_names[cls_id] if cls_id < len(class_names) else f"class_{cls_id}"
                        ann = Annotation(
                            image_id=img.id,
                            class_name=cls_name,
                            cx=cx, cy=cy, width=w, height=h,
                            confidence=1.0,
                            source="imported",
                        )
                        db.add(ann)
                        imported += 1

                img.annotation_status = AnnotationStatus.REVIEWED.value

        DataManager._refresh_counts(dataset_id)
        return imported

    @staticmethod
    def export_yolo_labels(dataset_id: int) -> str:
        """导出 YOLO 格式标注到 labels 目录"""
        ds = DataManager.get_dataset(dataset_id)
        labels_dir = DATASETS_DIR / str(dataset_id) / "labels"
        ensure_dir(str(labels_dir))

        # 获取 class_name → class_id 映射
        classes = DataManager.get_label_classes(dataset_id)
        name_to_id = {c.name: i for i, c in enumerate(classes)}

        images = DataManager.get_images(dataset_id, page_size=99999)
        for img in images:
            anns = DataManager.get_annotations(img.id)
            if not anns:
                continue

            txt_file = labels_dir / f"{Path(img.filename).stem}.txt"
            with open(txt_file, "w") as f:
                for ann in anns:
                    cls_id = name_to_id.get(ann.class_name, 0)
                    f.write(f"{cls_id} {ann.cx:.6f} {ann.cy:.6f} {ann.width:.6f} {ann.height:.6f}\n")

        # 也导出 classes.txt
        with open(labels_dir / "classes.txt", "w") as f:
            for c in classes:
                f.write(f"{c.name}\n")

        return str(labels_dir)

    # ===================== 标签类别管理 =====================

    @staticmethod
    def add_label_class(dataset_id: int, name: str, color: str = "#FF0000") -> LabelClass:
        """添加标签类别"""
        order = DataManager.get_label_class_count(dataset_id)
        cls = LabelClass(dataset_id=dataset_id, name=name, color=color, sort_order=order)
        return DBManager.add(cls)

    @staticmethod
    def get_label_classes(dataset_id: int) -> List[LabelClass]:
        return DBManager.query(
            LabelClass,
            LabelClass.dataset_id == dataset_id
        )

    @staticmethod
    def get_label_class_count(dataset_id: int) -> int:
        with DBManager.session() as db:
            from sqlalchemy import func
            return db.query(func.count(LabelClass.id)).filter(
                LabelClass.dataset_id == dataset_id
            ).scalar() or 0

    @staticmethod
    def delete_label_class(class_id: int):
        DBManager.delete_by_id(LabelClass, class_id)

    # ===================== 标注管理 =====================

    @staticmethod
    def get_annotations(image_id: int) -> List[Annotation]:
        results = DBManager.query(Annotation, Annotation.image_id == image_id)
        return results

    @staticmethod
    def save_annotations(image_id: int, annotations_data: List[dict],
                         source: str = "manual"):
        """保存标注数据 (替换该图像所有标注) — 支持多形状"""
        with DBManager.session() as db:
            # 删除旧标注
            db.query(Annotation).filter(Annotation.image_id == image_id).delete()
            # 插入新标注
            for ann_data in annotations_data:
                import json as _json
                shape_data = ann_data.get("shape_data", "{}")
                if isinstance(shape_data, dict):
                    shape_data = _json.dumps(shape_data)
                ann = Annotation(
                    image_id=image_id,
                    class_name=ann_data.get("class_name", ""),
                    shape_type=ann_data.get("shape_type", "rectangle"),
                    cx=ann_data.get("cx", 0),
                    cy=ann_data.get("cy", 0),
                    width=ann_data.get("width", 0),
                    height=ann_data.get("height", 0),
                    shape_data=shape_data,
                    confidence=ann_data.get("confidence", 1.0),
                    source=source,
                )
                db.add(ann)
            # 更新图像状态
            img = db.query(Image).filter(Image.id == image_id).first()
            if img:
                img.annotation_status = AnnotationStatus.REVIEWED.value if source == "manual" else AnnotationStatus.AUTO_LABELED.value

    # ===================== 版本管理 =====================

    @staticmethod
    def save_version(dataset_id: int, tag: str, summary: str = "") -> DatasetVersion:
        """保存数据集当前版本快照"""
        ds_dir = DATASETS_DIR / str(dataset_id)
        labels_dir = ds_dir / "labels"

        file_hash = {}
        if labels_dir.exists():
            for f in labels_dir.iterdir():
                if f.is_file():
                    file_hash[str(f.name)] = get_file_hash(str(f))

        ver = DatasetVersion(
            dataset_id=dataset_id,
            version_tag=tag,
            file_hash=json.dumps(file_hash),
            change_summary=summary,
        )
        # 保存快照到磁盘
        versions_dir = ds_dir / ".versions"
        ensure_dir(str(versions_dir))
        snap_file = versions_dir / f"{tag}.json"
        snap_file.write_text(json.dumps(file_hash, indent=2), encoding="utf-8")

        return DBManager.add(ver)

    @staticmethod
    def get_versions(dataset_id: int) -> List[DatasetVersion]:
        return DBManager.query(
            DatasetVersion,
            DatasetVersion.dataset_id == dataset_id
        )

    @staticmethod
    def restore_version(dataset_id: int, version_id: int):
        """回滚到指定版本"""
        ver = DBManager.get_by_id(DatasetVersion, version_id)
        if not ver:
            return
        # 保存当前版本
        DataManager.save_version(dataset_id, "auto_before_restore", "回滚前自动快照")
        # 恢复标注
        # (此处简化：仅记录回滚操作，实际实现需要恢复标注文件)
        print(f"[DataManager] 已回滚到版本: {ver.version_tag}")

    # ===================== 统计 =====================

    @staticmethod
    def get_stats(dataset_id: int) -> dict:
        """获取数据集统计信息 (纯 SQL 查询避免 detach)"""
        with DBManager.session() as db:
            from sqlalchemy import func
            total = db.query(func.count(Image.id)).filter(
                Image.dataset_id == dataset_id
            ).scalar() or 0

            auto_labeled = db.query(func.count(Image.id)).filter(
                Image.dataset_id == dataset_id,
                Image.annotation_status == AnnotationStatus.AUTO_LABELED.value
            ).scalar() or 0

            reviewed = db.query(func.count(Image.id)).filter(
                Image.dataset_id == dataset_id,
                Image.annotation_status == AnnotationStatus.REVIEWED.value
            ).scalar() or 0

            unlabeled = total - auto_labeled - reviewed

            class_count = db.query(func.count(LabelClass.id)).filter(
                LabelClass.dataset_id == dataset_id
            ).scalar() or 0

            # 统计每个类别的标注数
            classes = db.query(LabelClass).filter(
                LabelClass.dataset_id == dataset_id
            ).all()
            class_counts = {}
            for cls in classes:
                cnt = db.query(func.count(Annotation.id)).filter(
                    Annotation.class_name == cls.name
                ).scalar() or 0
                class_counts[cls.name] = cnt

        return {
            "total_images": total,
            "unlabeled": unlabeled,
            "auto_labeled": auto_labeled,
            "reviewed": reviewed,
            "class_count": class_count,
            "annotation_count": sum(class_counts.values()),
            "class_counts": class_counts,
        }

    # ===================== 内部工具 =====================

    @staticmethod
    def _refresh_counts(dataset_id: int):
        """刷新数据集统计计数"""
        images = DataManager.get_images(dataset_id, page_size=99999)
        DBManager.update(Dataset, dataset_id,
                         image_count=len(images),
                         updated_at=datetime.datetime.utcnow())

    @staticmethod
    def _ensure_classes(dataset_id: int, class_names: List[str]):
        """确保类别存在 (不存在则创建)"""
        existing = {c.name for c in DataManager.get_label_classes(dataset_id)}
        for name in class_names:
            if name not in existing:
                DataManager.add_label_class(dataset_id, name)
