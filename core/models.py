"""
CodeMigrate AI — Database ORM Models for GitHub App & Workspace Integration

Defines SQLAlchemy models for:
- projects
- integration_connections
- repositories
- repository_snapshots
- repository_files
- audit_logs
"""

import uuid
from datetime import datetime, timezone
from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import declarative_base, relationship


Base = declarative_base()


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _uuid() -> str:
    return str(uuid.uuid4())


class Project(Base):
    """Logical migration project scoped to an organization/tenant."""

    __tablename__ = "projects"

    id = Column(String(64), primary_key=True, default=_uuid)
    organization_id = Column(String(128), nullable=False, index=True, default="default-org")
    name = Column(String(255), nullable=False)
    description = Column(Text, nullable=True, default="")
    created_at = Column(DateTime(timezone=True), nullable=False, default=_utcnow)

    repositories = relationship("Repository", back_populates="project", cascade="all, delete-orphan")


class IntegrationConnection(Base):
    """Stores GitHub App installation links (never stores credentials or tokens)."""

    __tablename__ = "integration_connections"
    __table_args__ = (
        UniqueConstraint("organization_id", "provider", "installation_id", name="uq_org_provider_installation"),
    )

    id = Column(String(64), primary_key=True, default=_uuid)
    organization_id = Column(String(128), nullable=False, index=True, default="default-org")
    provider = Column(String(32), nullable=False, default="github")
    installation_id = Column(Integer, nullable=False, index=True)
    account_login = Column(String(255), nullable=False)
    account_type = Column(String(64), nullable=False, default="Organization")
    status = Column(String(32), nullable=False, default="active")
    created_at = Column(DateTime(timezone=True), nullable=False, default=_utcnow)
    updated_at = Column(DateTime(timezone=True), nullable=False, default=_utcnow, onupdate=_utcnow)

    repositories = relationship("Repository", back_populates="connection", cascade="all, delete-orphan")


class Repository(Base):
    """Linked GitHub repository associated with a Project and IntegrationConnection."""

    __tablename__ = "repositories"
    __table_args__ = (
        UniqueConstraint("project_id", "github_repo_id", name="uq_project_github_repo"),
    )

    id = Column(String(64), primary_key=True, default=_uuid)
    organization_id = Column(String(128), nullable=False, index=True, default="default-org")
    project_id = Column(String(64), ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True)
    integration_connection_id = Column(
        String(64),
        ForeignKey("integration_connections.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    github_repo_id = Column(Integer, nullable=False, index=True)
    owner = Column(String(255), nullable=False)
    name = Column(String(255), nullable=False)
    full_name = Column(String(512), nullable=False, index=True)
    default_branch = Column(String(255), nullable=False, default="main")
    clone_url = Column(String(1024), nullable=False)
    is_private = Column(Boolean, nullable=False, default=True)
    created_at = Column(DateTime(timezone=True), nullable=False, default=_utcnow)

    project = relationship("Project", back_populates="repositories")
    connection = relationship("IntegrationConnection", back_populates="repositories")
    snapshots = relationship("RepositorySnapshot", back_populates="repository", cascade="all, delete-orphan")


class RepositorySnapshot(Base):
    """Shallow-cloned isolated repository snapshot at a branch and commit SHA."""

    __tablename__ = "repository_snapshots"

    id = Column(String(64), primary_key=True, default=_uuid)
    organization_id = Column(String(128), nullable=False, index=True, default="default-org")
    repository_id = Column(String(64), ForeignKey("repositories.id", ondelete="CASCADE"), nullable=False, index=True)
    branch = Column(String(255), nullable=False)
    commit_sha = Column(String(64), nullable=False, default="")
    workspace_path = Column(String(1024), nullable=False)
    status = Column(String(32), nullable=False, default="ready")
    file_count = Column(Integer, nullable=False, default=0)
    indexed_at = Column(DateTime(timezone=True), nullable=False, default=_utcnow)

    repository = relationship("Repository", back_populates="snapshots")
    files = relationship("RepositoryFile", back_populates="snapshot", cascade="all, delete-orphan")


class RepositoryFile(Base):
    """Indexed file metadata inside a repository snapshot."""

    __tablename__ = "repository_files"
    __table_args__ = (
        UniqueConstraint("snapshot_id", "file_path", name="uq_snapshot_file_path"),
    )

    id = Column(Integer, primary_key=True, autoincrement=True)
    snapshot_id = Column(String(64), ForeignKey("repository_snapshots.id", ondelete="CASCADE"), nullable=False, index=True)
    file_path = Column(String(1024), nullable=False, index=True)
    language = Column(String(64), nullable=False, default="Unknown")
    sha256 = Column(String(64), nullable=False)
    byte_size = Column(Integer, nullable=False, default=0)

    snapshot = relationship("RepositorySnapshot", back_populates="files")


class AuditLog(Base):
    """Immutable audit trail for integration connections, repository links, and webhooks."""

    __tablename__ = "audit_logs"

    id = Column(Integer, primary_key=True, autoincrement=True)
    organization_id = Column(String(128), nullable=False, index=True, default="default-org")
    actor = Column(String(255), nullable=False, default="system")
    action = Column(String(128), nullable=False, index=True)
    resource_type = Column(String(64), nullable=False)
    resource_id = Column(String(128), nullable=False, default="")
    details_json = Column(Text, nullable=True, default="{}")
    created_at = Column(DateTime(timezone=True), nullable=False, default=_utcnow)
