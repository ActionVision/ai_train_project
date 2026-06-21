"""
多形状标注系统 — 移植自 LabelMe 设计模式
Shape 基类 → RectangleShape, PolygonShape, CircleShape, LineShape, PointShape
"""
import math
import json
from typing import List, Optional, Tuple

from PySide6.QtWidgets import QGraphicsItem, QGraphicsTextItem
from PySide6.QtCore import Qt, QRectF, QPointF, QLineF
from PySide6.QtGui import (
    QPen, QColor, QBrush, QPainter, QFont, QPainterPath
)
from utils.image_utils import normalize_bbox_pixel_to_yolo, normalize_bbox_yolo_to_pixel

HANDLE_SIZE = 8


def _make_pen(color: QColor, width: int = 2, dashed: bool = False):
    pen = QPen(color, width, Qt.DashLine if dashed else Qt.SolidLine)
    pen.setCosmetic(True)
    return pen


def _make_brush(color: QColor, alpha: int = 25):
    return QBrush(QColor(color.red(), color.green(), color.blue(), alpha))


# ============================================================
#  Shape 基类 (不使用 ABC 避免 QGraphicsItem 元类冲突)
# ============================================================

class BaseShape(QGraphicsItem):
    """标注形状基类 — 所有形状共享的接口"""

    def __init__(self, class_name: str = "", color: QColor = QColor("#00FF00"),
                 confidence: float = 1.0, is_auto: bool = False):
        super().__init__()
        self.class_name = class_name
        self._color = color
        self.confidence = confidence
        self.is_auto = is_auto

        self.setFlag(QGraphicsItem.ItemIsSelectable, True)
        self.setFlag(QGraphicsItem.ItemIsMovable, True)
        self.setFlag(QGraphicsItem.ItemSendsGeometryChanges, True)
        self.setAcceptHoverEvents(True)

        # label_item deferred — subclass must call _init_label() after geometry setup
        self.label_item = None

    def _init_label(self):
        """Create label after geometry is set up (call from subclass __init__)"""
        self.label_item = QGraphicsTextItem(self)
        self._refresh_label()

    def _refresh_label(self):
        if self.label_item is None:
            return
        text = self.class_name
        if self.confidence < 1.0:
            text += f" {self.confidence:.2f}"
        self.label_item.setPlainText(text)
        self.label_item.setDefaultTextColor(Qt.white)
        self.label_item.setFont(QFont("Consolas", 9))
        self.label_item.setPos(self.boundingRect().topLeft() + QPointF(3, -16))

    def _update_label(self):
        """Refresh label position (backward compat alias)"""
        self._refresh_label()

    @property
    def shape_color(self):
        return self._color

    @shape_color.setter
    def shape_color(self, c: QColor):
        self._color = c

    def shape_type(self) -> str:
        raise NotImplementedError

    def to_data(self, img_w: int, img_h: int) -> dict:
        raise NotImplementedError

    @staticmethod
    def from_data(data: dict, img_w: int, img_h: int, color: QColor) -> "BaseShape":
        raise NotImplementedError

    def contains_point(self, pt: QPointF) -> bool:
        return self.boundingRect().contains(pt)

    def move_vertex(self, index: int, pt: QPointF):
        pass

    def vertex_count(self) -> int:
        return 0

    def vertex_at(self, index: int) -> QPointF:
        return QPointF()

    def itemChange(self, change, value):
        if change == QGraphicsItem.ItemPositionHasChanged and self.label_item:
            self.label_item.setPos(self.boundingRect().topLeft() + QPointF(3, -16))
        return super().itemChange(change, value)


# ============================================================
#  RectangleShape (矩形)
# ============================================================

class RectangleShape(BaseShape):
    SHAPE_TYPE = "rectangle"

    def __init__(self, rect: QRectF, class_name="", color=QColor("#00FF00"),
                 confidence=1.0, is_auto=False):
        super().__init__(class_name, color, confidence, is_auto)
        self._rect = QRectF(rect)
        self.setPos(self._rect.topLeft())
        self._rect.moveTo(0, 0)
        self._init_label()

    def shape_type(self): return self.SHAPE_TYPE

    def boundingRect(self):
        return QRectF(-HANDLE_SIZE, -HANDLE_SIZE,
                      self._rect.width() + HANDLE_SIZE * 2,
                      self._rect.height() + HANDLE_SIZE * 2)

    def paint(self, painter: QPainter, option, widget=None):
        pen = _make_pen(self._color, 2, self.is_auto)
        if self.isSelected(): pen.setWidth(3)
        painter.setPen(pen)
        painter.setBrush(_make_brush(self._color))
        painter.drawRect(self._rect)
        # handles
        if self.isSelected():
            painter.setPen(QPen(Qt.white, 1))
            painter.setBrush(QBrush(self._color))
            for pt in [self._rect.topLeft(), self._rect.topRight(),
                       self._rect.bottomLeft(), self._rect.bottomRight()]:
                painter.drawRect(QRectF(pt.x() - HANDLE_SIZE/2, pt.y() - HANDLE_SIZE/2,
                                        HANDLE_SIZE, HANDLE_SIZE))

    @property
    def rect(self): return self._rect

    @rect.setter
    def rect(self, r):
        self.prepareGeometryChange()
        self._rect = QRectF(r)

    def contains_point(self, pt):
        return self._rect.contains(pt - self.pos())

    def move_vertex(self, index, pt):
        r = self._rect
        local = pt - self.pos()
        if index == 0: r.setTopLeft(local)
        elif index == 1: r.setTopRight(local)
        elif index == 2: r.setBottomLeft(local)
        elif index == 3: r.setBottomRight(local)
        self.rect = r.normalized()

    def vertex_count(self): return 4

    def vertex_at(self, index):
        pts = [self._rect.topLeft(), self._rect.topRight(),
               self._rect.bottomLeft(), self._rect.bottomRight()]
        return pts[index] + self.pos()

    def to_data(self, img_w, img_h):
        r = QRectF(self.pos(), self._rect.size())
        cx, cy, w, h = normalize_bbox_pixel_to_yolo(
            r.left(), r.top(), r.right(), r.bottom(), img_w, img_h)
        return {"shape_type": self.SHAPE_TYPE, "class_name": self.class_name,
                "cx": cx, "cy": cy, "width": w, "height": h,
                "shape_data": "{}", "confidence": self.confidence}

    @staticmethod
    def from_data(data, img_w, img_h, color):
        x1, y1, x2, y2 = normalize_bbox_yolo_to_pixel(
            data.get("cx", 0), data.get("cy", 0),
            data.get("width", 0), data.get("height", 0), img_w, img_h)
        if x2 - x1 < 10: x2 = x1 + 10
        if y2 - y1 < 10: y2 = y1 + 10
        shape = RectangleShape(QRectF(0, 0, x2 - x1, y2 - y1),
                               data.get("class_name", ""), color,
                               data.get("confidence", 1.0),
                               data.get("source") == "auto")
        shape.setPos(x1, y1)  # Critical: restore position!
        return shape


# ============================================================
#  PolygonShape (多边形)
# ============================================================

class PolygonShape(BaseShape):
    SHAPE_TYPE = "polygon"

    def __init__(self, points: List[QPointF] = None, class_name="",
                 color=QColor("#00FF00"), confidence=1.0, is_auto=False):
        super().__init__(class_name, color, confidence, is_auto)
        self._points = points or []
        self._path = None
        self._build_path()
        self._init_label()

    def shape_type(self): return self.SHAPE_TYPE

    @property
    def points(self): return self._points

    @points.setter
    def points(self, pts):
        self.prepareGeometryChange()
        self._points = pts
        self._build_path()

    def add_point(self, pt: QPointF):
        self.prepareGeometryChange()
        self._points.append(pt)
        self._build_path()

    def remove_last(self):
        if self._points:
            self.prepareGeometryChange()
            self._points.pop()
            self._build_path()

    def _build_path(self):
        if len(self._points) < 2:
            self._path = None
            return
        path = QPainterPath()
        path.moveTo(self._points[0])
        for pt in self._points[1:]:
            path.lineTo(pt)
        path.closeSubpath()
        self._path = path

    def boundingRect(self):
        if not self._path:
            return QRectF(-10, -10, 20, 20)
        return self._path.boundingRect().adjusted(-HANDLE_SIZE, -HANDLE_SIZE,
                                                   HANDLE_SIZE, HANDLE_SIZE)

    def paint(self, painter: QPainter, option, widget=None):
        if not self._path or len(self._points) < 2:
            return
        pen = _make_pen(self._color, 2, self.is_auto)
        if self.isSelected(): pen.setWidth(3)
        painter.setPen(pen)
        painter.setBrush(_make_brush(self._color))
        painter.drawPath(self._path)
        # vertices
        if self.isSelected():
            painter.setPen(QPen(Qt.white, 1))
            painter.setBrush(QBrush(self._color))
            for pt in self._points:
                painter.drawRect(QRectF(pt.x() - HANDLE_SIZE/2, pt.y() - HANDLE_SIZE/2,
                                        HANDLE_SIZE, HANDLE_SIZE))

    def contains_point(self, pt):
        if not self._path:
            return False
        # Check vertices first
        for p in self._points:
            if QLineF(pt, p).length() < HANDLE_SIZE * 2:
                return True
        return self._path.contains(pt)

    def move_vertex(self, index, pt):
        if 0 <= index < len(self._points):
            self.prepareGeometryChange()
            self._points[index] = pt
            self._build_path()

    def vertex_count(self): return len(self._points)

    def vertex_at(self, index):
        if 0 <= index < len(self._points):
            return self._points[index]
        return QPointF()

    def to_data(self, img_w, img_h):
        pts_norm = [{"x": p.x() / img_w, "y": p.y() / img_h} for p in self._points]
        # Calculate bbox for YOLO compatibility
        if self._points:
            xs = [p.x() for p in self._points]; ys = [p.y() for p in self._points]
            cx, cy, w, h = normalize_bbox_pixel_to_yolo(
                min(xs), min(ys), max(xs), max(ys), img_w, img_h)
        else:
            cx = cy = w = h = 0
        sd = json.dumps({"points": pts_norm})
        return {"shape_type": self.SHAPE_TYPE, "class_name": self.class_name,
                "cx": cx, "cy": cy, "width": w, "height": h,
                "shape_data": sd, "confidence": self.confidence}

    @staticmethod
    def from_data(data, img_w, img_h, color):
        sd = data.get("shape_data", "{}")
        if isinstance(sd, str): sd = json.loads(sd)
        pts = []
        for pt in sd.get("points", []):
            pts.append(QPointF(pt["x"] * img_w, pt["y"] * img_h))
        return PolygonShape(pts, data.get("class_name", ""), color,
                            data.get("confidence", 1.0),
                            data.get("source") == "auto")


# ============================================================
#  CircleShape (圆形)
# ============================================================

class CircleShape(BaseShape):
    SHAPE_TYPE = "circle"

    def __init__(self, center: QPointF = QPointF(), radius: float = 50,
                 class_name="", color=QColor("#00FF00"), confidence=1.0, is_auto=False):
        super().__init__(class_name, color, confidence, is_auto)
        self._center = QPointF(center)
        self._radius = max(radius, 5)
        self._init_label()

    def shape_type(self): return self.SHAPE_TYPE

    @property
    def center(self): return self._center

    @center.setter
    def center(self, c):
        self.prepareGeometryChange()
        self._center = QPointF(c)

    @property
    def radius(self): return self._radius

    @radius.setter
    def radius(self, r):
        self.prepareGeometryChange()
        self._radius = max(r, 5)

    def boundingRect(self):
        d = self._radius * 2 + HANDLE_SIZE * 2
        return QRectF(self._center.x() - d/2, self._center.y() - d/2, d, d)

    def paint(self, painter: QPainter, option, widget=None):
        pen = _make_pen(self._color, 2, self.is_auto)
        if self.isSelected(): pen.setWidth(3)
        painter.setPen(pen)
        painter.setBrush(_make_brush(self._color))
        painter.drawEllipse(self._center, self._radius, self._radius)
        # handles
        if self.isSelected():
            painter.setPen(QPen(Qt.white, 1))
            painter.setBrush(QBrush(self._color))
            for pt in [self._center + QPointF(self._radius, 0),
                       self._center + QPointF(-self._radius, 0),
                       self._center + QPointF(0, self._radius),
                       self._center + QPointF(0, -self._radius)]:
                painter.drawRect(QRectF(pt.x() - HANDLE_SIZE/2, pt.y() - HANDLE_SIZE/2,
                                        HANDLE_SIZE, HANDLE_SIZE))

    def contains_point(self, pt):
        d = QLineF(pt, self._center).length()
        return abs(d - self._radius) < HANDLE_SIZE * 2 or d < self._radius

    def move_vertex(self, index, pt):
        # index 0-3 = resize radius, 4 = move center
        if index < 4:
            self.radius = QLineF(pt, self._center).length()
        else:
            self.center = pt

    def vertex_count(self): return 5

    def vertex_at(self, index):
        if index == 0: return self._center + QPointF(self._radius, 0)
        if index == 1: return self._center + QPointF(-self._radius, 0)
        if index == 2: return self._center + QPointF(0, self._radius)
        if index == 3: return self._center + QPointF(0, -self._radius)
        return self._center

    def to_data(self, img_w, img_h):
        cx_n = self._center.x() / img_w
        cy_n = self._center.y() / img_h
        r_n = self._radius / max(img_w, img_h)  # relative to max dim
        # YOLO bbox from circle
        cx, cy, w, h = normalize_bbox_pixel_to_yolo(
            self._center.x() - self._radius, self._center.y() - self._radius,
            self._center.x() + self._radius, self._center.y() + self._radius, img_w, img_h)
        sd = json.dumps({"cx": cx_n, "cy": cy_n, "r": r_n})
        return {"shape_type": self.SHAPE_TYPE, "class_name": self.class_name,
                "cx": cx, "cy": cy, "width": w, "height": h,
                "shape_data": sd, "confidence": self.confidence}

    @staticmethod
    def from_data(data, img_w, img_h, color):
        sd = data.get("shape_data", "{}")
        if isinstance(sd, str): sd = json.loads(sd)
        c = QPointF(sd.get("cx", 0.5) * img_w, sd.get("cy", 0.5) * img_h)
        r = sd.get("r", 0.1) * max(img_w, img_h)
        return CircleShape(c, max(r, 10), data.get("class_name", ""), color,
                           data.get("confidence", 1.0), data.get("source") == "auto")


# ============================================================
#  LineShape (线条)
# ============================================================

class LineShape(BaseShape):
    SHAPE_TYPE = "line"

    def __init__(self, p1: QPointF = QPointF(), p2: QPointF = QPointF(100, 100),
                 class_name="", color=QColor("#00FF00"), confidence=1.0, is_auto=False):
        super().__init__(class_name, color, confidence, is_auto)
        self._p1 = QPointF(p1)
        self._p2 = QPointF(p2)
        self._init_label()

    def shape_type(self): return self.SHAPE_TYPE

    @property
    def p1(self): return self._p1

    @property
    def p2(self): return self._p2

    @p1.setter
    def p1(self, p): self.prepareGeometryChange(); self._p1 = QPointF(p)

    @p2.setter
    def p2(self, p): self.prepareGeometryChange(); self._p2 = QPointF(p)

    def boundingRect(self):
        r = QRectF(self._p1, self._p2).normalized()
        return r.adjusted(-HANDLE_SIZE, -HANDLE_SIZE, HANDLE_SIZE, HANDLE_SIZE)

    def paint(self, painter: QPainter, option, widget=None):
        pen = _make_pen(self._color, 2, self.is_auto)
        if self.isSelected(): pen.setWidth(3)
        painter.setPen(pen)
        painter.drawLine(QLineF(self._p1, self._p2))
        if self.isSelected():
            painter.setPen(QPen(Qt.white, 1))
            painter.setBrush(QBrush(self._color))
            for pt in [self._p1, self._p2]:
                painter.drawRect(QRectF(pt.x() - HANDLE_SIZE/2, pt.y() - HANDLE_SIZE/2,
                                        HANDLE_SIZE, HANDLE_SIZE))

    def contains_point(self, pt):
        d1 = QLineF(pt, self._p1).length()
        d2 = QLineF(pt, self._p2).length()
        if d1 < HANDLE_SIZE * 2 or d2 < HANDLE_SIZE * 2:
            return True
        line_len = QLineF(self._p1, self._p2).length()
        if line_len < 1: return False
        # Distance from point to line segment
        d = abs((self._p2.x() - self._p1.x()) * (self._p1.y() - pt.y()) -
                (self._p1.x() - pt.x()) * (self._p2.y() - self._p1.y())) / line_len
        return d < HANDLE_SIZE * 2

    def move_vertex(self, index, pt):
        if index == 0: self.p1 = pt
        elif index == 1: self.p2 = pt

    def vertex_count(self): return 2

    def vertex_at(self, index):
        return self._p1 if index == 0 else self._p2

    def to_data(self, img_w, img_h):
        p1n = {"x": self._p1.x() / img_w, "y": self._p1.y() / img_h}
        p2n = {"x": self._p2.x() / img_w, "y": self._p2.y() / img_h}
        xs = [self._p1.x(), self._p2.x()]; ys = [self._p1.y(), self._p2.y()]
        cx, cy, w, h = normalize_bbox_pixel_to_yolo(
            min(xs), min(ys), max(xs), max(ys), img_w, img_h)
        sd = json.dumps({"p1": p1n, "p2": p2n})
        return {"shape_type": self.SHAPE_TYPE, "class_name": self.class_name,
                "cx": cx, "cy": cy, "width": w, "height": h,
                "shape_data": sd, "confidence": self.confidence}

    @staticmethod
    def from_data(data, img_w, img_h, color):
        sd = data.get("shape_data", "{}")
        if isinstance(sd, str): sd = json.loads(sd)
        p1 = QPointF(sd.get("p1", {}).get("x", 0) * img_w,
                     sd.get("p1", {}).get("y", 0) * img_h)
        p2 = QPointF(sd.get("p2", {}).get("x", 0) * img_w,
                     sd.get("p2", {}).get("y", 0) * img_h)
        return LineShape(p1, p2, data.get("class_name", ""), color,
                         data.get("confidence", 1.0), data.get("source") == "auto")


# ============================================================
#  PointShape (关键点)
# ============================================================

class PointShape(BaseShape):
    SHAPE_TYPE = "point"

    def __init__(self, pt: QPointF = QPointF(), class_name="",
                 color=QColor("#00FF00"), confidence=1.0, is_auto=False):
        super().__init__(class_name, color, confidence, is_auto)
        self._pt = QPointF(pt)
        self._init_label()

    def shape_type(self): return self.SHAPE_TYPE

    @property
    def point(self): return self._pt

    @point.setter
    def point(self, p):
        self.prepareGeometryChange()
        self._pt = QPointF(p)

    def boundingRect(self):
        r = 12
        return QRectF(self._pt.x() - r, self._pt.y() - r, r * 2, r * 2)

    def paint(self, painter: QPainter, option, widget=None):
        pen = _make_pen(self._color, 2, self.is_auto)
        if self.isSelected(): pen.setWidth(3)
        painter.setPen(pen)
        painter.setBrush(QBrush(self._color))
        r = 5 if not self.isSelected() else 7
        painter.drawEllipse(self._pt, r, r)
        # crosshair
        painter.setPen(QPen(Qt.white, 1))
        painter.drawLine(QLineF(self._pt + QPointF(-r, 0), self._pt + QPointF(r, 0)))
        painter.drawLine(QLineF(self._pt + QPointF(0, -r), self._pt + QPointF(0, r)))

    def contains_point(self, pt):
        return QLineF(pt, self._pt).length() < 10

    def move_vertex(self, index, pt):
        self.point = pt

    def vertex_count(self): return 1

    def vertex_at(self, index): return self._pt

    def to_data(self, img_w, img_h):
        pn = {"x": self._pt.x() / img_w, "y": self._pt.y() / img_h}
        sd = json.dumps(pn)
        return {"shape_type": self.SHAPE_TYPE, "class_name": self.class_name,
                "cx": pn["x"], "cy": pn["y"], "width": 0, "height": 0,
                "shape_data": sd, "confidence": self.confidence}

    @staticmethod
    def from_data(data, img_w, img_h, color):
        sd = data.get("shape_data", "{}")
        if isinstance(sd, str): sd = json.loads(sd)
        x = sd.get("x", data.get("cx", 0)) * img_w
        y = sd.get("y", data.get("cy", 0)) * img_h
        return PointShape(QPointF(x, y), data.get("class_name", ""), color,
                          data.get("confidence", 1.0), data.get("source") == "auto")
