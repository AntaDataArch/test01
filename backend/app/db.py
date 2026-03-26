from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

from .config import DB_PATH, SCHEMA_PATH


def _connect() -> sqlite3.Connection:
    connection = sqlite3.connect(DB_PATH, check_same_thread=False)
    connection.row_factory = sqlite3.Row
    connection.execute('PRAGMA foreign_keys = ON;')
    return connection


def init_database() -> None:
    if not Path(SCHEMA_PATH).exists():
        raise FileNotFoundError(f'Schema file not found: {SCHEMA_PATH}')

    with _connect() as connection:
        schema_sql = Path(SCHEMA_PATH).read_text(encoding='utf-8')
        connection.executescript(schema_sql)
        connection.commit()


@contextmanager
def get_connection() -> Iterator[sqlite3.Connection]:
    connection = _connect()
    try:
        yield connection
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()
