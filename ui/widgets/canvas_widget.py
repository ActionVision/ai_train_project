"""
多形状标注画布 — 状态机 + Undo/Redo + 6种形状类型
移植自 LabelMe 架构设计
"""
from typing import List, Optional, Tuple

from PySide6.QtWidgets import (
    QGraphicsView, QGraphicsScene, QGraphicsPixmapItem, QGraphicsItem
)
from PySide6.QtCore import Qt, Signal, QRectF, QPointF, QLineF
from PySide6.QtGui import (
    QPixmap, QPen, QColor, QBrush, QPainter, QFont, QCursor,
    QWheelEvent, QMouseEvent, QKeyEvent
)

from ui.widgets.shapes import (
    BaseShape, RectangleShape, PolygonShape, CircleShape,
    LineShape, PointShape
)
from utils.image_utils import normalize_bbox_pixel_to_yolo

# ── 状态枚举 ──
IDLE, DRAW_RECT, DRAW_POLYGON, DRAW_CIRCLE, DRAW_LINE, DRAW_POINT = range(6)

SHAPE_CLASSES = {
    "rectangle": RectangleShape,
    "polygon": PolygonShape,
    "circle": CircleShape,
    "line": LineShape,
    "point": PointShape,
}

SHAPE_CREATE_MODES = {
    "rectangle": DRAW_RECT, "polygon": DRAW_POLYGON,
    "circle": DRAW_CIRCLE, "line": DRAW_LINE, "point": DRAW_POINT,
}


class CanvasView(QGraphicsView):
    """多形状标注画布"""

    annotation_changed = Signal()
    shape_created = Signal(object)     # 新形状创建
    shape_deleted = Signal(object)     # 形状被删除

    def __init__(self, parent=None):
        super().__init__(parent)
        self._scene = QGraphicsScene(self)
        self.setScene(self._scene)

        self._pixmap_item: Optional[QGraphicsPixmapItem] = None
        self._img_width = 0
        self._img_height = 0

        # 状态机
        self._mode = IDLE
        self._drawing_shape: Optional[BaseShape] = None
        self._draw_start: Optional[QPointF] = None
        self._temp_line: Optional[QGraphicsItem] = None  # polygon preview line

        # 平移
        self._panning = False
        self._pan_start = None
        self._zoom_level = 1.0

        # 顶点拖拽
        self._vertex_dragging = False
        self._vertex_shape = None
        self._vertex_idx = -1

        # 当前标签
        self._current_class_name = ""
        self._current_color = QColor("#00FF00")
        self._class_colors = {}

        # Undo/Redo 栈
        self._undo_stack: List[dict] = []
        self._redo_stack: List[dict] = []

        self._setup_view()

    def _setup_view(self):
        self.setRenderHint(QPainter.Antialiasing)
        self.setRenderHint(QPainter.SmoothPixmapTransform)
        self.setDragMode(QGraphicsView.NoDrag)
        self.setTransformationAnchor(QGraphicsView.AnchorUnderMouse)
        self.setResizeAnchor(QGraphicsView.AnchorUnderMouse)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setViewportUpdateMode(QGraphicsView.FullViewportUpdate)
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.StrongFocus)
        self.setStyleSheet("background-color: #0d0d1a; border: none;")

    # ── 图像 ──

    def load_image(self, pixmap: QPixmap):
        self._scene.clear()
        self._pixmap_item = QGraphicsPixmapItem(pixmap)
        self._scene.addItem(self._pixmap_item)
        self._scene.setSceneRect(QRectF(pixmap.rect()))
        self._img_width = pixmap.width()
        self._img_height = pixmap.height()
        self._zoom_level = 1.0
        self.fitInView(self._scene.sceneRect(), Qt.KeepAspectRatio)

    # ── 模式控制 ──

    def set_shape_mode(self, shape_type: str):
        """切换标注形状模式"""
        self._cancel_drawing()
        self._mode = SHAPE_CREATE_MODES.get(shape_type, IDLE)
        if self._mode == DRAW_POINT:
            self.setCursor(Qt.CrossCursor)
        elif self._mode == DRAW_POLYGON:
            self.setCursor(Qt.CrossCursor)
        else:
            self.setCursor(Qt.CrossCursor)

    def get_shape_mode(self) -> str:
        for name, mode in SHAPE_CREATE_MODES.items():
            if mode == self._mode:
                return name
        return "rectangle"

    @property
    def is_drawing(self) -> bool:
        return self._mode in (DRAW_RECT, DRAW_CIRCLE, DRAW_LINE, DRAW_POINT, DRAW_POLYGON)

    def _cancel_drawing(self):
        if self._drawing_shape:
            self._scene.removeItem(self._drawing_shape)
            self._drawing_shape = None
        if self._temp_line:
            self._scene.removeItem(self._temp_line)
            self._temp_line = None
        self._draw_start = None
        self._mode = IDLE
        self.setCursor(Qt.ArrowCursor)

    # ── 形状管理 ──

    def add_shape(self, shape: BaseShape):
        self._scene.addItem(shape)

    def load_shapes(self, shapes_data: List[dict]):
        for sd in shapes_data:
            self._load_shape_from_data(sd)

    def _load_shape_from_data(self, data: dict):
        shape_type = data.get("shape_type", "rectangle")
        cls = SHAPE_CLASSES.get(shape_type, RectangleShape)
        color = self._class_colors.get(data.get("class_name", ""), QColor("#00FF00"))
        shape = cls.from_data(data, self._img_width, self._img_height, color)
        self._scene.addItem(shape)

    def get_shapes_data(self) -> List[dict]:
        data = []
        for item in self._scene.items():
            if isinstance(item, BaseShape) and not isinstance(item, type(self._drawing_shape)):
                data.append(item.to_data(self._img_width, self._img_height))
        return data

    def get_shapes(self) -> List[BaseShape]:
        return [item for item in self._scene.items()
                if isinstance(item, BaseShape)]

    def remove_selected(self):
        removed = []
        for item in self._scene.selectedItems():
            if isinstance(item, BaseShape):
                self._scene.removeItem(item)
                removed.append(item)
        if removed:
            self._undo_stack.append({"action": "delete", "shapes": [
                {"data": s.to_data(self._img_width, self._img_height),
                 "shape_type": s.shape_type()} for s in removed
            ]})
            self._redo_stack.clear()
            self.shape_deleted.emit(removed[0])
            self.annotation_changed.emit()

    # ── Undo/Redo ──

    def undo(self):
        if not self._undo_stack:
            return
        cmd = self._undo_stack.pop()
        if cmd["action"] == "create":
            # Find and remove the created shape
            for item in list(self._scene.items()):
                if isinstance(item, BaseShape) and item not in self._undo_stack_cache():
                    d = item.to_data(self._img_width, self._img_height)
                    # Best-effort matching
                    self._scene.removeItem(item)
                    self._redo_stack.append({"action": "create", "shapes": [
                        {"data": d, "shape_type": item.shape_type()}
                    ]})
                    break
        elif cmd["action"] == "delete":
            for s in cmd.get("shapes", []):
                self._load_shape_from_data(s["data"])
        self.annotation_changed.emit()

    def redo(self):
        if not self._redo_stack:
            return
        cmd = self._redo_stack.pop()
        if cmd["action"] == "create":
            for s in cmd.get("shapes", []):
                self._load_shape_from_data(s["data"])
        elif cmd["action"] == "delete":
            for item in list(self._scene.items()):
                if isinstance(item, BaseShape):
                    self._scene.removeItem(item)
                    break
        self.annotation_changed.emit()

    def _undo_stack_cache(self):
        """Return shapes referenced in undo stack"""
        cache = set()
        for cmd in self._undo_stack:
            for s in cmd.get("shapes", []):
                cache.add(id(s))
        return cache

    # ── 标签颜色 ──

    def set_current_class(self, name: str, color: str = "#00FF00"):
        self._current_class_name = name
        self._current_color = QColor(color)

    def set_class_colors(self, colors: dict):
        self._class_colors = colors

    # ── 缩放 ──

    def wheelEvent(self, event: QWheelEvent):
        factor = 1.15 if event.angleDelta().y() > 0 else 1 / 1.15
        self._zoom_level *= factor
        if 0.05 < self._zoom_level < 20:
            self.scale(factor, factor)
        else:
            self._zoom_level /= factor

    # ── 鼠标事件 ──

    def mousePressEvent(self, event: QMouseEvent):
        scene_pos = self.mapToScene(event.pos())

        # 中键/Ctrl+左键 → 平移
        if event.button() == Qt.MiddleButton or \
           (event.button() == Qt.LeftButton and event.modifiers() == Qt.ControlModifier):
            self._panning = True
            self._pan_start = event.pos()
            self.setCursor(Qt.ClosedHandCursor)
            event.accept()
            return

        if event.button() == Qt.LeftButton:
            # 如果在绘制模式
            if self.is_drawing:
                self._handle_drawing_press(scene_pos)
                event.accept()
                return

            # 检查是否点击了已有形状
            item = self._scene.itemAt(scene_pos, self.transform())
            target_shape = None
            if isinstance(item, BaseShape):
                target_shape = item
            elif item is not None and item.parentItem() and isinstance(item.parentItem(), BaseShape):
                target_shape = item.parentItem()

            if target_shape:
                # Check if clicking near a vertex
                vtx_idx = self._find_vertex_at(target_shape, scene_pos)
                if vtx_idx >= 0:
                    self._vertex_dragging = True
                    self._vertex_shape = target_shape
                    self._vertex_idx = vtx_idx
                    target_shape.setSelected(True)
                    event.accept()
                    return
                # Normal shape click (select/move)
                super().mousePressEvent(event)
                event.accept()
                return

            # 点击空白 → 默认画矩形
            self._mode = DRAW_RECT
            self._handle_drawing_press(scene_pos)
            event.accept()
            return

        if event.button() == Qt.RightButton:
            # 右键 → 完成多边形 / 取消绘制
            if self._mode == DRAW_POLYGON and self._drawing_shape:
                self._finish_polygon()
                return
            self._cancel_drawing()
            return

        super().mousePressEvent(event)

    def _handle_drawing_press(self, pos: QPointF):
        if self._mode == DRAW_RECT:
            self._drawing_shape = RectangleShape(
                QRectF(pos, pos), self._current_class_name, self._current_color)
            self._draw_start = pos
            self._scene.addItem(self._drawing_shape)

        elif self._mode == DRAW_CIRCLE:
            self._drawing_shape = CircleShape(
                pos, 1, self._current_class_name, self._current_color)
            self._draw_start = pos
            self._scene.addItem(self._drawing_shape)

        elif self._mode == DRAW_LINE:
            self._drawing_shape = LineShape(
                pos, pos, self._current_class_name, self._current_color)
            self._draw_start = pos
            self._scene.addItem(self._drawing_shape)

        elif self._mode == DRAW_POINT:
            shape = PointShape(pos, self._current_class_name, self._current_color)
            self._scene.addItem(shape)
            self._record_create(shape)
            self.annotation_changed.emit()
            self.shape_created.emit(shape)

        elif self._mode == DRAW_POLYGON:
            if self._drawing_shape is None:
                self._drawing_shape = PolygonShape(
                    [pos], self._current_class_name, self._current_color)
                self._scene.addItem(self._drawing_shape)
            else:
                # Add vertex
                self._drawing_shape.add_point(pos)
                self._update_polygon_preview(pos)

    def _update_polygon_preview(self, current_pos: QPointF):
        if self._temp_line:
            self._scene.removeItem(self._temp_line)
        if self._drawing_shape and self._drawing_shape.vertex_count() > 0:
            last = self._drawing_shape.vertex_at(self._drawing_shape.vertex_count() - 1)
            from PySide6.QtWidgets import QGraphicsLineItem
            line = QGraphicsLineItem(QLineF(last, current_pos))
            line.setPen(QPen(self._current_color, 1, Qt.DashLine))
            self._scene.addItem(line)
            self._temp_line = line

    def _finish_polygon(self):
        if self._drawing_shape and self._drawing_shape.vertex_count() >= 3:
            if self._temp_line:
                self._scene.removeItem(self._temp_line)
                self._temp_line = None
            shape = self._drawing_shape
            self._drawing_shape = None
            self._mode = IDLE
            self.setCursor(Qt.ArrowCursor)
            self._record_create(shape)
            self.annotation_changed.emit()
            self.shape_created.emit(shape)
        else:
            self._cancel_drawing()

    def mouseMoveEvent(self, event: QMouseEvent):
        if self._panning:
            delta = event.pos() - self._pan_start
            self._pan_start = event.pos()
            self.horizontalScrollBar().setValue(self.horizontalScrollBar().value() - delta.x())
            self.verticalScrollBar().setValue(self.verticalScrollBar().value() - delta.y())
            return

        scene_pos = self.mapToScene(event.pos())

        # Vertex dragging
        if self._vertex_dragging and self._vertex_shape:
            self._vertex_shape.move_vertex(self._vertex_idx, scene_pos)
            self._vertex_shape.update()
            return

        if self.is_drawing and self._drawing_shape:
            if self._mode == DRAW_RECT:
                rect = QRectF(self._draw_start, scene_pos).normalized()
                if rect.width() > 2 and rect.height() > 2:
                    self._drawing_shape.rect = QRectF(0, 0, rect.width(), rect.height())
                    self._drawing_shape.setPos(rect.topLeft())
            elif self._mode == DRAW_CIRCLE:
                r = QLineF(self._draw_start, scene_pos).length()
                self._drawing_shape.radius = max(r, 3)
            elif self._mode == DRAW_LINE:
                self._drawing_shape.p2 = scene_pos
            elif self._mode == DRAW_POLYGON:
                self._update_polygon_preview(scene_pos)
            return

        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event: QMouseEvent):
        if self._panning:
            self._panning = False
            self.setCursor(Qt.ArrowCursor)
            return

        # End vertex dragging
        if self._vertex_dragging:
            self._vertex_dragging = False
            self._vertex_shape = None
            self._vertex_idx = -1
            self.annotation_changed.emit()
            return

        if self.is_drawing and self._drawing_shape and self._mode in (DRAW_RECT, DRAW_CIRCLE, DRAW_LINE):
            shape = self._drawing_shape
            self._drawing_shape = None
            self._mode = IDLE
            self.setCursor(Qt.ArrowCursor)

            # Validate size
            r = shape.boundingRect()
            if r.width() < 5 and r.height() < 5:
                self._scene.removeItem(shape)
            else:
                self._record_create(shape)
                self.annotation_changed.emit()
                self.shape_created.emit(shape)
            return

        super().mouseReleaseEvent(event)

    def mouseDoubleClickEvent(self, event: QMouseEvent):
        if self._mode == DRAW_POLYGON and self._drawing_shape:
            if self._drawing_shape.vertex_count() >= 3:
                # Remove last click (which was the second click of double-click)
                self._drawing_shape.remove_last()
                self._finish_polygon()
                return
        super().mouseDoubleClickEvent(event)

    # ── 键盘 ──

    def keyPressEvent(self, event: QKeyEvent):
        k = event.key()
        if k == Qt.Key_Escape:
            self._cancel_drawing()
        elif k == Qt.Key_Delete or k == Qt.Key_Backspace:
            self.remove_selected()
        elif k == Qt.Key_F:
            if self._pixmap_item:
                self.fitInView(self._scene.sceneRect(), Qt.KeepAspectRatio)
                self._zoom_level = 1.0
        elif k == Qt.Key_Z and event.modifiers() == Qt.ControlModifier:
            self.undo()
        elif k == Qt.Key_Y and event.modifiers() == Qt.ControlModifier:
            self.redo()
        elif k == Qt.Key_R and not self.is_drawing:
            self.set_shape_mode("rectangle")
        elif k == Qt.Key_P and not self.is_drawing:
            self.set_shape_mode("polygon")
        elif k == Qt.Key_C and not self.is_drawing:
            self.set_shape_mode("circle")
        elif k == Qt.Key_L and not self.is_drawing:
            self.set_shape_mode("line")
        elif k == Qt.Key_K and not self.is_drawing:
            self.set_shape_mode("point")
        else:
            super().keyPressEvent(event)

    # ── Vertex hit test ──

    def _find_vertex_at(self, shape: BaseShape, pos: QPointF) -> int:
        """Find vertex index near position. Returns -1 if none."""
        threshold = 12  # pixels in scene coords
        for i in range(shape.vertex_count()):
            v = shape.vertex_at(i)
            if QLineF(pos, v).length() < threshold:
                return i
        return -1

    # ── Undo/Redo 记录 ──

    def _record_create(self, shape: BaseShape):
        self._undo_stack.append({"action": "create", "shapes": [
            {"data": shape.to_data(self._img_width, self._img_height),
             "shape_type": shape.shape_type()}
        ]})
        self._redo_stack.clear()
