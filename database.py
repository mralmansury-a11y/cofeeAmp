import sqlite3
import os
from flask import g, current_app

DATABASE = "cafe_pos.db"


def get_db():
    """إرجاع اتصال قاعدة البيانات المرتبط بالطلب الحالي."""
    if "db" not in g:
        g.db = sqlite3.connect(
            DATABASE,
            detect_types=sqlite3.PARSE_DECLTYPES
        )
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA journal_mode=WAL")   # أداء أفضل مع الكتابة المتزامنة
        g.db.execute("PRAGMA foreign_keys=ON")    # تفعيل المفاتيح الخارجية
    return g.db


def close_db(e=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db():
    """إنشاء الجداول إذا لم تكن موجودة."""
    db = get_db()
    db.executescript("""
        CREATE TABLE IF NOT EXISTS products (
            id    INTEGER PRIMARY KEY AUTOINCREMENT,
            name  TEXT    NOT NULL,
            price REAL    NOT NULL CHECK(price >= 0)
        );

        CREATE TABLE IF NOT EXISTS customers (
            id         INTEGER PRIMARY KEY AUTOINCREMENT,
            name       TEXT NOT NULL,
            phone      TEXT DEFAULT '',
            department TEXT DEFAULT '',
            balance    REAL NOT NULL DEFAULT 0
        );

        CREATE TABLE IF NOT EXISTS sales (
            id             INTEGER PRIMARY KEY AUTOINCREMENT,
            customer_id    INTEGER REFERENCES customers(id) ON DELETE SET NULL,
            total          REAL    NOT NULL CHECK(total >= 0),
            payment_method TEXT    NOT NULL DEFAULT 'كاش',
            created_at     TEXT    NOT NULL DEFAULT (strftime('%Y-%m-%d %H:%M:%S','now','localtime'))
        );

        CREATE TABLE IF NOT EXISTS sale_items (
            id         INTEGER PRIMARY KEY AUTOINCREMENT,
            sale_id    INTEGER NOT NULL REFERENCES sales(id) ON DELETE CASCADE,
            product_id INTEGER NOT NULL REFERENCES products(id),
            qty        INTEGER NOT NULL CHECK(qty > 0),
            unit_price REAL    NOT NULL CHECK(unit_price >= 0)
        );

        CREATE TABLE IF NOT EXISTS debts (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            customer_id INTEGER NOT NULL REFERENCES customers(id) ON DELETE CASCADE,
            sale_id     INTEGER NOT NULL REFERENCES sales(id) ON DELETE CASCADE,
            amount      REAL    NOT NULL CHECK(amount > 0),
            status      TEXT    NOT NULL DEFAULT 'pending' CHECK(status IN ('pending','paid')),
            created_at  TEXT    NOT NULL DEFAULT (strftime('%Y-%m-%d %H:%M:%S','now','localtime')),
            paid_at     TEXT
        );

        CREATE INDEX IF NOT EXISTS idx_sales_customer   ON sales(customer_id);
        CREATE INDEX IF NOT EXISTS idx_debts_customer   ON debts(customer_id);
        CREATE INDEX IF NOT EXISTS idx_debts_status     ON debts(status);
        CREATE INDEX IF NOT EXISTS idx_sale_items_sale  ON sale_items(sale_id);
    """)
    db.commit()