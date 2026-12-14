"""
CodeMigrate AI — Isolated Git Workspace Service

Manages shallow-cloned isolated repository snapshots without ever persisting
Git credentials in `.git/config`, the database, or logs.
"""

from __future__ import annotations

import hashlib
import os
import re
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Optional
from urllib.parse import urlparse

from config import WORKSPACES_DIR


IGNORED_PREFIXES = ("node_modules/", ".git/", "dist/", "build/", ".venv/")
MAX_INDEXED_FILE_BYTES = 1_048_576  # 1 MB

_SAFE_SEGMENT_RE = re.compile(r"^[A-Za-z0-9._-]+$")

_EXT_LANGUAGE_MAP = {
    ".py": "Python",
    ".js": "JavaScript",
    ".jsx": "JavaScript (JSX)",
    ".mjs": "JavaScript",
    ".ts": "TypeScript",
    ".tsx": "TypeScript (TSX)",
    ".java": "Java",
    ".kt": "Kotlin",
    ".kts": "Kotlin",
    ".cpp": "C++",
    ".cc": "C++",
    ".cxx": "C++",
    ".c": "C",
    ".h": "C/C++ Header",
    ".hpp": "C++ Header",
    ".rs": "Rust",
    ".go": "Go",
    ".php": "PHP",
    ".phtml": "PHP",
    ".cbl": "COBOL",
    ".cob": "COBOL",
    ".cpy": "COBOL",
    ".css": "CSS",
    ".scss": "SCSS",
    ".html": "HTML",
    ".htm": "HTML",
    ".json": "JSON",
    ".yaml": "YAML",
    ".yml": "YAML",
    ".md": "Markdown",
    ".sql": "SQL",
    ".sh": "Shell",
    ".ps1": "PowerShell",
    ".xml": "XML",
    ".toml": "TOML",
}


class WorkspaceSecurityError(PermissionError):
    """Raised when a path traversal or credential policy violation is detected."""


class WorkspaceGitError(RuntimeError):
    """Raised when a git CLI operation fails (with sensitive headers redacted)."""


@dataclass
class IndexedWorkspaceFile:
    file_path: str
    language: str
    sha256: str
    byte_size: int


@dataclass
class SnapshotCloneResult:
    workspace_path: str
    commit_sha: str
    file_count: int
    files: list[IndexedWorkspaceFile]


def detect_language_from_path(rel_path: str) -> str:
    ext = Path(rel_path).suffix.lower()
    return _EXT_LANGUAGE_MAP.get(ext, "Text" if ext else "Unknown")


def _validate_segment(value: str, field_name: str) -> str:
    cleaned = (value or "").strip()
    if not cleaned or cleaned in (".", "..") or not _SAFE_SEGMENT_RE.match(cleaned):
        raise WorkspaceSecurityError(f"Invalid {field_name} segment: {value!r}")
    return cleaned


def _validate_clone_url(clone_url: str) -> str:
    """Reject clone URLs with embedded credentials (e.g., https://token@github.com/...)."""
    url = (clone_url or "").strip()
    if not url:
        raise ValueError("clone_url cannot be empty")
    parsed = urlparse(url)
    if parsed.scheme in ("http", "https") and (parsed.username or parsed.password):
        raise WorkspaceSecurityError("Clone URL must not embed credentials or Personal Access Tokens")
    return url


def _redact_secrets(text: str, auth_header: Optional[str] = None) -> str:
    """Redact any http.extraheader or basic/bearer auth secrets from git output."""
    if not text:
        return ""
    redacted = text
    if auth_header:
        redacted = redacted.replace(auth_header, "[REDACTED_AUTH_HEADER]")
        if " " in auth_header:
            token_part = auth_header.split()[-1]
            if len(token_part) > 6:
                redacted = redacted.replace(token_part, "[REDACTED]")
    # Generic patterns for safety
    redacted = re.sub(
        r"(AUTHORIZATION:\s*basic\s+)[A-Za-z0-9+/=]+",
        r"\1[REDACTED]",
        redacted,
        flags=re.IGNORECASE,
    )
    redacted = re.sub(
        r"(x-access-token:)[^\s@\"']+",
        r"\1[REDACTED]",
        redacted,
        flags=re.IGNORECASE,
    )
    return redacted


class WorkspaceService:
    """Manages isolated per-tenant, per-project, per-snapshot Git repositories."""

    def __init__(self, workspace_root: Optional[Path] = None):
        self.workspace_root = Path(workspace_root or WORKSPACES_DIR).resolve()
        self.workspace_root.mkdir(parents=True, exist_ok=True)

    def get_snapshot_repo_path(self, tenant_id: str, project_id: str, snapshot_id: str) -> Path:
        """Build and verify `{workspace_root}/{tenant_id}/{project_id}/{snapshot_id}/repo`."""
        t_seg = _validate_segment(tenant_id, "tenant_id")
        p_seg = _validate_segment(project_id, "project_id")
        s_seg = _validate_segment(snapshot_id, "snapshot_id")

        root = self.workspace_root.resolve()
        target = (root / t_seg / p_seg / s_seg / "repo").resolve()
        if not target.is_relative_to(root):
            raise WorkspaceSecurityError("Resolved workspace path escapes workspace_root")
        return target

    def _run_git(
        self,
        args: list[str],
        cwd: Optional[Path] = None,
        auth_header: Optional[str] = None,
        timeout: int = 120,
    ) -> str:
        """Execute git CLI with GIT_TERMINAL_PROMPT=0 and secret redaction on errors."""
        cmd = ["git", "-c", "core.longpaths=true"]
        if auth_header:
            cmd.extend(["-c", f"http.extraheader={auth_header}"])
        cmd.extend(args)

        env = os.environ.copy()
        env["GIT_TERMINAL_PROMPT"] = "0"
        # Prevent inheriting ambient git credential helpers if desired for isolation
        env.setdefault("GCM_INTERACTIVE", "never")

        proc = subprocess.run(
            cmd,
            cwd=str(cwd) if cwd else None,
            env=env,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
        )
        if proc.returncode != 0:
            safe_stderr = _redact_secrets(proc.stderr or proc.stdout or "git command failed", auth_header)
            raise WorkspaceGitError(f"git {' '.join(args[:2])} failed: {safe_stderr.strip()}")
        return proc.stdout

    def clone_snapshot(
        self,
        tenant_id: str,
        project_id: str,
        snapshot_id: str,
        clone_url: str,
        branch: str,
        auth_header: Optional[str] = None,
    ) -> SnapshotCloneResult:
        """
        Clone a shallow (`--depth 1`) snapshot into an isolated directory,
        record `commit_sha`, and index tracked files (`git ls-files`).
        """
        safe_url = _validate_clone_url(clone_url)
        target_dir = self.get_snapshot_repo_path(tenant_id, project_id, snapshot_id)

        if target_dir.exists():
            shutil.rmtree(target_dir, ignore_errors=True)
        target_dir.parent.mkdir(parents=True, exist_ok=True)

        clone_args = ["clone", "--depth", "1"]
        if branch:
            clone_args.extend(["--branch", branch])
        clone_args.extend([safe_url, str(target_dir)])

        self._run_git(clone_args, auth_header=auth_header)

        commit_sha = self._run_git(["rev-parse", "HEAD"], cwd=target_dir).strip()
        indexed_files = self.index_workspace_files(target_dir)

        return SnapshotCloneResult(
            workspace_path=str(target_dir),
            commit_sha=commit_sha,
            file_count=len(indexed_files),
            files=indexed_files,
        )

    def index_workspace_files(self, workspace_path: str | Path) -> list[IndexedWorkspaceFile]:
        """
        Run `git ls-files` and index files, ignoring node_modules/, .git/,
        dist/, build/, .venv/ and files > 1MB, computing SHA-256 hashes.
        """
        root = Path(workspace_path).resolve()
        output = self._run_git(["ls-files", "-z"], cwd=root)
        raw_paths = [p for p in output.split("\x00") if p]

        indexed: list[IndexedWorkspaceFile] = []
        for raw_rel in raw_paths:
            rel = raw_rel.replace("\\", "/").lstrip("/")
            if any(rel == prefix.rstrip("/") or rel.startswith(prefix) or f"/{prefix}" in rel for prefix in IGNORED_PREFIXES):
                continue

            full_path = (root / rel).resolve()
            if not full_path.is_relative_to(root):
                continue
            if not full_path.is_file():
                continue

            try:
                byte_size = full_path.stat().st_size
            except OSError:
                continue

            if byte_size > MAX_INDEXED_FILE_BYTES:
                continue

            hasher = hashlib.sha256()
            with open(full_path, "rb") as f:
                for chunk in iter(lambda: f.read(65536), b""):
                    hasher.update(chunk)

            indexed.append(
                IndexedWorkspaceFile(
                    file_path=rel,
                    language=detect_language_from_path(rel),
                    sha256=hasher.hexdigest(),
                    byte_size=byte_size,
                )
            )

        return indexed

    def read_workspace_file(self, workspace_path: str | Path, file_path: str) -> str:
        """
        Safely read a file inside `workspace_path` with strict
        `.resolve().is_relative_to(root)` path-traversal protection.
        """
        if not file_path or "\x00" in file_path:
            raise WorkspaceSecurityError("Invalid file path")

        # Reject obvious Windows/POSIX absolute paths early
        rel_candidate = Path(file_path)
        if rel_candidate.is_absolute():
            raise WorkspaceSecurityError("Absolute paths are not allowed")

        root = Path(workspace_path).resolve()
        target = (root / rel_candidate).resolve()

        if not target.is_relative_to(root) or target == root:
            raise WorkspaceSecurityError("Path traversal outside workspace root is forbidden")

        # Block reading .git internals
        rel_parts = target.relative_to(root).parts
        if rel_parts and rel_parts[0] == ".git":
            raise WorkspaceSecurityError("Access to .git directory is forbidden")

        if not target.exists() or not target.is_file():
            raise FileNotFoundError(f"File not found: {file_path}")

        if target.stat().st_size > MAX_INDEXED_FILE_BYTES:
            raise ValueError("File exceeds 1MB maximum readable size")

        return target.read_text(encoding="utf-8", errors="replace")

    def create_branch(self, workspace_path: str | Path, branch_name: str) -> str:
        """Create and checkout a new branch inside the isolated workspace."""
        root = Path(workspace_path).resolve()
        clean_branch = (branch_name or "").strip()
        if not clean_branch or clean_branch.startswith("-"):
            raise ValueError(f"Invalid branch name: {branch_name!r}")
        self._run_git(["checkout", "-b", clean_branch], cwd=root)
        return clean_branch

    def commit_changes(
        self,
        workspace_path: str | Path,
        message: str,
        author_name: str = "CodeMigrate AI Bot",
        author_email: str = "codemigrate-bot@users.noreply.github.com",
    ) -> str:
        """Stage all workspace changes and create a git commit, returning commit SHA."""
        root = Path(workspace_path).resolve()
        self._run_git(["add", "-A"], cwd=root)

        # Check if anything is staged
        status_out = self._run_git(["status", "--porcelain"], cwd=root).strip()
        if not status_out:
            return self._run_git(["rev-parse", "HEAD"], cwd=root).strip()

        self._run_git(
            [
                "-c", f"user.name={author_name}",
                "-c", f"user.email={author_email}",
                "commit",
                "-m", message,
            ],
            cwd=root,
        )
        return self._run_git(["rev-parse", "HEAD"], cwd=root).strip()

    def get_diff(self, workspace_path: str | Path, base_ref: Optional[str] = None) -> str:
        """Return git diff for working tree or against `base_ref`."""
        root = Path(workspace_path).resolve()
        if base_ref:
            return self._run_git(["diff", base_ref], cwd=root)
        return self._run_git(["diff"], cwd=root)

    def push_branch(
        self,
        workspace_path: str | Path,
        branch_name: str,
        auth_header: Optional[str] = None,
        remote: str = "origin",
    ) -> str:
        """Push a branch using ephemeral `http.extraheader` (never saved to `.git/config`)."""
        root = Path(workspace_path).resolve()
        clean_branch = (branch_name or "").strip()
        if not clean_branch or clean_branch.startswith("-"):
            raise ValueError(f"Invalid branch name: {branch_name!r}")
        return self._run_git(
            ["push", "-u", remote, clean_branch],
            cwd=root,
            auth_header=auth_header,
        )


workspace_service = WorkspaceService()
