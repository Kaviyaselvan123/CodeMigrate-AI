"""
CodeMigrate AI — Database Engine, Session Management & Alembic Migration Runner
"""

from contextlib import contextmanager
from pathlib import Path
from typing import Generator, Optional

from sqlalchemy import create_engine, event
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from config import BASE_DIR, DATABASE_URL
from core.models import Base, Project


def _build_engine(db_url: str) -> Engine:
    connect_args = {}
    if db_url.startswith("sqlite"):
        connect_args["check_same_thread"] = False
    eng = create_engine(db_url, connect_args=connect_args, future=True)

    if db_url.startswith("sqlite"):
        @event.listens_for(eng, "connect")
        def _set_sqlite_pragma(dbapi_connection, _connection_record):
            cursor = dbapi_connection.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.close()

    return eng


engine: Engine = _build_engine(DATABASE_URL)
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)


def configure_database(db_url: str) -> Engine:
    """Reconfigure the global engine/SessionLocal (primarily for isolated tests)."""
    global engine, SessionLocal
    engine.dispose()
    engine = _build_engine(db_url)
    SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)
    return engine


def run_migrations(db_url: Optional[str] = None) -> None:
    """Run Alembic migrations to head for the given database URL."""
    from alembic import command
    from alembic.config import Config

    alembic_ini = BASE_DIR / "alembic.ini"
    alembic_cfg = Config(str(alembic_ini))
    alembic_cfg.set_main_option("script_location", str(BASE_DIR / "alembic").replace("%", "%%"))
    target_url = db_url or engine.url.render_as_string(hide_password=False)
    alembic_cfg.set_main_option("sqlalchemy.url", target_url.replace("%", "%%"))
    command.upgrade(alembic_cfg, "head")


def ensure_default_project(db: Session, organization_id: str = "default-org") -> Project:
    """Ensure a default migration project exists for the organization."""
    proj = (
        db.query(Project)
        .filter(Project.organization_id == organization_id)
        .order_by(Project.created_at.asc())
        .first()
    )
    if not proj:
        proj = Project(
            id=f"default-{organization_id}" if organization_id != "default-org" else "default-project",
            organization_id=organization_id,
            name="Default Migration Project",
            description="Default CodeMigrate AI workspace project",
        )
        db.add(proj)
        db.commit()
        db.refresh(proj)
    return proj


def init_db(use_alembic: bool = True) -> None:
    """Initialize database schema via Alembic (or metadata fallback) and seed default project."""
    db_path = Path(engine.url.database) if engine.url.database and engine.url.database != ":memory:" else None
    if db_path:
        db_path.parent.mkdir(parents=True, exist_ok=True)

    if use_alembic and (BASE_DIR / "alembic.ini").exists():
        run_migrations(engine.url.render_as_string(hide_password=False))
    else:
        Base.metadata.create_all(bind=engine)

    with SessionLocal() as db:
        ensure_default_project(db, "default-org")


def get_db() -> Generator[Session, None, None]:
    """FastAPI dependency yielding a SQLAlchemy session."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


@contextmanager
def session_scope() -> Generator[Session, None, None]:
    """Context manager for programmatic database operations."""
    db = SessionLocal()
    try:
        yield db
        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()
