"""
数据库管理器 — 封装 SQLAlchemy Session 操作 (线程安全)
"""
from contextlib import contextmanager
from sqlalchemy.orm import Session
from database import SessionLocal


class DBManager:
    """线程安全的数据库操作封装"""

    @staticmethod
    @contextmanager
    def session() -> Session:
        """获取数据库 Session (上下文管理器)"""
        db = SessionLocal()
        try:
            yield db
            db.commit()
        except Exception:
            db.rollback()
            raise
        finally:
            db.close()

    # ===================== 通用 CRUD =====================

    @staticmethod
    def count(table) -> int:
        """统计表行数"""
        with DBManager.session() as db:
            from sqlalchemy import func
            return db.query(func.count(table.id)).scalar() or 0

    @staticmethod
    def get_all(table, order_by=None):
        """获取表全部数据"""
        with DBManager.session() as db:
            q = db.query(table)
            if order_by is not None:
                q = q.order_by(order_by)
            results = q.all()
            for r in results:
                db.refresh(r)
                db.expunge(r)
            return results

    @staticmethod
    def get_by_id(table, obj_id: int):
        """按 ID 查询"""
        with DBManager.session() as db:
            obj = db.query(table).filter(table.id == obj_id).first()
            if obj:
                db.refresh(obj)
                db.expunge(obj)
            return obj

    @staticmethod
    def add(obj):
        """插入记录 (返回可安全使用的新对象)"""
        with DBManager.session() as db:
            db.add(obj)
            db.flush()
            db.refresh(obj)
            # 复制关键属性以便在 session 外使用
            obj_id = obj.id
        # 重新查询以获取完全加载的对象
        return DBManager.get_by_id(type(obj), obj_id)

    @staticmethod
    def delete(obj):
        """删除记录"""
        with DBManager.session() as db:
            db.delete(obj)

    @staticmethod
    def delete_by_id(table, obj_id: int):
        """按 ID 删除"""
        with DBManager.session() as db:
            obj = db.query(table).filter(table.id == obj_id).first()
            if obj:
                db.delete(obj)

    @staticmethod
    def update(table, obj_id: int, **kwargs):
        """按 ID 更新"""
        with DBManager.session() as db:
            db.query(table).filter(table.id == obj_id).update(kwargs)

    @staticmethod
    def query(table, *filters):
        """自定义查询"""
        with DBManager.session() as db:
            q = db.query(table)
            for f in filters:
                q = q.filter(f)
            results = q.all()
            for r in results:
                db.expunge(r)
            return results
