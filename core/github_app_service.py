"""
CodeMigrate AI — Secure GitHub App Service (No PATs)

Authenticates exclusively as a GitHub App using RS256 JWTs and short-lived
in-memory installation access tokens. Never persists tokens to DB, disk, or logs.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import os
import threading
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Optional
from urllib.parse import quote

import httpx
import jwt

from config import config


class GitHubAppConfigError(RuntimeError):
    """Raised when required GitHub App credentials are missing or invalid."""


class GitHubAppAPIError(RuntimeError):
    """Raised when the GitHub REST API returns an unexpected error."""

    def __init__(self, status_code: int, message: str):
        self.status_code = status_code
        super().__init__(f"GitHub API error ({status_code}): {message}")


@dataclass
class _CachedInstallationToken:
    token: str
    expires_at_epoch: float


def _parse_iso_expiry(expires_at: Optional[str], fallback_ttl: float = 3600.0, now: Optional[float] = None) -> float:
    base_now = now if now is not None else time.time()
    if not expires_at:
        return base_now + fallback_ttl
    try:
        iso = expires_at.strip()
        if iso.endswith("Z"):
            iso = iso[:-1] + "+00:00"
        dt = datetime.fromisoformat(iso)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.timestamp()
    except Exception:
        return base_now + fallback_ttl


class GitHubAppService:
    """
    GitHub App authentication and REST API client.

    - Signs short-lived RS256 App JWTs (9-minute TTL).
    - Exchanges JWTs via POST /app/installations/{installation_id}/access_tokens.
    - Caches installation tokens strictly in-memory with thread-safe locking,
      refreshing 60 seconds prior to expiry.
    - Builds ephemeral `AUTHORIZATION: basic <base64(x-access-token:<token>)>`
      headers for per-command git CLI invocations.
    """

    JWT_TTL_SECONDS = 9 * 60  # 9-minute TTL (GitHub max is 10 minutes)
    REFRESH_LEEWAY_SECONDS = 60  # Refresh 60s before expiry

    def __init__(
        self,
        app_id: Optional[str] = None,
        private_key_path: Optional[str] = None,
        private_key: Optional[str] = None,
        webhook_secret: Optional[str] = None,
        api_base_url: Optional[str] = None,
        transport: Optional[httpx.BaseTransport] = None,
        time_fn: Optional[Callable[[], float]] = None,
    ):
        self._explicit_app_id = app_id
        self._explicit_private_key_path = private_key_path
        self._explicit_private_key = private_key
        self._explicit_webhook_secret = webhook_secret
        self._explicit_api_base_url = api_base_url
        self._transport = transport
        self._time_fn = time_fn or time.time

        self._token_lock = threading.RLock()
        self._token_cache: dict[int, _CachedInstallationToken] = {}

    # ── Dynamic Config Access (supports runtime/env updates) ──────────────

    @property
    def app_id(self) -> str:
        if self._explicit_app_id is not None:
            return str(self._explicit_app_id).strip()
        return (os.getenv("GITHUB_APP_ID") or config.github_app.app_id or "").strip()

    @property
    def private_key_path(self) -> str:
        if self._explicit_private_key_path is not None:
            return str(self._explicit_private_key_path).strip()
        return (os.getenv("GITHUB_APP_PRIVATE_KEY_PATH") or config.github_app.private_key_path or "").strip()

    @property
    def inline_private_key(self) -> str:
        if self._explicit_private_key is not None:
            return self._explicit_private_key
        return os.getenv("GITHUB_APP_PRIVATE_KEY") or config.github_app.private_key or ""

    @property
    def webhook_secret(self) -> str:
        if self._explicit_webhook_secret is not None:
            return self._explicit_webhook_secret
        return os.getenv("GITHUB_WEBHOOK_SECRET") or config.github_app.webhook_secret or ""

    @property
    def api_base_url(self) -> str:
        base = (
            self._explicit_api_base_url
            or os.getenv("GITHUB_API_BASE_URL")
            or config.github_app.api_base_url
            or "https://api.github.com"
        )
        return base.rstrip("/")

    def _load_private_key_pem(self) -> str:
        """Load the PEM private key from file path or inline env string."""
        key_path = self.private_key_path
        if key_path:
            p = Path(key_path)
            if p.is_file():
                return p.read_text(encoding="utf-8")
            raise GitHubAppConfigError(f"GITHUB_APP_PRIVATE_KEY_PATH not found: {key_path}")

        inline = self.inline_private_key.strip()
        if inline:
            # Support escaped newlines in .env values
            return inline.replace("\\n", "\n")

        raise GitHubAppConfigError("GitHub App private key is not configured.")

    def _has_private_key(self) -> bool:
        key_path = self.private_key_path
        if key_path and Path(key_path).is_file():
            return True
        return bool(self.inline_private_key.strip())

    def get_status(self) -> dict[str, bool]:
        """Return non-secret configuration readiness flags."""
        has_app_id = bool(self.app_id)
        has_private_key = self._has_private_key()
        has_webhook_secret = bool(self.webhook_secret)
        return {
            "configured": has_app_id and has_private_key,
            "has_app_id": has_app_id,
            "has_private_key": has_private_key,
            "has_webhook_secret": has_webhook_secret,
        }

    # ── JWT & In-Memory Installation Token Management ─────────────────────

    def generate_app_jwt(self) -> str:
        """Sign a short-lived RS256 JWT (9-minute TTL) for GitHub App authentication."""
        if not self.app_id:
            raise GitHubAppConfigError("GITHUB_APP_ID is not configured.")
        private_key_pem = self._load_private_key_pem()

        now = int(self._time_fn())
        payload = {
            "iat": now - 60,  # Allow 60s clock skew
            "exp": now + self.JWT_TTL_SECONDS,
            "iss": str(self.app_id),
        }
        token = jwt.encode(payload, private_key_pem, algorithm="RS256")
        if isinstance(token, bytes):
            token = token.decode("utf-8")
        return token

    def _new_client(self) -> httpx.Client:
        kwargs: dict[str, Any] = {
            "base_url": self.api_base_url,
            "timeout": 20.0,
            "headers": {
                "Accept": "application/vnd.github+json",
                "X-GitHub-Api-Version": "2022-11-28",
                "User-Agent": "CodeMigrate-AI-GitHubApp/1.0",
            },
        }
        if self._transport is not None:
            kwargs["transport"] = self._transport
        return httpx.Client(**kwargs)

    def _request_json(
        self,
        method: str,
        path: str,
        bearer_token: str,
        params: Optional[dict[str, Any]] = None,
        json_body: Optional[dict[str, Any]] = None,
    ) -> Any:
        headers = {"Authorization": f"Bearer {bearer_token}"}
        with self._new_client() as client:
            resp = client.request(method, path, headers=headers, params=params, json=json_body)
        if resp.status_code >= 400:
            detail = ""
            try:
                err_json = resp.json()
                detail = err_json.get("message") or resp.text
            except Exception:
                detail = resp.text
            # Never include tokens in error messages
            raise GitHubAppAPIError(resp.status_code, detail[:400])
        if resp.status_code == 204 or not resp.content:
            return None
        return resp.json()

    def get_installation_token(self, installation_id: int, force_refresh: bool = False) -> str:
        """
        Obtain a valid installation access token, using thread-safe in-memory cache
        and refreshing 60s before expiry. Never persisted to DB, disk, or logs.
        """
        inst_id = int(installation_id)
        with self._token_lock:
            now = self._time_fn()
            cached = self._token_cache.get(inst_id)
            if (
                not force_refresh
                and cached is not None
                and now < (cached.expires_at_epoch - self.REFRESH_LEEWAY_SECONDS)
            ):
                return cached.token

            app_jwt = self.generate_app_jwt()
            data = self._request_json(
                "POST",
                f"/app/installations/{inst_id}/access_tokens",
                bearer_token=app_jwt,
            )
            token = data.get("token", "")
            if not token:
                raise GitHubAppAPIError(502, "GitHub did not return an installation access token")

            expires_at_epoch = _parse_iso_expiry(data.get("expires_at"), now=now)
            self._token_cache[inst_id] = _CachedInstallationToken(
                token=token,
                expires_at_epoch=expires_at_epoch,
            )
            return token

    def clear_cached_tokens(self, installation_id: Optional[int] = None) -> None:
        """Evict cached installation tokens from memory (e.g., on disconnect)."""
        with self._token_lock:
            if installation_id is None:
                self._token_cache.clear()
            else:
                self._token_cache.pop(int(installation_id), None)

    @staticmethod
    def build_git_auth_header(token: str) -> str:
        """
        Build an ephemeral `AUTHORIZATION: basic <base64(x-access-token:<token>)>`
        header for per-command git `-c http.extraheader=...` authentication.
        """
        if not token:
            raise ValueError("Cannot build git auth header from empty token")
        raw = f"x-access-token:{token}".encode("utf-8")
        encoded = base64.b64encode(raw).decode("ascii")
        return f"AUTHORIZATION: basic {encoded}"

    def get_git_auth_header(self, installation_id: int) -> str:
        """Fetch an in-memory installation token and return an ephemeral git auth header."""
        token = self.get_installation_token(installation_id)
        return self.build_git_auth_header(token)

    # ── GitHub App & Repository API Methods ───────────────────────────────

    def get_installation(self, installation_id: int) -> dict[str, Any]:
        """Fetch installation metadata using App JWT (`GET /app/installations/{id}`)."""
        app_jwt = self.generate_app_jwt()
        return self._request_json("GET", f"/app/installations/{int(installation_id)}", bearer_token=app_jwt)

    def list_installation_repositories(self, installation_id: int, per_page: int = 100) -> list[dict[str, Any]]:
        """List repositories accessible to the installation (`GET /installation/repositories`)."""
        token = self.get_installation_token(installation_id)
        data = self._request_json(
            "GET",
            "/installation/repositories",
            bearer_token=token,
            params={"per_page": per_page},
        )
        if isinstance(data, dict):
            return data.get("repositories", [])
        return data or []

    def get_repository(self, installation_id: int, owner: str, repo: str) -> dict[str, Any]:
        """Get repository metadata (`GET /repos/{owner}/{repo}`)."""
        token = self.get_installation_token(installation_id)
        return self._request_json(
            "GET",
            f"/repos/{quote(owner, safe='')}/{quote(repo, safe='')}",
            bearer_token=token,
        )

    def list_branches(self, installation_id: int, owner: str, repo: str, per_page: int = 100) -> list[dict[str, Any]]:
        """List repository branches (`GET /repos/{owner}/{repo}/branches`)."""
        token = self.get_installation_token(installation_id)
        data = self._request_json(
            "GET",
            f"/repos/{quote(owner, safe='')}/{quote(repo, safe='')}/branches",
            bearer_token=token,
            params={"per_page": per_page},
        )
        return data or []

    def list_commits(
        self,
        installation_id: int,
        owner: str,
        repo: str,
        branch: Optional[str] = None,
        per_page: int = 30,
    ) -> list[dict[str, Any]]:
        """List recent commits (`GET /repos/{owner}/{repo}/commits`)."""
        token = self.get_installation_token(installation_id)
        params: dict[str, Any] = {"per_page": per_page}
        if branch:
            params["sha"] = branch
        data = self._request_json(
            "GET",
            f"/repos/{quote(owner, safe='')}/{quote(repo, safe='')}/commits",
            bearer_token=token,
            params=params,
        )
        return data or []

    def create_pull_request(
        self,
        installation_id: int,
        owner: str,
        repo: str,
        title: str,
        head: str,
        base: str,
        body: str = "",
    ) -> dict[str, Any]:
        """Open a pull request (`POST /repos/{owner}/{repo}/pulls`)."""
        token = self.get_installation_token(installation_id)
        return self._request_json(
            "POST",
            f"/repos/{quote(owner, safe='')}/{quote(repo, safe='')}/pulls",
            bearer_token=token,
            json_body={
                "title": title,
                "head": head,
                "base": base,
                "body": body,
            },
        )

    def get_pull_request(self, installation_id: int, owner: str, repo: str, pull_number: int) -> dict[str, Any]:
        """Fetch a pull request (`GET /repos/{owner}/{repo}/pulls/{pull_number}`)."""
        token = self.get_installation_token(installation_id)
        return self._request_json(
            "GET",
            f"/repos/{quote(owner, safe='')}/{quote(repo, safe='')}/pulls/{int(pull_number)}",
            bearer_token=token,
        )

    def list_pull_request_review_comments(
        self,
        installation_id: int,
        owner: str,
        repo: str,
        pull_number: int,
    ) -> list[dict[str, Any]]:
        """List review comments on a pull request (`GET /repos/{owner}/{repo}/pulls/{pull_number}/comments`)."""
        token = self.get_installation_token(installation_id)
        data = self._request_json(
            "GET",
            f"/repos/{quote(owner, safe='')}/{quote(repo, safe='')}/pulls/{int(pull_number)}/comments",
            bearer_token=token,
        )
        return data or []

    # ── Webhook Verification ──────────────────────────────────────────────

    def verify_webhook_signature(self, payload_body: bytes, signature_header: Optional[str]) -> bool:
        """
        Verify GitHub `X-Hub-Signature-256` webhook header using HMAC-SHA256
        and constant-time comparison (`hmac.compare_digest`).
        """
        secret = self.webhook_secret
        if not secret or not signature_header:
            return False
        if not signature_header.startswith("sha256="):
            return False

        expected_sig = "sha256=" + hmac.new(
            secret.encode("utf-8"),
            payload_body,
            hashlib.sha256,
        ).hexdigest()
        return hmac.compare_digest(expected_sig, signature_header.strip())


# Default singleton service instance
github_app_service = GitHubAppService()
