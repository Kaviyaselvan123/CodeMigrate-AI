# 📘 About CodeMigrate AI — Complete Project Guide

> A thorough guide covering **what this project is**, **how it works**, **what tools & technologies are used**, **its architecture**, and **every detail** a developer needs to understand before jumping in.

---

## 📌 Table of Contents

1. [What is CodeMigrate AI?](#1-what-is-codemigrate-ai)
2. [Why Does It Exist? (Problem Statement)](#2-why-does-it-exist)
3. [Tech Stack & Tools Used](#3-tech-stack--tools-used)
4. [Project Folder Structure](#4-project-folder-structure)
5. [How It Works — The Migration Pipeline](#5-how-it-works--the-migration-pipeline)
6. [The Multi-Agent System](#6-the-multi-agent-system)
7. [Core Modules (The `core/` Directory)](#7-core-modules-the-core-directory)
8. [Language Adapters (The `adapters/` Directory)](#8-language-adapters-the-adapters-directory)
9. [Web Dashboard](#9-web-dashboard)
10. [Configuration & Environment Variables](#10-configuration--environment-variables)
11. [All 25 Features — Detailed Breakdown](#11-all-25-features--detailed-breakdown)
12. [How to Run the Project](#12-how-to-run-the-project)
13. [Data Flow Diagram](#13-data-flow-diagram)
14. [Comparison with Existing Tools](#14-comparison-with-existing-tools)

---

## 1. What is CodeMigrate AI?

**CodeMigrate AI** is an **autonomous, multi-agent AI system** that automatically migrates and refactors legacy code from one programming language or framework to a modern one — without requiring a human to manually rewrite each file.

Think of it as a **smart robot team** where each robot (agent) has a specific job:
- One **plans** what to migrate and in what order
- One **rewrites** the code
- One **tests** the new code
- One **checks** for security issues and bugs
- One **generates a report** explaining what was done

The system is designed to be **governed** (you control risk), **verifiable** (it tests its own work), and **self-improving** (it remembers past mistakes).

### Real-World Use Case
Imagine a company still running Python 2 code, or a jQuery-based website that needs to become React. Doing this manually takes **weeks or months** of engineering time. CodeMigrate AI automates this — running everything end-to-end, with human review only for the risky parts.

---

## 2. Why Does It Exist?

**Problem:** Legacy codebases pile up. Companies delay upgrading because:
- It takes too long
- It is risky (might break production)
- There is not enough test coverage
- Documentation is missing

**Existing tools fall short:**

| Tool | Limitation |
|---|---|
| GitHub Copilot | File-by-file only, no dependency awareness |
| Amazon Q Developer | Hard-limited to narrow migration paths |
| OpenRewrite | Rules-only, no AI for complex cases |
| ChatGPT / Claude | Manual, stateless, no testing or security checks |
| Sourcegraph Cody | No automated testing or rollback |

**CodeMigrate AI solves all of these** with 25 features that address correctness, security, performance, governance, and extensibility simultaneously.

---

## 3. Tech Stack & Tools Used

### Language
| Item | Detail |
|---|---|
| **Primary Language** | Python 3.11+ |
| **Async Runtime** | `asyncio` (for parallel agent execution) |

### AI / LLM
| Tool | Version | Purpose |
|---|---|---|
| **OpenAI SDK** | `openai==1.6.1` | GPT-4 / GPT-3.5 for code rewriting |
| **Tiktoken** | `tiktoken==0.5.2` | Token counting for budget tracking |
| **Ollama** | local | Run LLMs locally (e.g., Gemma, Llama) |
| **Google Gemini / Anthropic** | via API | Optional LLM providers (configured in `.env`) |

### RAG (Retrieval-Augmented Generation)
| Tool | Version | Purpose |
|---|---|---|
| **ChromaDB** | `chromadb==0.4.22` | Vector database to store migration documentation |
| **sentence-transformers** | `sentence-transformers==2.3.1` | Embedding model — converts text to vectors for semantic search |

### Web Framework (Dashboard)
| Tool | Version | Purpose |
|---|---|---|
| **FastAPI** | `fastapi==0.104.1` | Backend API for the web dashboard |
| **Uvicorn** | `uvicorn==0.24.0` | ASGI server to run FastAPI |
| **WebSockets** | `websockets==12.0` | Real-time pipeline status streaming to browser |
| **Jinja2** | `jinja2==3.1.2` | HTML template rendering for dashboard pages |
| **python-multipart** | `0.0.6` | Handle file uploads via the dashboard UI |

### Sandbox / Testing
| Tool | Version | Purpose |
|---|---|---|
| **Docker SDK** | `docker==7.0.0` | Isolated sandbox to safely run old and new code side by side |
| **pytest** | `pytest==7.4.4` | Python test runner |
| **pytest-asyncio** | `0.23.3` | Support for async test functions |

### Security Scanning
| Tool | Purpose |
|---|---|
| **Semgrep** | Static Application Security Testing (install separately) |
| **Built-in pattern matcher** | Bandit-style checks inside `core/security_scanner.py` |

### Git / GitHub Integration
| Tool | Version | Purpose |
|---|---|---|
| **GitPython** | `gitpython==3.1.40` | Create branches, commit, rollback via Python |
| **GitHub REST API** | via `httpx` | Open pull requests, auto-commit migrated code |

### CLI & Formatting
| Tool | Version | Purpose |
|---|---|---|
| **Click** | `click==8.1.7` | Build the command-line interface |
| **Rich** | `rich==13.7.0` | Beautiful terminal output — tables, progress bars, panels |

### Utilities
| Tool | Version | Purpose |
|---|---|---|
| **Pydantic** | `pydantic==2.5.3` | Data validation and config models |
| **python-dotenv** | `python-dotenv==1.0.0` | Load environment variables from `.env` |
| **aiofiles** | `aiofiles==23.2.1` | Async file I/O operations |
| **httpx** | `httpx==0.26.0` | Async HTTP client for API calls |
| **psutil** | `psutil==5.9.7` | Monitor system memory/CPU for benchmarking |

---

## 4. Project Folder Structure

```
CodeMigrate-AI/
│
├── main.py                    CLI entry point (migrate, analyze, demo, dashboard commands)
├── config.py                  All configuration (LLM, budget, risk, Docker, Git, etc.)
├── requirements.txt           Python package dependencies
├── .env                       Your actual secrets (API keys, GitHub token) — not in git
├── .env.example               Template showing all required environment variables
│
├── agents/                    All AI agents live here
│   ├── base_agent.py          Base class: LLM calls, event emission, cost tracking
│   ├── orchestrator.py        Master controller — runs the full pipeline end-to-end
│   ├── architect.py           Analyzes codebase, builds dependency graph, plans migration
│   ├── coder.py               Rewrites legacy code (rule-based + AI hybrid)
│   ├── test_generator.py      Generates test cases for untested legacy code
│   ├── tester.py              Runs tests, performs differential/behavioral testing
│   ├── critic.py              Arbitrates between multiple code candidates
│   └── reporter.py            Generates explainable migration reports
│
├── core/                      Core intelligence modules
│   ├── ast_parser.py          Parses source code into Abstract Syntax Trees
│   ├── dependency_graph.py    Builds call/import dependency graphs + topological sort
│   ├── project_semantic_graph.py  Advanced semantic project understanding
│   ├── universal_parser.py    Multi-language parser (Python, JS, Java, PHP, COBOL, etc.)
│   ├── rag_pipeline.py        RAG: indexes migration docs, retrieves guidance at runtime
│   ├── knowledge_memory.py    Persistent memory of past errors and successful fixes
│   ├── rule_engine.py         Deterministic AST transformation rules (like OpenRewrite)
│   ├── security_scanner.py    SAST security scanner — SQL injection, secrets, etc.
│   ├── license_checker.py     Checks new dependencies for CVEs and license conflicts
│   └── roi_calculator.py      Calculates engineer-hours and cost saved by automation
│
├── adapters/                  Language migration adapters (plugin system)
│   ├── base_adapter.py        Adapter interface that all plugins must implement
│   ├── python2to3/            Python 2 -> Python 3
│   ├── jquery_to_react/       jQuery/JS -> React JSX
│   ├── js_to_ts/              JavaScript -> TypeScript
│   ├── java_to_kotlin/        Java -> Kotlin
│   ├── cpp_to_rust/           C++ -> Rust
│   ├── python_to_go/          Python -> Go
│   ├── php_to_python/         PHP -> Python 3
│   ├── cobol_to_java/         COBOL -> Java
│   └── css_to_modern/         Legacy CSS -> Modern CSS
│
├── dashboard/                 Web dashboard
│   ├── app.py                 FastAPI app with WebSocket + REST endpoints
│   └── templates/             Jinja2 HTML templates for the dashboard UI
│
├── tests/                     Testing resources
│   ├── test_features.py       Integration tests for all 25 features
│   ├── sample_legacy_code/    Built-in sample old code used for the demo command
│   ├── sample_codebases/      More complex sample projects for testing
│   └── migrated/              Output directory from test migrations
│
├── data/                      Runtime data (auto-generated at startup)
│   ├── knowledge_base/        Migration documentation stored for the RAG pipeline
│   ├── rag_index/             ChromaDB vector index files
│   ├── reports/               JSON migration reports — one per migrated file
│   └── metrics/               Performance and cost metrics logs
│
└── uploads/                   Files uploaded via the dashboard UI
```

---

## 5. How It Works — The Migration Pipeline

Here is the **step-by-step flow** when you run a migration:

```
Step 1: LOAD ADAPTER
        Select the right language pair (e.g., python2to3)
        Load its rules, RAG docs, and file extension mappings
        |
        v
Step 2: ARCHITECT ANALYZES THE CODEBASE
        Parse all source files into ASTs
        Build dependency graph (who imports what)
        Topological sort -> safe migration order (leaves first)
        Detect ORM/SQL/schema dependencies
        Mine comments and README for business context
        Output: Ordered migration plan
        |
        v
Step 3: TEST GENERATOR  (for each file)
        If no tests exist, generate unit tests from code logic
        These become the baseline for behavioral comparison
        |
        v
Step 4: RAG + KNOWLEDGE MEMORY QUERY
        Query vector DB for migration documentation relevant to this file
        Query knowledge memory for past similar errors and their fixes
        |
        v
Step 5: CODER REWRITES  (for each file)
        Run rule engine first (deterministic, high confidence)
        Route remaining complex code through the LLM rewriter
        For ambiguous sections: generate 2-3 candidate rewrites
        |
        v
Step 6: CRITIC / ARBITER SELECTS BEST CANDIDATE
        Compare candidates using tests, static analysis, and style
        Pick the winner — or escalate to human review if none score high
        |
        v
Step 7: TESTER VALIDATES THE OUTPUT  (Docker sandbox)
        Run tests against migrated code
        Run same tests against old code (differential/semantic testing)
        Run SAST security scanner
        Run performance benchmarks (before vs. after)
        |
        v
Step 8: SELF-CORRECTION LOOP  (if failures exist)
        Send failures back to Coder as fix requests
        Retry up to 3 times
        Store error + fix in Knowledge Memory for future runs
        |
        v
Step 9: RISK SCORING AND APPROVAL GATE
        Risk = f(diff size, dependency count, test coverage, confidence)
        Low risk  -> auto-commit to git branch
        High risk -> queue for human review on dashboard
        |
        v
Step 10: REPORTER GENERATES REPORT
         Per-file report: what changed, how, confidence, test/security results
         |
         v
Step 11: ROI CALCULATION
         Estimate engineer-hours saved vs. manual migration benchmark
         Display on dashboard analytics view
```

---

## 6. The Multi-Agent System

The project uses a **multi-agent architecture** where every specialized agent inherits from `BaseAgent`:

### BaseAgent (`agents/base_agent.py`)
The foundation class for all agents. It provides:
- **LLMClient** — wrapper around OpenAI/Ollama/Gemini that handles retries, token counting, and cost tracking
- **AgentEvent system** — emits status/progress/error events to a global event bus that the dashboard WebSocket subscribes to for real-time updates
- **Multi-LLM routing logic** — routes simple tasks to `fast_model` (cheaper), complex tasks to `strong_model` (more accurate) based on code complexity score

### OrchestratorAgent (`agents/orchestrator.py`)
The **master controller** that runs the entire pipeline. Responsibilities:
- Instantiates and coordinates all other agents
- Manages the **self-correction feedback loop** (max 3 retries per file)
- Tracks cumulative API budget and throttles if approaching the limit
- Handles Git branch creation, commits, and GitHub PR opening

### ArchitectAgent (`agents/architect.py`)
The **analyst and planner**. Responsibilities:
- Scans all files in the source directory
- Builds the **dependency graph** (topological sort for safe ordering)
- Detects ORM model definitions and raw SQL queries
- Mines comments, README, and git commit messages for business context
- Outputs an **ordered migration plan** (a list of files in safe migration order)

### CoderAgent (`agents/coder.py`)
The **rewriter**. Responsibilities:
- Runs **rule-based transformations** first (fast, deterministic, tracked as high-confidence)
- Routes remaining code through **LLM rewriting** (RAG-grounded)
- Can generate **2-3 candidate rewrites** for ambiguous or high-risk sections

### TestGeneratorAgent (`agents/test_generator.py`)
The **test creator**. Responsibilities:
- Analyzes legacy functions and infers expected behavior from code logic, docstrings, and usage patterns
- Generates **unit tests** (input/output pairs, edge cases, exception paths) automatically
- These tests become the baseline for both old and new code validation

### TesterAgent (`agents/tester.py`)
The **validator**. Responsibilities:
- Runs tests in a **Docker sandbox** (or subprocess if Docker is disabled)
- Performs **differential (semantic equivalence) testing**: runs old code + new code with the same inputs and compares outputs
- Runs **performance benchmarks** (execution time, memory usage) and flags regressions

### CriticAgent (`agents/critic.py`)
The **arbitrator**. Responsibilities:
- Evaluates multiple code candidates from the Coder
- Scores each candidate on test pass rate, code style consistency, and static analysis signals
- Selects the best candidate, or escalates to human review if no candidate scores confidently

### ReportingAgent (`agents/reporter.py`)
The **explainer**. Responsibilities:
- Compiles all agent outputs into a **structured migration report** per file
- Records: which rules were applied, AI confidence level, test results, security findings, performance delta

---

## 7. Core Modules (The `core/` Directory)

| Module | What It Does |
|---|---|
| `ast_parser.py` | Parses source code into Abstract Syntax Trees using Python's `ast` module or regex-based parsing for non-Python languages |
| `dependency_graph.py` | Builds directed import/call dependency graphs; performs topological sort to determine safe migration order; detects circular dependencies |
| `project_semantic_graph.py` | Deep semantic analysis of the whole project — class hierarchies, data flow, inter-module relationships (the most complex module at 44KB) |
| `universal_parser.py` | Multi-language parser that handles Python, JavaScript, Java, PHP, COBOL and more — normalizes all into a common representation |
| `rag_pipeline.py` | Indexes migration documentation into ChromaDB vector database; retrieves the most relevant migration guides at code-rewrite time |
| `knowledge_memory.py` | Persistent store (JSON/SQLite) of past error patterns and successful fixes; consulted before every rewrite to avoid repeated mistakes |
| `rule_engine.py` | Library of deterministic AST transformation rules (similar to OpenRewrite recipes) — fast, high-confidence mechanical migrations |
| `security_scanner.py` | SAST scanner that checks migrated code for SQL injection, hardcoded secrets, insecure deserialization, and other vulnerability patterns |
| `license_checker.py` | Queries OSV advisory feeds and PyPI/npm advisories; cross-checks new library licenses against the project's declared license policy |
| `roi_calculator.py` | Estimates engineer-hours the migration would take manually (using industry KLOC benchmarks) vs. actual time taken; calculates cost saved |

---

## 8. Language Adapters (The `adapters/` Directory)

Each adapter is a **self-contained plugin** implementing the `BaseAdapter` interface. Adding a new language pair only requires creating a new folder — **no changes to the core pipeline**.

| Adapter Folder | Source Language | Target Language | File Extensions |
|---|---|---|---|
| `python2to3` | Python 2 | Python 3 | `.py` -> `.py` |
| `jquery_to_react` | jQuery / JavaScript | React JSX | `.js`, `.html` -> `.jsx` |
| `js_to_ts` | JavaScript | TypeScript | `.js`, `.jsx`, `.mjs` -> `.ts` |
| `java_to_kotlin` | Java | Kotlin | `.java` -> `.kt` |
| `cpp_to_rust` | C++ | Rust | `.cpp`, `.hpp`, `.cc`, `.cxx`, `.h` -> `.rs` |
| `python_to_go` | Python | Go | `.py` -> `.go` |
| `php_to_python` | PHP | Python 3 | `.php` -> `.py` |
| `cobol_to_java` | COBOL | Java | `.cbl`, `.cob`, `.cpy` -> `.java` |
| `css_to_modern` | Legacy CSS | Modern CSS | `.css` -> `.css` |

Each adapter provides three things:
1. A **language-specific parser** that understands the source language's syntax
2. A set of **rule-based transformation recipes** for known, mechanical migrations
3. A **RAG document index** with migration guides specific to that language pair

---

## 9. Web Dashboard

The dashboard (`dashboard/app.py`) is a **FastAPI web application** that provides a visual interface for the entire system.

| Dashboard Feature | Description |
|---|---|
| **Real-Time Pipeline View** | WebSocket stream shows each agent's status live — the pipeline "lights up" stage by stage as it runs |
| **Migration Analytics Charts** | Aggregated charts: percentage of codebase migrated, self-correction iterations per file, test pass rate trend over time |
| **Before/After Diff Viewer** | GitHub PR-style side-by-side diff of old vs. new code, annotated inline with explanations from the migration report |
| **File Upload** | Upload a ZIP or directory of legacy code directly from the browser to trigger a migration |
| **Migration Reports Viewer** | Browse per-file explainable reports: what changed, why, confidence level, security findings |
| **ROI Calculator** | Displays estimated engineer-hours and USD cost saved by the automated migration |

**Access URL:** `http://127.0.0.1:8000` (after running `python main.py dashboard`)

---

## 10. Configuration & Environment Variables

All configuration lives in `config.py` as Python dataclasses, loaded automatically from the `.env` file.

### Environment Variables (copy `.env.example` to `.env` and fill in)

| Variable | Purpose | Default |
|---|---|---|
| `LLM_PROVIDER` | AI provider to use: `openai`, `google`, `anthropic`, `ollama` | `ollama` |
| `LLM_API_KEY` | Your API key for the chosen provider | *(empty — uses mock mode)* |
| `LLM_STRONG_MODEL` | High-capability model for complex code rewrites | `gemma4:31b-cloud` |
| `LLM_FAST_MODEL` | Cheaper/faster model for simple mechanical rewrites | `gemma4:31b-cloud` |
| `BUDGET_LIMIT_USD` | Maximum total LLM API spend per migration run | `50.0` |
| `USE_DOCKER` | Run old/new code in Docker sandbox for safe testing | `false` |
| `DOCKER_IMAGE` | Docker image to use for the test sandbox | `python:3.11-slim` |
| `GIT_ENABLED` | Enable Git branch isolation and auto-commit | `true` |
| `GITHUB_TOKEN` | GitHub Personal Access Token for opening PRs | *(empty)* |
| `GITHUB_REPO` | Target GitHub repository in `owner/repo` format | *(empty)* |
| `DASHBOARD_HOST` | Network interface for dashboard to bind to | `127.0.0.1` |
| `DASHBOARD_PORT` | Port number for the dashboard web server | `8000` |
| `VERBOSE` | Enable detailed logging output | `true` |

### Configuration Classes in `config.py`

| Class | What It Configures |
|---|---|
| `LLMConfig` | Provider name, API key, Ollama URL, model names, token limit, temperature |
| `CostConfig` | Budget ceiling, cost-per-token rates for strong/fast models, warning threshold |
| `GovernanceConfig` | Risk score thresholds for auto-commit (low) vs. mandatory human review (high) |
| `SandboxConfig` | Docker on/off, image name, execution timeout, memory limit |
| `BenchmarkConfig` | Acceptable performance regression % thresholds, number of benchmark runs |
| `SecurityConfig` | SAST enabled/disabled, minimum severity level to report (LOW/MEDIUM/HIGH/CRITICAL) |
| `GitConfig` | Branch prefix, auto-commit flag, GitHub token and repo |
| `DashboardConfig` | Host and port for the FastAPI server, WebSocket toggle |
| `AppConfig` | Master config — aggregates all above; also sets max self-correction loop count |

---

## 11. All 25 Features — Detailed Breakdown

### Core Pipeline (Features 1-6)

| # | Feature | What It Does |
|---|---|---|
| **1** | **Dependency-Graph-Aware Migration Planning** | Builds a full AST + call graph of the codebase, topologically sorts it, and migrates leaf/independent modules first to prevent broken imports across the codebase |
| **2** | **Semantic Equivalence Verification** | Runs the original code AND the migrated code with the exact same inputs inside a sandbox, then diffs the outputs — goes far beyond "does the new code compile" |
| **3** | **LLM-Based Test Synthesis** | A dedicated Test Generator agent automatically creates unit tests (input/output pairs, edge cases, exception paths) for legacy code that has no existing test coverage |
| **4** | **RAG-Grounded Code Generation** | The Coder agent queries a ChromaDB vector database of real migration guides before rewriting, so its output is anchored to verified documentation rather than guessed syntax |
| **5** | **Hybrid Rule-Based + AI Refactoring** | Deterministic rule-engine transformations handle known patterns first (fast, high confidence); the LLM handles the rest — both are tracked separately so confidence is always known |
| **6** | **Multi-Candidate Generation with Arbitration** | For ambiguous/high-risk code sections, the Coder generates 2-3 rewrite candidates; the Critic agent evaluates them against tests + style + static analysis and picks the best |

### Quality & Security (Features 7-8)

| # | Feature | What It Does |
|---|---|---|
| **7** | **Integrated Security Scanning (SAST)** | SAST scan runs automatically on every migrated file as part of the QA stage; detected vulnerabilities (SQL injection, hardcoded secrets, etc.) are fed back as fix requests |
| **8** | **Performance Regression Benchmarking** | Benchmarks execution time and memory usage for old vs. new code; if the migrated version is more than 20% slower or uses 30% more memory, it's flagged and routed for optimization |

### Governance (Features 9, 23)

| # | Feature | What It Does |
|---|---|---|
| **9** | **Risk-Scored Human-in-the-Loop Gate** | Computes a risk score (diff size + dependency count + test coverage + confidence) per file; low-risk auto-commits to a git branch, high-risk queues for human review on the dashboard |
| **23** | **Dependency & License Compatibility Checker** | When new libraries are introduced, queries OSV and PyPI/npm advisory feeds for known CVEs and checks license compatibility against the project's declared policy |

### Learning & Memory (Feature 10)

| # | Feature | What It Does |
|---|---|---|
| **10** | **Migration Knowledge Memory** | Every time the self-correction loop fixes a failure, the error pattern + successful fix are stored persistently; future runs query this memory first, so the system genuinely improves over time |

### Safety (Feature 11)

| # | Feature | What It Does |
|---|---|---|
| **11** | **Automatic Rollback & Git Branch Isolation** | Every migration runs in its own isolated `codemigrate/` git branch; only merges to target after all gates pass; can automatically revert a specific merge commit if post-deployment issues are detected |

### Transparency (Features 12, 18, 19)

| # | Feature | What It Does |
|---|---|---|
| **12** | **Explainable Migration Report Generator** | Per-file structured report: which rules were applied, which sections were AI-rewritten, confidence levels, test results, security findings, performance delta |
| **18** | **Before/After Code Diff Viewer** | GitHub PR-style side-by-side diff with inline annotation callouts from the migration report — turns review into a readable, explainable experience |
| **19** | **Automated Documentation Generation** | After rewriting code, regenerates docstrings and inline comments to match the new syntax — old comments referencing deprecated APIs are updated automatically |

### Efficiency (Features 13, 20)

| # | Feature | What It Does |
|---|---|---|
| **13** | **Cost/Token-Budget-Aware Orchestration** | Tracks cumulative API spend in real time across all agent calls; if the budget is near its limit, skips expensive operations (multi-candidate generation, deep analysis) to stay within budget |
| **20** | **Multi-LLM Model Routing** | Simple/mechanical files route to the cheap fast model; complex/ambiguous files route to the strong model — chosen automatically based on cyclomatic complexity and RAG confidence |

### Scope Extension (Features 14, 22)

| # | Feature | What It Does |
|---|---|---|
| **14** | **Database/Schema-Aware Migration Support** | During analysis, detects ORM model definitions and raw SQL queries; flags any code migration that would change how these are used as "requires review" in the migration plan and report |
| **22** | **Legacy Documentation/Comment Mining** | The Architect agent scans old code comments, README files, and git commit history to recover business intent and context — passed to the Coder for more accurate, intent-preserving rewrites |

### Extensibility (Feature 15)

| # | Feature | What It Does |
|---|---|---|
| **15** | **Plugin Architecture for New Languages** | Each language pair is a self-contained adapter folder implementing a standard interface; adding support for a new language stack requires only creating a new adapter — no changes to the core pipeline |

### Dashboard & Visualization (Features 16, 17)

| # | Feature | What It Does |
|---|---|---|
| **16** | **Real-Time Agent Pipeline Dashboard** | Live WebSocket UI where the pipeline diagram "lights up" as each agent works — Architect planning, Coder writing, Tester validating — with a live log panel |
| **17** | **Migration Analytics Dashboard** | Aggregated project-wide charts: percentage of codebase migrated, self-correction loop iterations per file, test pass rate trend, estimated engineer-hours saved |

### Production-Readiness (Features 21, 24, 25)

| # | Feature | What It Does |
|---|---|---|
| **21** | **CI/CD Pipeline Integration** | A GitHub webhook triggers the Orchestrator when new legacy code is pushed; instead of a direct commit, the system opens a PR with the migration report as the PR description |
| **24** | **ROI / Cost-Savings Calculator** | Uses lines-of-code migrated + elapsed time + industry-average manual migration benchmark to compute estimated hours and USD cost saved; displayed on the analytics dashboard |
| **25** | **Post-Deployment Monitoring Agent** | After migration is merged, watches production/staging logs for new error signatures; if a regression correlates with a recently migrated file, it's flagged — or auto-patched for low-risk cases |

---

## 12. How to Run the Project

### Prerequisites
- Python 3.11 or newer
- Docker Desktop (optional — needed for full sandbox testing)
- Ollama (optional — for running LLMs locally without an API key)

### Setup

```bash
# 1. Install all Python dependencies
pip install -r requirements.txt

# 2. Copy the environment template and configure it
copy .env.example .env
# Open .env and fill in: LLM_API_KEY, optionally GITHUB_TOKEN, GITHUB_REPO, etc.
```

### CLI Commands

```bash
# Run a DEMO migration on the built-in sample legacy code (no setup needed)
python main.py demo

# Run FULL migration on your own legacy code directory
python main.py migrate ./your-legacy-code --adapter python2to3

# Run ANALYSIS ONLY (see the dependency graph and migration plan, no rewriting)
python main.py analyze ./your-legacy-code

# Launch the WEB DASHBOARD only
python main.py dashboard

# Show all 25 features and their active/inactive status
python main.py features
```

### Available Adapter Names (pass with `--adapter`)

```
python2to3        Python 2 -> Python 3
jquery_to_react   jQuery/JS -> React JSX
js_to_ts          JavaScript -> TypeScript
java_to_kotlin    Java -> Kotlin
cpp_to_rust       C++ -> Rust
python_to_go      Python -> Go
php_to_python     PHP -> Python 3
cobol_to_java     COBOL -> Java
css_to_modern     Legacy CSS -> Modern CSS
```

### Additional CLI Flags

```bash
# Set a custom budget limit (in USD) for this run
python main.py migrate ./code --adapter js_to_ts --budget 10.0

# Set a custom risk threshold for auto-commit (0.0 = commit everything, 1.0 = review everything)
python main.py migrate ./code --adapter python2to3 --risk-threshold 0.5

# Run migration without launching the dashboard afterwards
python main.py migrate ./code --adapter python2to3 --no-dashboard
```

### Output Locations After a Migration Run

| Output | Path |
|---|---|
| Migrated source files | `data/migrated/` |
| Per-file migration reports | `data/reports/` |
| Cost and performance metrics | `data/metrics/` |
| Knowledge memory (growing) | `data/knowledge_base/` |
| ChromaDB RAG vector index | `data/rag_index/` |

---

## 13. Data Flow Diagram

```
User Input (CLI command or Dashboard file upload)
          |
          v
+----------------------------------------------------------+
|                    ORCHESTRATOR AGENT                    |
|  Coordinates all agents, tracks budget, manages Git      |
+---+------------------------------------------------------+
    |
    +-> ADAPTER LOADER
    |       Detect source language, load language-specific
    |       rules + RAG index + file extension mappings
    |
    +-> ARCHITECT AGENT
    |       AST Parser -> Dependency Graph -> Topological Sort
    |       ORM/SQL Detection
    |       Comment + README mining for business context
    |       OUTPUT: Ordered migration plan (file list)
    |
    +-> For each file in plan:
    |
    |   +-> TEST GENERATOR AGENT
    |   |       Generate unit tests if none exist
    |   |       OUTPUT: Baseline test suite
    |   |
    |   +-> RAG PIPELINE + KNOWLEDGE MEMORY (query phase)
    |   |       Retrieve relevant migration documentation
    |   |       Retrieve past errors/fixes for similar code
    |   |
    |   +-> CODER AGENT
    |   |       Rule Engine pass (deterministic)
    |   |       LLM rewrite pass (RAG-grounded)
    |   |       [Optional] Generate 2-3 candidates for risky sections
    |   |
    |   +-> CRITIC AGENT
    |   |       Evaluate candidates
    |   |       Select best or escalate to human
    |   |
    |   +-> TESTER AGENT  [Docker sandbox or subprocess]
    |   |       Differential testing (old code vs new code, same inputs)
    |   |       Security scanner (SAST)
    |   |       Performance benchmarks (time + memory)
    |   |
    |   +-> SELF-CORRECTION LOOP (if failures)
    |   |       Failures -> back to Coder with fix request (max 3 retries)
    |   |       Knowledge Memory updated with error + fix
    |   |
    |   +-> RISK SCORER
    |   |       Compute risk score from multiple factors
    |   |       Low risk  -> auto-commit to codemigrate/ git branch
    |   |       High risk -> queue for human review on dashboard
    |   |
    |   +-> REPORTER AGENT
    |           Compile full per-file migration report (JSON)
    |
    +-> ROI CALCULATOR
    |       Compute hours + cost saved across all files
    |
    v
Dashboard WebSocket  -> Live UI updates (real-time pipeline view)
Git Branch           -> GitHub PR created with report as description
Knowledge Memory     <- Updated with all errors and fixes from this run
data/reports/        <- JSON reports written to disk
data/metrics/        <- Cost and performance metrics logged
```

---

## 14. Comparison with Existing Tools

| Capability | GitHub Copilot | Amazon Q | OpenRewrite | ChatGPT / Claude | **CodeMigrate AI** |
|---|---|---|---|---|---|
| Dependency-aware planning | No | No | No | No | **Yes** |
| Behavioral (differential) testing | No | No | No | No | **Yes** |
| Auto test generation for legacy code | No | No | No | No | **Yes** |
| RAG-grounded rewrites | No | No | No | No | **Yes** |
| Hybrid rule + AI approach | No | No | Rules only | AI only | **Yes** |
| Multi-candidate arbitration | No | No | No | No | **Yes** |
| Integrated SAST security scanning | No | No | No | No | **Yes** |
| Performance regression benchmarking | No | No | No | No | **Yes** |
| Risk-scored human approval gate | No | No | No | No | **Yes** |
| Cross-run learning / knowledge memory | No | No | No | No | **Yes** |
| Git branch isolation and rollback | No | No | No | No | **Yes** |
| Explainable per-file reports | No | No | No | No | **Yes** |
| Token / cost-aware orchestration | No | No | No | No | **Yes** |
| Database / schema dependency awareness | No | No | No | No | **Yes** |
| Pluggable adapter architecture | No | No | Partial | No | **Yes** |
| CI/CD webhook + auto PR | No | No | No | No | **Yes** |
| Post-deployment monitoring | No | No | No | No | **Yes** |

---

> **Summary:** CodeMigrate AI is not just "an AI that rewrites code." It is a **governed, verifiable, self-improving migration pipeline** — addressing correctness, security, performance, cost, human oversight, and extensibility simultaneously. No existing tool in the market solves all of these problems at once.

---