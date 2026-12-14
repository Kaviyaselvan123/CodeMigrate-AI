"""
CodeMigrate AI — Global Configuration & Settings

Centralizes all configuration: LLM API keys, model names, Docker settings,
cost thresholds, risk thresholds, and adapter selection.
"""

import os
from pathlib import Path
from dataclasses import dataclass, field
from typing import Optional

# Try to load .env file if python-dotenv is available
try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass


# ── Paths ────────────────────────────────────────────────────────────────────

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
KNOWLEDGE_BASE_DIR = DATA_DIR / "knowledge_base"
RAG_INDEX_DIR = DATA_DIR / "rag_index"
REPORTS_DIR = DATA_DIR / "reports"
METRICS_DIR = DATA_DIR / "metrics"
ADAPTERS_DIR = BASE_DIR / "adapters"
UPLOADS_DIR = BASE_DIR / "uploads"
WORKSPACES_DIR = Path(os.getenv("WORKSPACE_ROOT", str(DATA_DIR / "workspaces"))).resolve()
DATABASE_URL = os.getenv("DATABASE_URL", f"sqlite:///{(DATA_DIR / 'codemigrate.db').as_posix()}")

# Ensure data directories exist
for d in [DATA_DIR, KNOWLEDGE_BASE_DIR, RAG_INDEX_DIR, REPORTS_DIR, METRICS_DIR, UPLOADS_DIR, WORKSPACES_DIR]:
    d.mkdir(parents=True, exist_ok=True)


# ── LLM Configuration ───────────────────────────────────────────────────────

@dataclass
class LLMConfig:
    """Configuration for LLM API access."""
    provider: str = os.getenv("LLM_PROVIDER", "ollama")  # ollama, google, openai, anthropic
    api_key: str = os.getenv("LLM_API_KEY", "")
    ollama_base_url: str = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")

    # Model tiers for multi-LLM routing (Feature 20)
    strong_model: str = os.getenv("LLM_STRONG_MODEL", "gemma4:31b-cloud")
    fast_model: str = os.getenv("LLM_FAST_MODEL", "gemma4:31b-cloud")

    # Complexity thresholds for model routing
    complexity_threshold_high: float = 0.7  # Above this → strong model
    complexity_threshold_low: float = 0.3   # Below this → fast model

    # Token limits
    max_tokens_per_request: int = 4096
    temperature: float = 0.2  # Low temperature for deterministic code generation


# ── Cost & Budget Configuration (Feature 13) ────────────────────────────────

@dataclass
class CostConfig:
    """Token and cost budget configuration."""
    budget_limit_usd: float = float(os.getenv("BUDGET_LIMIT_USD", "50.0"))
    
    # Cost per 1K tokens (approximate, varies by model)
    cost_per_1k_input_tokens: float = 0.03    # GPT-4 input
    cost_per_1k_output_tokens: float = 0.06   # GPT-4 output
    cost_per_1k_fast_input: float = 0.0005    # GPT-3.5 input
    cost_per_1k_fast_output: float = 0.0015   # GPT-3.5 output
    
    warn_at_percentage: float = 0.8  # Warn when 80% of budget used


# ── Risk & Governance Configuration (Feature 9) ─────────────────────────────

@dataclass
class GovernanceConfig:
    """Risk scoring and human-in-the-loop gate configuration."""
    risk_threshold_auto: float = 0.3   # Below this → auto-commit
    risk_threshold_review: float = 0.7  # Above this → mandatory human review
    # Between auto and review → optional review
    
    # Risk factor weights
    weight_diff_size: float = 0.2
    weight_dependency_count: float = 0.3
    weight_test_coverage: float = 0.25
    weight_confidence_score: float = 0.25


# ── Sandbox Configuration (Features 2, 8) ───────────────────────────────────

@dataclass
class SandboxConfig:
    """Docker/subprocess sandbox configuration."""
    use_docker: bool = os.getenv("USE_DOCKER", "false").lower() == "true"
    docker_image: str = os.getenv("DOCKER_IMAGE", "python:3.11-slim")
    timeout_seconds: int = 60
    memory_limit: str = "256m"


# ── Performance Benchmarking (Feature 8) ────────────────────────────────────

@dataclass
class BenchmarkConfig:
    """Performance regression thresholds."""
    regression_threshold_time: float = 0.2   # 20% slowdown → flag
    regression_threshold_memory: float = 0.3  # 30% more memory → flag
    num_benchmark_runs: int = 3  # Average over N runs


# ── Security Scanning (Feature 7) ───────────────────────────────────────────

@dataclass
class SecurityConfig:
    """SAST scanning configuration."""
    enabled: bool = True
    severity_threshold: str = "MEDIUM"  # Minimum severity to flag: LOW, MEDIUM, HIGH, CRITICAL
    patterns_file: Optional[str] = None  # Custom patterns file path


# ── Git & GitHub App Configuration (Features 11 & GitHub Integration) ───────

@dataclass
class GitHubAppConfig:
    """GitHub App authentication configuration (no PATs)."""
    app_id: str = os.getenv("GITHUB_APP_ID", "")
    private_key_path: str = os.getenv("GITHUB_APP_PRIVATE_KEY_PATH", "")
    private_key: str = os.getenv("GITHUB_APP_PRIVATE_KEY", "")
    webhook_secret: str = os.getenv("GITHUB_WEBHOOK_SECRET", "")
    api_base_url: str = os.getenv("GITHUB_API_BASE_URL", "https://api.github.com")
    workspace_root: Path = WORKSPACES_DIR


@dataclass
class GitConfig:
    """Git branch isolation and rollback configuration."""
    enabled: bool = os.getenv("GIT_ENABLED", "true").lower() == "true"
    branch_prefix: str = "codemigrate/"
    auto_commit: bool = True
    github_repo: Optional[str] = os.getenv("GITHUB_REPO", None)


# ── Dashboard Configuration (Features 16, 17, 18) ───────────────────────────

@dataclass
class DashboardConfig:
    """Web dashboard configuration."""
    host: str = os.getenv("DASHBOARD_HOST", "127.0.0.1")
    port: int = int(os.getenv("DASHBOARD_PORT", "8000"))
    ws_enabled: bool = True


# ── Master Configuration ────────────────────────────────────────────────────

@dataclass
class AppConfig:
    """Master configuration aggregating all sub-configs."""
    llm: LLMConfig = field(default_factory=LLMConfig)
    cost: CostConfig = field(default_factory=CostConfig)
    governance: GovernanceConfig = field(default_factory=GovernanceConfig)
    sandbox: SandboxConfig = field(default_factory=SandboxConfig)
    benchmark: BenchmarkConfig = field(default_factory=BenchmarkConfig)
    security: SecurityConfig = field(default_factory=SecurityConfig)
    git: GitConfig = field(default_factory=GitConfig)
    github_app: GitHubAppConfig = field(default_factory=GitHubAppConfig)
    dashboard: DashboardConfig = field(default_factory=DashboardConfig)
    
    # General settings
    verbose: bool = os.getenv("VERBOSE", "true").lower() == "true"
    max_self_correction_loops: int = 3
    default_adapter: str = "python2to3"


# Singleton config instance
config = AppConfig()
