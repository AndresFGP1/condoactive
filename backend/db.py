"""Acceso a la base de datos SQLite (sin ORM, con consultas parametrizadas)."""
import os
import sqlite3
from contextlib import contextmanager

from flask import current_app, g

SCHEMA = os.path.join(os.path.dirname(__file__), "schema.sql")


def connect(path):
    """Crea una conexión con claves foráneas activas y transacciones manuales."""
    conn = sqlite3.connect(path, isolation_level=None)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def get_db():
    if "db" not in g:
        g.db = connect(current_app.config["DATABASE"])
    return g.db


def close_db(_exc=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_schema(conn):
    with open(SCHEMA, encoding="utf-8") as f:
        conn.executescript(f.read())


@contextmanager
def transaction(db):
    """Transacción que bloquea escrituras concurrentes (evita sobrecupo)."""
    db.execute("BEGIN IMMEDIATE")
    try:
        yield db
    except BaseException:
        db.execute("ROLLBACK")
        raise
    else:
        db.execute("COMMIT")
