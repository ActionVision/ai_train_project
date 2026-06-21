"""
格式转换器 — YOLO / COCO / VOC 格式互转
"""
import json
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import List, Optional, Tuple
from dataclasses import dataclass, field


@dataclass
class BBox:
    """统一标注数据结构"""
    class_name: str
    # 像素坐标 (x1, y1, x2, y2) - 左上右下
    x1: float
    y1: float
    x2: float
    y2: float
    confidence: float = 1.0

    def to_yolo(self, img_w: int, img_h: int) -> Tuple[float, float, float, float]:
        """转为 YOLO 归一化坐标 (cx, cy, w, h)"""
        cx = ((self.x1 + self.x2) / 2) / img_w
        cy = ((self.y1 + self.y2) / 2) / img_h
        w = (self.x2 - self.x1) / img_w
        h = (self.y2 - self.y1) / img_h
        return cx, cy, w, h

    def to_coco(self) -> Tuple[float, float, float, float]:
        """转为 COCO 像素坐标 (x, y, w, h) - 左上宽高"""
        return self.x1, self.y1, self.x2 - self.x1, self.y2 - self.y1

    def to_voc(self) -> Tuple[int, int, int, int]:
        """转为 VOC 像素坐标 (xmin, ymin, xmax, ymax)"""
        return int(self.x1), int(self.y1), int(self.x2), int(self.y2)


@dataclass
class AnnotationData:
    """单张图像的标注数据"""
    image_filename: str
    image_width: int = 0
    image_height: int = 0
    bboxes: List[BBox] = field(default_factory=list)


class FormatConverter:
    """格式转换器"""

    # ===================== YOLO 格式 =====================

    @staticmethod
    def load_yolo(labels_dir: str, images_dir: str,
                  class_names: List[str]) -> List[AnnotationData]:
        """加载 YOLO 格式标注

        YOLO 格式: 每张图对应一个 .txt 文件
        每行: class_id cx cy w h (归一化坐标)
        """
        labels_dir = Path(labels_dir)
        images_dir = Path(images_dir)
        results = []

        for txt_file in sorted(labels_dir.glob("*.txt")):
            if txt_file.name == "classes.txt":
                continue

            stem = txt_file.stem
            # 查找对应图像
            img_path = None
            for ext in [".jpg", ".jpeg", ".png", ".bmp", ".tiff"]:
                candidate = images_dir / f"{stem}{ext}"
                if candidate.exists():
                    img_path = candidate
                    break

            if img_path is None:
                continue

            from utils.image_utils import get_image_size
            img_w, img_h = get_image_size(str(img_path))

            bboxes = []
            with open(txt_file, "r") as f:
                for line in f:
                    parts = line.strip().split()
                    if len(parts) < 5:
                        continue
                    cls_id = int(parts[0])
                    cx, cy, w, h = float(parts[1]), float(parts[2]), float(parts[3]), float(parts[4])

                    cls_name = class_names[cls_id] if cls_id < len(class_names) else f"class_{cls_id}"
                    # YOLO 归一化 → 像素坐标
                    from utils.image_utils import normalize_bbox_yolo_to_pixel
                    x1, y1, x2, y2 = normalize_bbox_yolo_to_pixel(cx, cy, w, h, img_w, img_h)

                    bboxes.append(BBox(cls_name, x1, y1, x2, y2, 1.0))

            results.append(AnnotationData(
                image_filename=img_path.name,
                image_width=img_w,
                image_height=img_h,
                bboxes=bboxes,
            ))

        return results

    @staticmethod
    def save_yolo(annotations: List[AnnotationData], output_dir: str,
                  class_names: List[str]) -> List[str]:
        """保存为 YOLO 格式"""
        output_dir = Path(output_dir)
        output_dir.mkdir(parents=True, exist_ok=True)

        # 导出 classes.txt
        with open(output_dir / "classes.txt", "w") as f:
            for name in class_names:
                f.write(f"{name}\n")

        name_to_id = {n: i for i, n in enumerate(class_names)}
        saved_files = []

        for ann_data in annotations:
            stem = Path(ann_data.image_filename).stem
            txt_file = output_dir / f"{stem}.txt"

            with open(txt_file, "w") as f:
                for bbox in ann_data.bboxes:
                    cls_id = name_to_id.get(bbox.class_name, 0)
                    cx, cy, w, h = bbox.to_yolo(ann_data.image_width, ann_data.image_height)
                    f.write(f"{cls_id} {cx:.6f} {cy:.6f} {w:.6f} {h:.6f}\n")

            saved_files.append(str(txt_file))

        return saved_files

    # ===================== COCO 格式 =====================

    @staticmethod
    def load_coco(coco_json: str) -> Tuple[List[AnnotationData], List[str]]:
        """加载 COCO JSON 格式标注

        返回: (标注数据列表, 类别名称列表)
        """
        with open(coco_json, "r", encoding="utf-8") as f:
            data = json.load(f)

        # 解析类别
        categories = {cat["id"]: cat["name"] for cat in data.get("categories", [])}
        class_names = [categories[i] for i in sorted(categories.keys())]

        # 解析图像
        images = {img["id"]: img for img in data.get("images", [])}

        # 解析标注
        img_annotations = {}
        for ann in data.get("annotations", []):
            img_id = ann["image_id"]
            if img_id not in img_annotations:
                img_annotations[img_id] = []
            img_annotations[img_id].append(ann)

        results = []
        for img_id, img_info in images.items():
            bboxes = []
            for ann in img_annotations.get(img_id, []):
                cls_name = categories.get(ann.get("category_id"), "unknown")
                x, y, w, h = ann["bbox"]  # COCO: (x, y, w, h) 像素
                bboxes.append(BBox(cls_name, x, y, x + w, y + h, 1.0))

            results.append(AnnotationData(
                image_filename=img_info.get("file_name", f"{img_id}.jpg"),
                image_width=img_info.get("width", 0),
                image_height=img_info.get("height", 0),
                bboxes=bboxes,
            ))

        return results, class_names

    @staticmethod
    def save_coco(annotations: List[AnnotationData], output_path: str,
                  class_names: List[str]):
        """保存为 COCO JSON 格式"""
        coco = {
            "images": [],
            "annotations": [],
            "categories": [],
        }

        # 类别
        for i, name in enumerate(class_names):
            coco["categories"].append({"id": i + 1, "name": name, "supercategory": "none"})

        name_to_id = {n: i + 1 for i, n in enumerate(class_names)}
        ann_id = 1

        for img_id, ann_data in enumerate(annotations, 1):
            coco["images"].append({
                "id": img_id,
                "file_name": ann_data.image_filename,
                "width": ann_data.image_width,
                "height": ann_data.image_height,
            })

            for bbox in ann_data.bboxes:
                x, y, w, h = bbox.to_coco()
                coco["annotations"].append({
                    "id": ann_id,
                    "image_id": img_id,
                    "category_id": name_to_id.get(bbox.class_name, 0),
                    "bbox": [x, y, w, h],
                    "area": w * h,
                    "iscrowd": 0,
                })
                ann_id += 1

        with open(output_path, "w", encoding="utf-8") as f:
            json.dump(coco, f, ensure_ascii=False, indent=2)

    # ===================== VOC 格式 =====================

    @staticmethod
    def load_voc(voc_dir: str, class_names: Optional[List[str]] = None) -> List[AnnotationData]:
        """加载 VOC XML 格式标注"""
        voc_dir = Path(voc_dir)
        results = []
        class_names_found = []

        for xml_file in sorted(voc_dir.glob("*.xml")):
            tree = ET.parse(xml_file)
            root = tree.getroot()

            filename = root.findtext("filename", xml_file.stem + ".jpg")
            size = root.find("size")
            img_w = int(size.findtext("width", 0)) if size is not None else 0
            img_h = int(size.findtext("height", 0)) if size is not None else 0

            bboxes = []
            for obj in root.findall("object"):
                cls_name = obj.findtext("name", "unknown")
                if class_names is not None and cls_name not in class_names:
                    class_names_found.append(cls_name)

                bndbox = obj.find("bndbox")
                if bndbox is None:
                    continue
                x1 = float(bndbox.findtext("xmin", 0))
                y1 = float(bndbox.findtext("ymin", 0))
                x2 = float(bndbox.findtext("xmax", 0))
                y2 = float(bndbox.findtext("ymax", 0))

                bboxes.append(BBox(cls_name, x1, y1, x2, y2, 1.0))

            results.append(AnnotationData(filename, img_w, img_h, bboxes))

        return results

    @staticmethod
    def save_voc(annotations: List[AnnotationData], output_dir: str):
        """保存为 VOC XML 格式"""
        output_dir = Path(output_dir)
        output_dir.mkdir(parents=True, exist_ok=True)

        for ann_data in annotations:
            root = ET.Element("annotation")

            ET.SubElement(root, "filename").text = ann_data.image_filename
            size = ET.SubElement(root, "size")
            ET.SubElement(size, "width").text = str(ann_data.image_width)
            ET.SubElement(size, "height").text = str(ann_data.image_height)
            ET.SubElement(size, "depth").text = "3"

            for bbox in ann_data.bboxes:
                obj = ET.SubElement(root, "object")
                ET.SubElement(obj, "name").text = bbox.class_name
                bndbox = ET.SubElement(obj, "bndbox")
                xmin, ymin, xmax, ymax = bbox.to_voc()
                ET.SubElement(bndbox, "xmin").text = str(xmin)
                ET.SubElement(bndbox, "ymin").text = str(ymin)
                ET.SubElement(bndbox, "xmax").text = str(xmax)
                ET.SubElement(bndbox, "ymax").text = str(ymax)

            tree = ET.ElementTree(root)
            stem = Path(ann_data.image_filename).stem
            xml_path = output_dir / f"{stem}.xml"
            tree.write(str(xml_path), encoding="utf-8", xml_declaration=True)
