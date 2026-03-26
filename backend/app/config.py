from __future__ import annotations

import os
from pathlib import Path


BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / 'data'
DB_PATH = Path(os.getenv('CRAWLER_DB_PATH', str(DATA_DIR / 'crawler.db')))
SCHEMA_PATH = BASE_DIR / 'db' / 'schema.sql'

DATA_DIR.mkdir(parents=True, exist_ok=True)
