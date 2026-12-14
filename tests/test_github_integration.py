"""
Automated Integration Tests for GitHub App Repository Integration & Isolated Git Workspaces.

Uses:
- Dynamically generated RS256 private key
- Mocked GitHub REST HTTP transport (httpx.MockTransport)
- Real local bare git repository for shallow cloning, branching, diffing, and pushing
- Isolated temporary SQLite database migrated via Alembic
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import subprocess
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

import httpx
import jwt
import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from httpx import ASGITransport, AsyncClient

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))

from core.database import configure_database, init_db, session_scope
from core.github_app_service import GitHubAppService
from core.models import AuditLog, RepositoryFile
from core.workspace_service import WorkspaceGitError, WorkspaceSecurityError, WorkspaceService
from dashboard.app import app
from dashboard.github_routes import get_github_app_service, get_workspace_service


def _generate_rs256_keypair() -> tuple[str, str]:
    private_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    pem_private = private_key.private_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PrivateFormat.PKCS8,
        encryption_algorithm=serialization.NoEncryption(),
    ).decode("utf-8")
    pem_public = private_key.public_key().public_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PublicFormat.SubjectPublicKeyInfo,
    ).decode("utf-8")
    return pem_private, pem_public


def _git(args: list[str], cwd: Path) -> str:
    proc = subprocess.run(
        ["git", *args],
        cwd=str(cwd),
        capture_output=True,
        text=True,
        check=True,
    )
    return proc.stdout.strip()


def _create_local_bare_repo(tmp_path: Path) -> tuple[Path, str]:
    """Create a real local bare git repo with main branch, ignored dirs, and >1MB file."""
    work_dir = tmp_path / "seed_repo"
    bare_dir = tmp_path / "remote_repo.git"
    work_dir.mkdir(parents=True)

    _git(["init", "-b", "main"], cwd=work_dir)
    _git(["config", "user.name", "Seed User"], cwd=work_dir)
    _git(["config", "user.email", "seed@example.com"], cwd=work_dir)

    (work_dir / "app.py").write_text("print 'hello legacy'\n", encoding="utf-8")
    (work_dir / "src").mkdir()
    (work_dir / "src" / "utils.py").write_text("def add(a, b):\n    return a + b\n", encoding="utf-8")

    # Ignored directories & oversized file (>1MB) even if tracked in git
    (work_dir / "node_modules").mkdir()
    (work_dir / "node_modules" / "pkg.js").write_text("module.exports = {};\n", encoding="utf-8")
    (work_dir / "dist").mkdir()
    (work_dir / "dist" / "bundle.js").write_text("var x=1;\n", encoding="utf-8")
    (work_dir / ".venv").mkdir()
    (work_dir / ".venv" / "pyvenv.cfg").write_text("home = /usr/bin\n", encoding="utf-8")
    (work_dir / "large_asset.bin").write_bytes(b"A" * (1_048_576 + 100))

    _git(["add", "-A"], cwd=work_dir)
    _git(["commit", "-m", "Initial legacy commit"], cwd=work_dir)
    head_sha = _git(["rev-parse", "HEAD"], cwd=work_dir)

    _git(["clone", "--bare", str(work_dir), str(bare_dir)], cwd=tmp_path)
    return bare_dir, head_sha


@pytest.fixture
def github_test_env(tmp_path: Path):
    """Set up isolated DB (migrated via Alembic), generated RS256 key, local git repo, and mocked GitHub API."""
    priv_pem, pub_pem = _generate_rs256_keypair()
    key_path = tmp_path / "github_app.pem"
    key_path.write_text(priv_pem, encoding="utf-8")

    bare_repo_dir, head_sha = _create_local_bare_repo(tmp_path)
    db_path = tmp_path / "test_github.db"
    configure_database(f"sqlite:///{db_path.as_posix()}")
    init_db(use_alembic=True)

    ws_root = tmp_path / "workspaces"
    workspace_svc = WorkspaceService(workspace_root=ws_root)

    fake_clock = [time.time()]
    token_counter = [0]
    seen_requests: list[tuple[str, str]] = []
    webhook_secret = "super-secret-webhook-key"
    installation_token_prefix = "ghs_ephemeral_test_token_"

    def handler(request: httpx.Request) -> httpx.Response:
        seen_requests.append((request.method, request.url.path))
        auth = request.headers.get("Authorization", "")

        # Verify App JWT on app-level endpoints
        if request.url.path.startswith("/app/"):
            assert auth.startswith("Bearer ")
            raw_jwt = auth.split(" ", 1)[1]
            decoded = jwt.decode(raw_jwt, pub_pem, algorithms=["RS256"], leeway=600)
            assert decoded["iss"] == "98765"
            assert decoded["exp"] - decoded["iat"] <= 600

        if request.method == "GET" and request.url.path == "/app/installations/4242":
            return httpx.Response(
                200,
                json={
                    "id": 4242,
                    "account": {"login": "acme-legacy", "type": "Organization"},
                },
            )

        if request.method == "POST" and request.url.path == "/app/installations/4242/access_tokens":
            token_counter[0] += 1
            exp_dt = datetime.fromtimestamp(fake_clock[0] + 300, tz=timezone.utc)
            return httpx.Response(
                201,
                json={
                    "token": f"{installation_token_prefix}{token_counter[0]}",
                    "expires_at": exp_dt.isoformat().replace("+00:00", "Z"),
                },
            )

        # Installation-token-authenticated endpoints
        assert auth.startswith(f"Bearer {installation_token_prefix}")

        if request.method == "GET" and request.url.path == "/installation/repositories":
            return httpx.Response(
                200,
                json={
                    "total_count": 1,
                    "repositories": [
                        {
                            "id": 1001,
                            "name": "legacy-service",
                            "full_name": "acme-legacy/legacy-service",
                            "owner": {"login": "acme-legacy"},
                            "default_branch": "main",
                            "clone_url": str(bare_repo_dir),
                            "private": True,
                            "language": "Python",
                        }
                    ],
                },
            )

        if request.method == "GET" and request.url.path == "/repos/acme-legacy/legacy-service":
            return httpx.Response(
                200,
                json={
                    "id": 1001,
                    "name": "legacy-service",
                    "full_name": "acme-legacy/legacy-service",
                    "owner": {"login": "acme-legacy"},
                    "default_branch": "main",
                    "clone_url": str(bare_repo_dir),
                    "private": True,
                },
            )

        if request.method == "GET" and request.url.path == "/repos/acme-legacy/legacy-service/branches":
            return httpx.Response(
                200,
                json=[{"name": "main", "protected": True, "commit": {"sha": head_sha}}],
            )

        if request.method == "GET" and request.url.path == "/repos/acme-legacy/legacy-service/commits":
            return httpx.Response(
                200,
                json=[
                    {
                        "sha": head_sha,
                        "commit": {
                            "message": "Initial legacy commit",
                            "author": {"name": "Seed User", "date": "2026-12-14T00:00:00Z"},
                        },
                    }
                ],
            )

        if request.method == "POST" and request.url.path == "/repos/acme-legacy/legacy-service/pulls":
            body = json.loads(request.content.decode("utf-8"))
            return httpx.Response(
                201,
                json={
                    "number": 7,
                    "title": body["title"],
                    "head": {"ref": body["head"]},
                    "base": {"ref": body["base"]},
                    "html_url": "https://github.com/acme-legacy/legacy-service/pull/7",
                },
            )

        if request.method == "GET" and request.url.path == "/repos/acme-legacy/legacy-service/pulls/7":
            return httpx.Response(200, json={"number": 7, "state": "open"})

        if request.method == "GET" and request.url.path == "/repos/acme-legacy/legacy-service/pulls/7/comments":
            return httpx.Response(200, json=[{"id": 55, "body": "Looks clean!"}])

        return httpx.Response(404, json={"message": f"Unmocked endpoint: {request.method} {request.url.path}"})

    gh_service = GitHubAppService(
        app_id="98765",
        private_key_path=str(key_path),
        webhook_secret=webhook_secret,
        api_base_url="https://api.github.com",
        transport=httpx.MockTransport(handler),
        time_fn=lambda: fake_clock[0],
    )

    app.dependency_overrides[get_github_app_service] = lambda: gh_service
    app.dependency_overrides[get_workspace_service] = lambda: workspace_svc

    yield {
        "gh": gh_service,
        "ws": workspace_svc,
        "ws_root": ws_root,
        "bare_repo": bare_repo_dir,
        "head_sha": head_sha,
        "fake_clock": fake_clock,
        "token_counter": token_counter,
        "webhook_secret": webhook_secret,
        "seen_requests": seen_requests,
        "token_prefix": installation_token_prefix,
    }

    app.dependency_overrides.clear()


def test_github_app_token_caching_and_header(github_test_env):
    gh: GitHubAppService = github_test_env["gh"]
    fake_clock = github_test_env["fake_clock"]
    token_counter = github_test_env["token_counter"]

    t1 = gh.get_installation_token(4242)
    t2 = gh.get_installation_token(4242)
    assert t1 == t2
    assert token_counter[0] == 1

    # Advance clock to 59s before expiry (expires_at = +300s) -> must refresh!
    fake_clock[0] += 245.0
    t3 = gh.get_installation_token(4242)
    assert t3 != t1
    assert token_counter[0] == 2

    header = gh.build_git_auth_header(t3)
    assert header.startswith("AUTHORIZATION: basic ")
    decoded = base64.b64decode(header.split(" ", 2)[2]).decode("utf-8")
    assert decoded == f"x-access-token:{t3}"

    # Verify PR read/comment helpers
    pr = gh.get_pull_request(4242, "acme-legacy", "legacy-service", 7)
    assert pr["number"] == 7
    comments = gh.list_pull_request_review_comments(4242, "acme-legacy", "legacy-service", 7)
    assert comments[0]["body"] == "Looks clean!"


def test_workspace_secret_redaction_and_url_policy(github_test_env, tmp_path):
    ws: WorkspaceService = github_test_env["ws"]
    gh: GitHubAppService = github_test_env["gh"]
    secret_header = gh.build_git_auth_header("ghs_super_secret_token_value")

    # Reject PAT / embedded userinfo in clone_url
    with pytest.raises(WorkspaceSecurityError):
        ws.clone_snapshot(
            tenant_id="org-a",
            project_id="proj-1",
            snapshot_id="snap-pat",
            clone_url="https://ghp_my_pat@github.com/acme/repo.git",
            branch="main",
        )

    # Trigger a git failure with an auth header and ensure stderr is redacted
    with pytest.raises(WorkspaceGitError) as exc_info:
        ws.clone_snapshot(
            tenant_id="org-a",
            project_id="proj-1",
            snapshot_id="snap-fail",
            clone_url=str(tmp_path / "does-not-exist.git"),
            branch="main",
            auth_header=secret_header,
        )
    assert "ghs_super_secret_token_value" not in str(exc_info.value)
    assert secret_header not in str(exc_info.value)


@pytest.mark.asyncio
async def test_end_to_end_github_app_workspace_rbac_isolation_and_webhooks(github_test_env):
    ws_root: Path = github_test_env["ws_root"]
    head_sha: str = github_test_env["head_sha"]
    bare_repo: Path = github_test_env["bare_repo"]
    webhook_secret: str = github_test_env["webhook_secret"]
    token_prefix: str = github_test_env["token_prefix"]

    org_a_admin = {"X-Tenant-Id": "org-a", "X-User-Role": "admin", "X-Actor": "alice"}
    org_a_member = {"X-Tenant-Id": "org-a", "X-User-Role": "member", "X-Actor": "bob"}
    org_b_admin = {"X-Tenant-Id": "org-b", "X-User-Role": "admin", "X-Actor": "eve"}

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        # 1. Status endpoint
        resp = await client.get("/api/v1/integrations/github/status")
        assert resp.status_code == 200
        assert resp.json() == {
            "configured": True,
            "has_app_id": True,
            "has_private_key": True,
            "has_webhook_secret": True,
        }

        # 2. Admin RBAC enforcement on connection creation
        resp = await client.post(
            "/api/v1/integrations/github/connections",
            json={"installation_id": 4242},
            headers=org_a_member,
        )
        assert resp.status_code == 403

        # Connect as org-a admin
        resp = await client.post(
            "/api/v1/integrations/github/connections",
            json={"installation_id": 4242},
            headers=org_a_admin,
        )
        assert resp.status_code == 201
        conn = resp.json()
        conn_id = conn["id"]
        assert conn["account_login"] == "acme-legacy"
        assert conn["installation_id"] == 4242

        # Audit log recorded
        with session_scope() as db:
            audits = db.query(AuditLog).filter(AuditLog.action == "github.connection.connected").all()
            assert len(audits) == 1
            assert audits[0].actor == "alice"

        # 3. Cross-tenant 403 isolation on connection repositories & delete
        resp = await client.get(
            f"/api/v1/integrations/github/connections/{conn_id}/repositories",
            headers=org_b_admin,
        )
        assert resp.status_code == 403

        resp = await client.delete(
            f"/api/v1/integrations/github/connections/{conn_id}",
            headers=org_b_admin,
        )
        assert resp.status_code == 403

        # 4. List installation repos & link to org-a project
        resp = await client.get(
            f"/api/v1/integrations/github/connections/{conn_id}/repositories",
            headers=org_a_admin,
        )
        assert resp.status_code == 200
        assert resp.json()["repositories"][0]["full_name"] == "acme-legacy/legacy-service"

        proj_resp = await client.post(
            "/api/v1/projects",
            json={"name": "Legacy Billing"},
            headers=org_a_admin,
        )
        assert proj_resp.status_code == 201
        project_id = proj_resp.json()["id"]

        link_resp = await client.post(
            "/api/v1/repositories",
            json={
                "project_id": project_id,
                "connection_id": conn_id,
                "owner": "acme-legacy",
                "name": "legacy-service",
            },
            headers=org_a_admin,
        )
        assert link_resp.status_code == 201
        repo_id = link_resp.json()["id"]

        # Tenant B cannot see or query Tenant A's repo
        assert (await client.get("/api/v1/repositories", headers=org_b_admin)).json()["repositories"] == []
        assert (await client.get(f"/api/v1/repositories/{repo_id}/branches", headers=org_b_admin)).status_code == 403
        assert (await client.get(f"/api/v1/repositories/{repo_id}/commits", headers=org_b_admin)).status_code == 403

        # Tenant A proxies branches & commits
        branches_resp = await client.get(f"/api/v1/repositories/{repo_id}/branches", headers=org_a_admin)
        assert branches_resp.status_code == 200
        assert branches_resp.json()["branches"][0]["name"] == "main"

        commits_resp = await client.get(f"/api/v1/repositories/{repo_id}/commits", headers=org_a_admin)
        assert commits_resp.status_code == 200
        assert commits_resp.json()["commits"][0]["sha"] == head_sha

        # 5. Shallow snapshot clone & indexing
        snap_resp = await client.post(
            f"/api/v1/repositories/{repo_id}/snapshots",
            json={"branch": "main"},
            headers=org_a_admin,
        )
        assert snap_resp.status_code == 201
        snap = snap_resp.json()
        snapshot_id = snap["id"]
        assert snap["commit_sha"] == head_sha

        expected_ws_path = (ws_root / "org-a" / project_id / snapshot_id / "repo").resolve()
        assert Path(snap["workspace_path"]).resolve() == expected_ws_path
        assert expected_ws_path.is_dir()

        # Verify .git/config contains ZERO secrets / tokens / extraheaders
        git_config_text = (expected_ws_path / ".git" / "config").read_text(encoding="utf-8")
        assert token_prefix not in git_config_text
        assert "extraheader" not in git_config_text.lower()
        assert "x-access-token" not in git_config_text.lower()

        # Verify ignored dirs and >1MB file were excluded from repository_files
        files_resp = await client.get(
            f"/api/v1/repositories/snapshots/{snapshot_id}/files",
            headers=org_a_admin,
        )
        assert files_resp.status_code == 200
        indexed_paths = {f["file_path"] for f in files_resp.json()["files"]}
        assert indexed_paths == {"app.py", "src/utils.py"}

        # Search query works
        search_resp = await client.get(
            f"/api/v1/repositories/snapshots/{snapshot_id}/files?q=utils",
            headers=org_a_admin,
        )
        assert [f["file_path"] for f in search_resp.json()["files"]] == ["src/utils.py"]

        # Verify SHA-256 recorded accurately against the checked-out file on disk
        expected_sha256 = hashlib.sha256((expected_ws_path / "app.py").read_bytes()).hexdigest()
        with session_scope() as db:
            row = (
                db.query(RepositoryFile)
                .filter(RepositoryFile.snapshot_id == snapshot_id, RepositoryFile.file_path == "app.py")
                .first()
            )
            assert row is not None
            assert row.sha256 == expected_sha256

        # 6. Safe file reading & path traversal rejection
        content_resp = await client.get(
            f"/api/v1/repositories/snapshots/{snapshot_id}/file-content",
            params={"path": "src/utils.py"},
            headers=org_a_admin,
        )
        assert content_resp.status_code == 200
        assert "def add(a, b):" in content_resp.json()["content"]

        for bad_path in ["../secret.txt", "../../etc/passwd", ".git/config"]:
            trav_resp = await client.get(
                f"/api/v1/repositories/snapshots/{snapshot_id}/file-content",
                params={"path": bad_path},
                headers=org_a_admin,
            )
            assert trav_resp.status_code == 403

        # Cross-tenant 403 isolation on snapshot endpoints
        assert (
            await client.get(f"/api/v1/repositories/snapshots/{snapshot_id}/files", headers=org_b_admin)
        ).status_code == 403
        assert (
            await client.get(
                f"/api/v1/repositories/snapshots/{snapshot_id}/file-content",
                params={"path": "app.py"},
                headers=org_b_admin,
            )
        ).status_code == 403

        # 7. Migration scan bridge + branch/commit/diff/push + PR creation
        scan_resp = await client.post(
            f"/api/v1/repositories/snapshots/{snapshot_id}/scan-for-migration",
            headers=org_a_admin,
        )
        assert scan_resp.status_code == 200
        assert scan_resp.json()["file_count"] == 2

        # Modify a file in isolated workspace and test get_diff + create-pr
        (expected_ws_path / "app.py").write_text("print('hello modern')\n", encoding="utf-8")
        diff_out = github_test_env["ws"].get_diff(expected_ws_path)
        assert "+print('hello modern')" in diff_out

        pr_resp = await client.post(
            f"/api/v1/repositories/snapshots/{snapshot_id}/create-pr",
            json={
                "branch_name": "codemigrate/py3-upgrade",
                "title": "Migrate Python 2 to Python 3",
                "body": "Automated migration PR",
            },
            headers=org_a_admin,
        )
        assert pr_resp.status_code == 201
        assert pr_resp.json()["pull_request"]["number"] == 7

        # Verify branch was actually pushed to the bare remote git repo & .git/config still has zero secrets
        remote_branches = _git(["branch", "--list"], cwd=bare_repo)
        assert "codemigrate/py3-upgrade" in remote_branches
        git_config_after_push = (expected_ws_path / ".git" / "config").read_text(encoding="utf-8")
        assert token_prefix not in git_config_after_push
        assert "extraheader" not in git_config_after_push.lower()

        # 8. Webhook HMAC-SHA256 verification
        webhook_payload = json.dumps({"action": "created", "installation": {"id": 4242}}).encode("utf-8")
        valid_sig = "sha256=" + hmac.new(
            webhook_secret.encode("utf-8"),
            webhook_payload,
            hashlib.sha256,
        ).hexdigest()

        bad_wh = await client.post(
            "/api/v1/webhooks/github",
            content=webhook_payload,
            headers={"X-Hub-Signature-256": "sha256=deadbeef", "X-GitHub-Event": "installation"},
        )
        assert bad_wh.status_code == 401

        missing_wh = await client.post(
            "/api/v1/webhooks/github",
            content=webhook_payload,
            headers={"X-GitHub-Event": "installation"},
        )
        assert missing_wh.status_code == 401

        good_wh = await client.post(
            "/api/v1/webhooks/github",
            content=webhook_payload,
            headers={"X-Hub-Signature-256": valid_sig, "X-GitHub-Event": "installation"},
        )
        assert good_wh.status_code == 200
        assert good_wh.json()["status"] == "accepted"

        # 9. Disconnect connection (admin only)
        del_resp = await client.delete(
            f"/api/v1/integrations/github/connections/{conn_id}",
            headers=org_a_admin,
        )
        assert del_resp.status_code == 200
        assert (await client.get("/api/v1/integrations/github/connections", headers=org_a_admin)).json()["connections"] == []
