import pytest
import sys
import os
import tempfile

# Make sure app package is importable
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app import database as db


@pytest.fixture(autouse=True)
def isolated_db(tmp_path):
    """Give every test its own fresh SQLite database so tests never interfere."""
    db.DB_PATH = tmp_path / "test.db"
    db.init_db()
    yield
    # tmp_path is cleaned up automatically by pytest
