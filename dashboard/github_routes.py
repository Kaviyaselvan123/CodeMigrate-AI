"""
CodeMigrate AI — GitHub App & Isolated Workspace REST API Routes (/api/v1/...)
"""

from __future__ import annotations

import json
import os
import shutil
import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

from fastapi import APIRouter, Depends, Header, HTTPException, Query, Request
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from core.database import ensure_default_project, get_db
from core.github_app_service import GitHubAppAPIError, GitHubAppConfigError, GitHubAppService, github_app_service
from core.models import (
    AuditLog,
    IntegrationConnection,
    Project,
    Repository,
    RepositoryFile,
    RepositorySnapshot,
)
from core.workspace_service import WorkspaceGitError, WorkspaceSecurityError, WorkspaceService, workspace_service


router = APIRouter(prefix="/api/v1", tags=["github-integration"])


# ── Dependency Overrides (for testing / injection) ────────────────────────

def get_github_app_service() -> GitHubAppService:
    return github_app_service


def get_workspace_service() -> WorkspaceService:
    return workspace_service


# ── Tenant & RBAC Context ─────────────────────────────────────────────────

@dataclass
class TenantContext:
    organization_id: str
    role: str
    actor: str


def get_tenant_context(
    x_tenant_id: Optional[str] = Header(default=None, alias="X-Tenant-Id"),
    x_organization_id: Optional[str] = Header(default=None, alias="X-Organization-Id"),
    x_user_role: Optional[str] = Header(default=None, alias="X-User-Role"),
    x_actor: Optional[str] = Header(default=None, alias="X-Actor"),
) -> TenantContext:
    """
    Resolve tenant & role context.
    Defaults to local single-tenant admin (`default-org` / `admin`) when headers
    are omitted by the local dashboard UI, while enforcing strict tenant isolation
    and RBAC whenever tenant/role headers are provided (or when GITHUB_RBAC_STRICT=true).
    """
    strict = os.getenv("GITHUB_RBAC_STRICT", "false").lower() == "true"
    org_id = (x_tenant_id or x_organization_id or "").strip()
    role = (x_user_role or "").strip().lower()
    actor = (x_actor or "").strip()

    if strict and (not org_id or not role):
        raise HTTPException(status_code=401, detail="X-Tenant-Id and X-User-Role headers are required")

    return TenantContext(
        organization_id=org_id or "default-org",
        role=role or "admin",
        actor=actor or "local-admin",
    )


def _require_admin(ctx: TenantContext) -> None:
    if ctx.role != "admin":
        raise HTTPException(status_code=403, detail="Admin role required for GitHub App connection management")


def _record_audit(
    db: Session,
    organization_id: str,
    actor: str,
    action: str,
    resource_type: str,
    resource_id: str,
    details: Optional[dict] = None,
) -> None:
    entry = AuditLog(
        organization_id=organization_id,
        actor=actor,
        action=action,
        resource_type=resource_type,
        resource_id=str(resource_id),
        details_json=json.dumps(details or {}),
    )
    db.add(entry)


# ── Pydantic Request Schemas ──────────────────────────────────────────────

class ConnectInstallationRequest(BaseModel):
    installation_id: int = Field(..., gt=0)


class CreateProjectRequest(BaseModel):
    name: str = Field(..., min_length=1, max_length=255)
    description: str = ""


class LinkRepositoryRequest(BaseModel):
    project_id: str = Field(..., min_length=1)
    connection_id: str = Field(..., min_length=1)
    owner: str = Field(..., min_length=1)
    name: str = Field(..., min_length=1)


class CreateSnapshotRequest(BaseModel):
    branch: Optional[str] = None


class CreatePullRequestPayload(BaseModel):
    branch_name: str = Field(..., min_length=1)
    title: str = Field(..., min_length=1)
    body: str = ""
    base_branch: Optional[str] = None
    migrated_dir: Optional[str] = None


# ── Serializers ───────────────────────────────────────────────────────────

def _serialize_connection(conn: IntegrationConnection) -> dict:
    return {
        "id": conn.id,
        "organization_id": conn.organization_id,
        "provider": conn.provider,
        "installation_id": conn.installation_id,
        "account_login": conn.account_login,
        "account_type": conn.account_type,
        "status": conn.status,
        "created_at": conn.created_at.isoformat() if conn.created_at else None,
        "updated_at": conn.updated_at.isoformat() if conn.updated_at else None,
    }


def _serialize_repo(repo: Repository, latest_snapshot: Optional[RepositorySnapshot] = None) -> dict:
    return {
        "id": repo.id,
        "organization_id": repo.organization_id,
        "project_id": repo.project_id,
        "integration_connection_id": repo.integration_connection_id,
        "github_repo_id": repo.github_repo_id,
        "owner": repo.owner,
        "name": repo.name,
        "full_name": repo.full_name,
        "default_branch": repo.default_branch,
        "clone_url": repo.clone_url,
        "is_private": repo.is_private,
        "created_at": repo.created_at.isoformat() if repo.created_at else None,
        "latest_snapshot": _serialize_snapshot(latest_snapshot) if latest_snapshot else None,
    }


def _serialize_snapshot(snap: RepositorySnapshot) -> dict:
    return {
        "id": snap.id,
        "organization_id": snap.organization_id,
        "repository_id": snap.repository_id,
        "branch": snap.branch,
        "commit_sha": snap.commit_sha,
        "workspace_path": snap.workspace_path,
        "status": snap.status,
        "file_count": snap.file_count,
        "indexed_at": snap.indexed_at.isoformat() if snap.indexed_at else None,
    }


# ── 1. GitHub App Configuration Status ────────────────────────────────────

@router.get("/integrations/github/status")
async def github_integration_status(
    gh: GitHubAppService = Depends(get_github_app_service),
):
    """Return GitHub App configuration readiness without exposing secrets."""
    return gh.get_status()


# ── 2. GitHub App Connections (Admin RBAC + Audit Log) ────────────────────

@router.post("/integrations/github/connections", status_code=201)
async def connect_github_installation(
    payload: ConnectInstallationRequest,
    ctx: TenantContext = Depends(get_tenant_context),
    db: Session = Depends(get_db),
    gh: GitHubAppService = Depends(get_github_app_service),
):
    """Verify a GitHub App installation live and bind it to the current organization."""
    _require_admin(ctx)

    try:
        inst_data = gh.get_installation(payload.installation_id)
    except GitHubAppConfigError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except GitHubAppAPIError as e:
        status = 404 if e.status_code == 404 else 502
        raise HTTPException(status_code=status, detail=str(e))

    account = inst_data.get("account") or {}
    account_login = account.get("login") or f"installation-{payload.installation_id}"
    account_type = account.get("type") or "Organization"

    conn = (
        db.query(IntegrationConnection)
        .filter(
            IntegrationConnection.organization_id == ctx.organization_id,
            IntegrationConnection.provider == "github",
            IntegrationConnection.installation_id == payload.installation_id,
        )
        .first()
    )
    if conn:
        conn.account_login = account_login
        conn.account_type = account_type
        conn.status = "active"
    else:
        conn = IntegrationConnection(
            organization_id=ctx.organization_id,
            provider="github",
            installation_id=payload.installation_id,
            account_login=account_login,
            account_type=account_type,
            status="active",
        )
        db.add(conn)

    db.flush()
    _record_audit(
        db,
        organization_id=ctx.organization_id,
        actor=ctx.actor,
        action="github.connection.connected",
        resource_type="integration_connection",
        resource_id=conn.id,
        details={"installation_id": payload.installation_id, "account_login": account_login},
    )
    db.commit()
    db.refresh(conn)
    return _serialize_connection(conn)


@router.get("/integrations/github/connections")
async def list_github_connections(
    ctx: TenantContext = Depends(get_tenant_context),
    db: Session = Depends(get_db),
):
    """List GitHub App connections for the current tenant."""
    conns = (
        db.query(IntegrationConnection)
        .filter(
            IntegrationConnection.organization_id == ctx.organization_id,
            IntegrationConnection.provider == "github",
        )
        .order_by(IntegrationConnection.created_at.desc())
        .all()
    )
    return {"connections": [_serialize_connection(c) for c in conns]}


@router.delete("/integrations/github/connections/{connection_id}")
async def disconnect_github_installation(
    connection_id: str,
    ctx: TenantContext = Depends(get_tenant_context),
    db: Session = Depends(get_db),
    gh: GitHubAppService = Depends(get_github_app_service),
):
    """Disconnect a GitHub App installation (admin RBAC + tenant check + audit log)."""
    _require_admin(ctx)

    conn = db.query(IntegrationConnection).filter(IntegrationConnection.id == connection_id).first()
    if not conn:
        raise HTTPException(status_code=404, detail="Integration connection not found")
    if conn.organization_id != ctx.organization_id:
        raise HTTPException(status_code=403, detail="Cross-tenant access to integration connection forbidden")

    inst_id = conn.installation_id
    gh.clear_cached_tokens(inst_id)

    _record_audit(
        db,
        organization_id=ctx.organization_id,
        actor=ctx.actor,
        action="github.connection.disconnected",
        resource_type="integration_connection",
        resource_id=conn.id,
        details={"installation_id": inst_id, "account_login": conn.account_login},
    )
    db.delete(conn)
    db.commit()
    return {"status": "disconnected", "id": connection_id}


@router.get("/integrations/github/connections/{connection_id}/repositories")
async def list_connection_repositories(
    connection_id: str,
    ctx: TenantContext = Depends(get_tenant_context),
    db: Session = Depends(get_db),
    gh: GitHubAppService = Depends(get_github_app_service),
):
    """List repositories exposed by a connected GitHub App installation."""
    conn = db.query(IntegrationConnection).filter(IntegrationConnection.id == connection_id).first()
    if not conn:
        raise HTTPException(status_code=404, detail="Integration connection not found")
    if conn.organization_id != ctx.organization_id:
        raise HTTPException(status_code=403, detail="Cross-tenant access to integration connection forbidden")

    try:
        repos = gh.list_installation_repositories(conn.installation_id)
    except GitHubAppConfigError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except GitHubAppAPIError as e:
        raise HTTPException(status_code=502, detail=str(e))

    formatted = [
        {
            "github_repo_id": r.get("id"),
            "owner": (r.get("owner") or {}).get("login") or r.get("full_name", "").split("/")[0],
            "name": r.get("name"),
            "full_name": r.get("full_name"),
            "default_branch": r.get("default_branch") or "main",
            "clone_url": r.get("clone_url"),
            "is_private": bool(r.get("private", True)),
            "description": r.get("description") or "",
            "language": r.get("language") or "",
        }
        for r in repos
    ]
    return {"repositories": formatted}


# ── 3. Projects (Target Project Picker for CodeMigrate AI) ────────────────

@router.get("/projects")
async def list_projects(
    ctx: TenantContext = Depends(get_tenant_context),
    db: Session = Depends(get_db),
):
    """List projects for the current organization (auto-seeds default project)."""
    ensure_default_project(db, ctx.organization_id)
    projects = (
        db.query(Project)
        .filter(Project.organization_id == ctx.organization_id)
        .order_by(Project.created_at.asc())
        .all()
    )
    return {
        "projects": [
            {
                "id": p.id,
                "organization_id": p.organization_id,
                "name": p.name,
                "description": p.description or "",
                "created_at": p.created_at.isoformat() if p.created_at else None,
            }
            for p in projects
        ]
    }


@router.post("/projects", status_code=201)
async def create_project(
    payload: CreateProjectRequest,
    ctx: TenantContext = Depends(get_tenant_context),
    db: Session = Depends(get_db),
):
    """Create a new target migration project for the current organization."""
    proj = Project(
        organization_id=ctx.organization_id,
        name=payload.name.strip(),
        description=payload.description.strip(),
    )
    db.add(proj)
    db.commit()
    db.refresh(proj)
    return {
        "id": proj.id,
        "organization_id": proj.organization_id,
        "name": proj.name,
        "description": proj.description or "",
        "created_at": proj.created_at.isoformat() if proj.created_at else None,
    }


# ── 4. Linked Repositories & Live GitHub Metadata ─────────────────────────

def _get_authorized_repo(db: Session, repo_id: str, ctx: TenantContext) -> Repository:
    repo = db.query(Repository).filter(Repository.id == repo_id).first()
    if not repo:
        raise HTTPException(status_code=404, detail="Repository not found")
    if repo.organization_id != ctx.organization_id:
        raise HTTPException(status_code=403, detail="Cross-tenant access to repository forbidden")
    return repo


def _get_authorized_snapshot(db: Session, snapshot_id: str, ctx: TenantContext) -> RepositorySnapshot:
    snap = db.query(RepositorySnapshot).filter(RepositorySnapshot.id == snapshot_id).first()
    if not snap:
        raise HTTPException(status_code=404, detail="Repository snapshot not found")
    if snap.organization_id != ctx.organization_id:
        raise HTTPException(status_code=403, detail="Cross-tenant access to snapshot forbidden")
    return snap


@router.post("/repositories", status_code=201)
async def link_repository(
    payload: LinkRepositoryRequest,
    ctx: TenantContext = Depends(get_tenant_context),
    db: Session = Depends(get_db),
    gh: GitHubAppService = Depends(get_github_app_service),
):
    """Link a GitHub repository from an active installation to a target Project."""
    conn = db.query(IntegrationConnection).filter(IntegrationConnection.id == payload.connection_id).first()
    if not conn:
        raise HTTPException(status_code=404, detail="Integration connection not found")
    if conn.organization_id != ctx.organization_id:
        raise HTTPException(status_code=403, detail="Cross-tenant access to integration connection forbidden")

    proj = db.query(Project).filter(Project.id == payload.project_id).first()
    if not proj:
        if payload.project_id in ("default-project", f"default-{ctx.organization_id}"):
            proj = ensure_default_project(db, ctx.organization_id)
        else:
            raise HTTPException(status_code=404, detail="Target project not found")
    if proj.organization_id != ctx.organization_id:
        raise HTTPException(status_code=403, detail="Cross-tenant access to project forbidden")

    try:
        gh_repo = gh.get_repository(conn.installation_id, payload.owner, payload.name)
    except GitHubAppConfigError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except GitHubAppAPIError as e:
        status = 404 if e.status_code == 404 else 502
        raise HTTPException(status_code=status, detail=str(e))

    github_repo_id = int(gh_repo["id"])
    owner_login = (gh_repo.get("owner") or {}).get("login") or payload.owner
    repo_name = gh_repo.get("name") or payload.name
    full_name = gh_repo.get("full_name") or f"{owner_login}/{repo_name}"
    default_branch = gh_repo.get("default_branch") or "main"
    clone_url = gh_repo.get("clone_url") or f"https://github.com/{full_name}.git"
    is_private = bool(gh_repo.get("private", True))

    existing = (
        db.query(Repository)
        .filter(Repository.project_id == proj.id, Repository.github_repo_id == github_repo_id)
        .first()
    )
    if existing:
        existing.integration_connection_id = conn.id
        existing.default_branch = default_branch
        existing.clone_url = clone_url
        existing.is_private = is_private
        repo_row = existing
    else:
        repo_row = Repository(
            organization_id=ctx.organization_id,
            project_id=proj.id,
            integration_connection_id=conn.id,
            github_repo_id=github_repo_id,
            owner=owner_login,
            name=repo_name,
            full_name=full_name,
            default_branch=default_branch,
            clone_url=clone_url,
            is_private=is_private,
        )
        db.add(repo_row)

    db.flush()
    _record_audit(
        db,
        organization_id=ctx.organization_id,
        actor=ctx.actor,
        action="github.repository.linked",
        resource_type="repository",
        resource_id=repo_row.id,
        details={"project_id": proj.id, "full_name": full_name},
    )
    db.commit()
    db.refresh(repo_row)
    return _serialize_repo(repo_row)


@router.get("/repositories")
async def list_repositories(
    project_id: Optional[str] = Query(default=None),
    ctx: TenantContext = Depends(get_tenant_context),
    db: Session = Depends(get_db),
):
    """List repositories authorized for the current organization."""
    query = db.query(Repository).filter(Repository.organization_id == ctx.organization_id)
    if project_id:
        query = query.filter(Repository.project_id == project_id)
    repos = query.order_by(Repository.created_at.desc()).all()

    items = []
    for repo in repos:
        latest = (
            db.query(RepositorySnapshot)
            .filter(RepositorySnapshot.repository_id == repo.id)
            .order_by(RepositorySnapshot.indexed_at.desc())
            .first()
        )
        items.append(_serialize_repo(repo, latest))
    return {"repositories": items}


@router.get("/repositories/{repo_id}/branches")
async def list_repository_branches(
    repo_id: str,
    ctx: TenantContext = Depends(get_tenant_context),
    db: Session = Depends(get_db),
    gh: GitHubAppService = Depends(get_github_app_service),
):
    """Proxy live branches from GitHub for a linked repository."""
    repo = _get_authorized_repo(db, repo_id, ctx)
    conn = repo.connection
    try:
        branches = gh.list_branches(conn.installation_id, repo.owner, repo.name)
    except GitHubAppAPIError as e:
        raise HTTPException(status_code=502, detail=str(e))
    return {
        "branches": [
            {
                "name": b.get("name"),
                "protected": bool(b.get("protected", False)),
                "commit_sha": (b.get("commit") or {}).get("sha", ""),
            }
            for b in branches
        ]
    }


@router.get("/repositories/{repo_id}/commits")
async def list_repository_commits(
    repo_id: str,
    branch: Optional[str] = Query(default=None),
    ctx: TenantContext = Depends(get_tenant_context),
    db: Session = Depends(get_db),
    gh: GitHubAppService = Depends(get_github_app_service),
):
    """Proxy recent commits from GitHub for a linked repository."""
    repo = _get_authorized_repo(db, repo_id, ctx)
    conn = repo.connection
    try:
        commits = gh.list_commits(conn.installation_id, repo.owner, repo.name, branch=branch or repo.default_branch)
    except GitHubAppAPIError as e:
        raise HTTPException(status_code=502, detail=str(e))
    return {
        "commits": [
            {
                "sha": c.get("sha", ""),
                "short_sha": (c.get("sha") or "")[:7],
                "message": ((c.get("commit") or {}).get("message") or "").splitlines()[0]
                if (c.get("commit") or {}).get("message")
                else "",
                "author": ((c.get("commit") or {}).get("author") or {}).get("name")
                or (c.get("author") or {}).get("login")
                or "unknown",
                "date": ((c.get("commit") or {}).get("author") or {}).get("date") or "",
            }
            for c in commits
        ]
    }


# ── 5. Isolated Snapshot Cloning & File Inspection ────────────────────────

@router.post("/repositories/{repo_id}/snapshots", status_code=201)
async def create_repository_snapshot(
    repo_id: str,
    payload: Optional[CreateSnapshotRequest] = None,
    ctx: TenantContext = Depends(get_tenant_context),
    db: Session = Depends(get_db),
    gh: GitHubAppService = Depends(get_github_app_service),
    ws: WorkspaceService = Depends(get_workspace_service),
):
    """Clone a shallow isolated snapshot of a repository branch and index its files."""
    repo = _get_authorized_repo(db, repo_id, ctx)
    conn = repo.connection
    target_branch = (payload.branch if payload and payload.branch else repo.default_branch) or "main"

    try:
        auth_header = gh.get_git_auth_header(conn.installation_id)
    except GitHubAppConfigError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except GitHubAppAPIError as e:
        raise HTTPException(status_code=502, detail=str(e))

    snapshot_id = str(uuid.uuid4())
    try:
        clone_res = ws.clone_snapshot(
            tenant_id=ctx.organization_id,
            project_id=repo.project_id,
            snapshot_id=snapshot_id,
            clone_url=repo.clone_url,
            branch=target_branch,
            auth_header=auth_header,
        )
    except (WorkspaceGitError, WorkspaceSecurityError, ValueError) as e:
        raise HTTPException(status_code=502, detail=f"Snapshot clone failed: {e}")

    snap = RepositorySnapshot(
        id=snapshot_id,
        organization_id=ctx.organization_id,
        repository_id=repo.id,
        branch=target_branch,
        commit_sha=clone_res.commit_sha,
        workspace_path=clone_res.workspace_path,
        status="ready",
        file_count=clone_res.file_count,
    )
    db.add(snap)
    db.flush()

    for f in clone_res.files:
        db.add(
            RepositoryFile(
                snapshot_id=snap.id,
                file_path=f.file_path,
                language=f.language,
                sha256=f.sha256,
                byte_size=f.byte_size,
            )
        )

    _record_audit(
        db,
        organization_id=ctx.organization_id,
        actor=ctx.actor,
        action="github.snapshot.cloned",
        resource_type="repository_snapshot",
        resource_id=snap.id,
        details={"repository_id": repo.id, "branch": target_branch, "commit_sha": clone_res.commit_sha},
    )
    db.commit()
    db.refresh(snap)
    return _serialize_snapshot(snap)


@router.get("/repositories/{repo_id}/snapshots")
async def list_repository_snapshots(
    repo_id: str,
    ctx: TenantContext = Depends(get_tenant_context),
    db: Session = Depends(get_db),
):
    """List cloned snapshots for an authorized repository."""
    repo = _get_authorized_repo(db, repo_id, ctx)
    snaps = (
        db.query(RepositorySnapshot)
        .filter(RepositorySnapshot.repository_id == repo.id)
        .order_by(RepositorySnapshot.indexed_at.desc())
        .all()
    )
    return {"snapshots": [_serialize_snapshot(s) for s in snaps]}


@router.get("/repositories/snapshots/{snapshot_id}/files")
async def list_snapshot_files(
    snapshot_id: str,
    q: Optional[str] = Query(default=None),
    ctx: TenantContext = Depends(get_tenant_context),
    db: Session = Depends(get_db),
):
    """Search and list indexed files in a repository snapshot."""
    snap = _get_authorized_snapshot(db, snapshot_id, ctx)
    query = db.query(RepositoryFile).filter(RepositoryFile.snapshot_id == snap.id)
    if q:
        like_pat = f"%{q.strip()}%"
        query = query.filter(
            (RepositoryFile.file_path.ilike(like_pat)) | (RepositoryFile.language.ilike(like_pat))
        )
    files = query.order_by(RepositoryFile.file_path.asc()).all()
    return {
        "snapshot_id": snap.id,
        "file_count": len(files),
        "files": [
            {
                "file_path": f.file_path,
                "language": f.language,
                "sha256": f.sha256,
                "byte_size": f.byte_size,
            }
            for f in files
        ],
    }


@router.get("/repositories/snapshots/{snapshot_id}/file-content")
async def get_snapshot_file_content(
    snapshot_id: str,
    path: str = Query(..., min_length=1),
    ctx: TenantContext = Depends(get_tenant_context),
    db: Session = Depends(get_db),
    ws: WorkspaceService = Depends(get_workspace_service),
):
    """Safely read source contents from an isolated workspace snapshot."""
    snap = _get_authorized_snapshot(db, snapshot_id, ctx)
    try:
        content = ws.read_workspace_file(snap.workspace_path, path)
    except WorkspaceSecurityError as e:
        raise HTTPException(status_code=403, detail=str(e))
    except FileNotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

    return {
        "snapshot_id": snap.id,
        "path": path,
        "content": content,
        "byte_size": len(content.encode("utf-8")),
    }


# ── 6. CodeMigrate AI Pipeline & PR Integration ───────────────────────────

@router.post("/repositories/snapshots/{snapshot_id}/scan-for-migration")
async def scan_snapshot_for_migration(
    snapshot_id: str,
    ctx: TenantContext = Depends(get_tenant_context),
    db: Session = Depends(get_db),
):
    """
    Scan an isolated GitHub snapshot workspace for CodeMigrate AI's migration pipeline,
    returning file details and suggested adapters in the exact format used by the dashboard.
    """
    from dashboard.app import _detect_file_language_and_adapter

    snap = _get_authorized_snapshot(db, snapshot_id, ctx)
    root = Path(snap.workspace_path).resolve()
    if not root.is_dir():
        raise HTTPException(status_code=404, detail="Snapshot workspace directory missing on disk")

    files = db.query(RepositoryFile).filter(RepositoryFile.snapshot_id == snap.id).order_by(RepositoryFile.file_path.asc()).all()
    file_details = []
    for f in files:
        full_path = (root / f.file_path).resolve()
        if not full_path.is_relative_to(root) or not full_path.is_file():
            continue
        meta = _detect_file_language_and_adapter(f.file_path, full_path)
        file_details.append({
            "path": f.file_path,
            "name": full_path.name,
            "extension": full_path.suffix.lower(),
            "size": f.byte_size,
            "detected_language": meta["detected_language"],
            "suggested_adapter": meta["suggested_adapter"],
        })

    return {
        "session_id": f"github_{snap.id}",
        "snapshot_id": snap.id,
        "source_dir": str(root),
        "file_count": len(file_details),
        "files": [f["path"] for f in file_details],
        "file_details": file_details,
    }


@router.post("/repositories/snapshots/{snapshot_id}/create-pr", status_code=201)
async def create_pull_request_from_snapshot(
    snapshot_id: str,
    payload: CreatePullRequestPayload,
    ctx: TenantContext = Depends(get_tenant_context),
    db: Session = Depends(get_db),
    gh: GitHubAppService = Depends(get_github_app_service),
    ws: WorkspaceService = Depends(get_workspace_service),
):
    """
    Apply migrated output (if provided) into the isolated workspace, commit to a new branch,
    push via ephemeral `http.extraheader`, and open a Pull Request via the GitHub App.
    """
    snap = _get_authorized_snapshot(db, snapshot_id, ctx)
    repo = snap.repository
    conn = repo.connection
    workspace_root = Path(snap.workspace_path).resolve()

    if payload.migrated_dir:
        mig_root = Path(payload.migrated_dir).resolve()
        if not mig_root.is_dir():
            raise HTTPException(status_code=400, detail="migrated_dir does not exist")
        for item in mig_root.rglob("*"):
            if item.is_file() and item.name != "project_blueprint.json":
                rel = item.relative_to(mig_root)
                dest = (workspace_root / rel).resolve()
                if dest.is_relative_to(workspace_root):
                    dest.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(item, dest)

    try:
        ws.create_branch(workspace_root, payload.branch_name)
        commit_sha = ws.commit_changes(workspace_root, payload.title)
        auth_header = gh.get_git_auth_header(conn.installation_id)
        ws.push_branch(workspace_root, payload.branch_name, auth_header=auth_header)
        pr = gh.create_pull_request(
            installation_id=conn.installation_id,
            owner=repo.owner,
            repo=repo.name,
            title=payload.title,
            head=payload.branch_name,
            base=payload.base_branch or snap.branch or repo.default_branch,
            body=payload.body,
        )
    except (WorkspaceGitError, WorkspaceSecurityError, ValueError) as e:
        raise HTTPException(status_code=502, detail=f"Git branch/push failed: {e}")
    except GitHubAppAPIError as e:
        raise HTTPException(status_code=502, detail=str(e))

    _record_audit(
        db,
        organization_id=ctx.organization_id,
        actor=ctx.actor,
        action="github.pull_request.created",
        resource_type="repository",
        resource_id=repo.id,
        details={"branch": payload.branch_name, "commit_sha": commit_sha, "pr_number": pr.get("number")},
    )
    db.commit()
    return {"pull_request": pr, "commit_sha": commit_sha, "branch": payload.branch_name}


# ── 7. GitHub Webhook Receiver (HMAC-SHA256) ──────────────────────────────

@router.post("/webhooks/github")
async def github_webhook(
    request: Request,
    x_hub_signature_256: Optional[str] = Header(default=None, alias="X-Hub-Signature-256"),
    x_github_event: str = Header(default="ping", alias="X-GitHub-Event"),
    db: Session = Depends(get_db),
    gh: GitHubAppService = Depends(get_github_app_service),
):
    """Receive GitHub App webhooks and verify `X-Hub-Signature-256` via HMAC-SHA256."""
    body = await request.body()
    if not gh.verify_webhook_signature(body, x_hub_signature_256):
        raise HTTPException(status_code=401, detail="Invalid or missing X-Hub-Signature-256")

    try:
        event_payload = json.loads(body.decode("utf-8")) if body else {}
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid JSON webhook payload")

    installation_id = (event_payload.get("installation") or {}).get("id")
    action = event_payload.get("action", "")

    if x_github_event == "installation" and installation_id:
        conns = (
            db.query(IntegrationConnection)
            .filter(IntegrationConnection.installation_id == int(installation_id))
            .all()
        )
        for conn in conns:
            if action in ("deleted", "suspend"):
                conn.status = "suspended" if action == "suspend" else "deleted"
            elif action in ("created", "unsuspend"):
                conn.status = "active"

    _record_audit(
        db,
        organization_id="system",
        actor="github-webhook",
        action=f"github.webhook.{x_github_event}",
        resource_type="webhook",
        resource_id=str(installation_id or ""),
        details={"event": x_github_event, "action": action},
    )
    db.commit()
    return {"status": "accepted", "event": x_github_event, "action": action}
