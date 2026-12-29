from alembic.config import Config
from sqlalchemy import inspect, text

from alembic import command
from app.core.database import engine


def ensure_migration_baseline() -> None:
    tables = set(inspect(engine).get_table_names())
    if not {"users", "scans"}.issubset(tables):
        return

    should_stamp = "alembic_version" not in tables
    if not should_stamp:
        with engine.connect() as connection:
            should_stamp = connection.execute(
                text("SELECT version_num FROM alembic_version")
            ).scalar() is None

    if should_stamp:
        command.stamp(Config("alembic.ini"), "0001")
