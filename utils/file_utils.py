"""
文件处理工具
"""
import hashlib
import shutil
from pathlib import Path
from typing import List


def get_file_hash(filepath: str, algorithm: str = "sha256") -> str:
    """计算文件哈希"""
    h = hashlib.new(algorithm)
    with open(filepath, "rb") as f:
        for chunk in iter(lambda: f.read(8192), b""):
            h.update(chunk)
    return h.hexdigest()


def copy_file_to_dataset(src: str, dst_dir: str, keep_name: bool = True) -> str:
    """将文件复制到数据集目录"""
    dst_dir = Path(dst_dir)
    dst_dir.mkdir(parents=True, exist_ok=True)
    src_path = Path(src)
    dst_path = dst_dir / src_path.name
    shutil.copy2(src, dst_path)
    return str(dst_path)


def get_supported_image_extensions() -> List[str]:
    """支持的图像文件扩展名"""
    return [".jpg", ".jpeg", ".png", ".bmp", ".tiff", ".tif", ".webp"]


def is_image_file(filepath: str) -> bool:
    """判断是否为图像文件"""
    return Path(filepath).suffix.lower() in get_supported_image_extensions()


def scan_images(folder: str) -> List[str]:
    """扫描文件夹中所有图像文件"""
    folder = Path(folder)
    if not folder.exists():
        return []
    images = []
    for ext in get_supported_image_extensions():
        images.extend([str(p) for p in folder.rglob(f"*{ext}")])
    return sorted(images)


def ensure_dir(path: str):
    """确保目录存在"""
    Path(path).mkdir(parents=True, exist_ok=True)
