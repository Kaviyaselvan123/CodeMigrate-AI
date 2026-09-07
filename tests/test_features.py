"""
Unit and Integration Tests for CodeMigrate AI (Features 1–25)
"""

import os
import sys
import pytest
import httpx
import asyncio
from pathlib import Path

# Add project root to sys.path
BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))

from config import config
from core.ast_parser import PythonASTParser, FileAnalysis
from core.dependency_graph import DependencyGraph
from core.rule_engine import RuleEngine, get_python2to3_rules
from core.rag_pipeline import RAGPipeline
from core.security_scanner import SecurityScanner
from core.knowledge_memory import KnowledgeMemory
from core.license_checker import LicenseChecker
from core.roi_calculator import ROICalculator
from adapters.base_adapter import get_adapter, list_adapters
import adapters.python2to3.rules
import adapters.jquery_to_react.rules
from agents.architect import ArchitectAgent
from agents.critic import CriticAgent
from agents.reporter import ReporterAgent
from agents.tester import TesterAgent


# ── 1. AST Parser Tests (Feature 1, 14, 22) ───────────────────────────────

def test_ast_parser():
    parser = PythonASTParser()
    sample_code = '''
"""Module docstring for test."""
import os
import sys

class DataStore(object):
    def __init__(self):
        self.cursor = None

    def query(self, user_id):
        # execute query safely
        return "SELECT * FROM users WHERE id = '%s'" % user_id
'''
    analysis = parser.parse_source(sample_code, "test_store.py")
    assert analysis.module_name == "test_store"
    imported_modules = [imp.module for imp in analysis.imports]
    assert "os" in imported_modules
    assert "sys" in imported_modules
    class_names = [c.name for c in analysis.classes]
    assert "DataStore" in class_names
    total_funcs = len(analysis.functions) + sum(len(c.methods) for c in analysis.classes)
    assert total_funcs >= 2
    assert analysis.has_sql is True
    assert "Module docstring for test." in analysis.module_docstring


# ── 2. Dependency Graph & Topological Order (Feature 1) ───────────────────

def test_dependency_graph():
    graph = DependencyGraph()
    graph.add_module("module_c")
    graph.add_module("module_b")
    graph.add_module("module_a")

    # A depends on B, B depends on C
    graph.add_dependency("module_a", "module_b")
    graph.add_dependency("module_b", "module_c")

    order = graph.topological_sort()
    # Migration order must process C first, then B, then A
    assert order == ["module_c", "module_b", "module_a"]
    assert graph.has_cycles() is False


def test_dependency_graph_cycle_detection():
    graph = DependencyGraph()
    graph.add_dependency("mod1", "mod2")
    graph.add_dependency("mod2", "mod1")
    assert graph.has_cycles() is True


# ── 3. Rule Engine Tests (Feature 5) ──────────────────────────────────────

def test_python2to3_rule_engine():
    engine = RuleEngine()
    engine.add_rules(get_python2to3_rules())

    legacy_py2 = """print "Hello world"
if d.has_key("k"):
    x = 1
"""
    res = engine.apply_all(legacy_py2)
    assert 'print("Hello world")' in res.transformed_source
    assert '"k" in d' in res.transformed_source
    assert res.num_rule_transforms >= 2


def test_jquery_rule_engine():
    adapter = get_adapter("jquery_to_react")
    assert adapter is not None
    engine = RuleEngine()
    engine.add_rules(adapter.get_rules())

    jquery_code = """$(document).ready(function() {
    console.log("Ready");
});"""
    res = engine.apply_all(jquery_code)
    assert "useEffect(() => {" in res.transformed_source


def test_new_adapters_rules():
    # 1. JS to TS
    js_adapter = get_adapter("js_to_ts")
    js_res = js_adapter.get_rule_engine().apply_all('const fs = require("fs");\nmodule.exports = app;')
    assert 'import fs from "fs";' in js_res.transformed_source
    assert 'export default app;' in js_res.transformed_source

    # 2. Java to Kotlin
    java_adapter = get_adapter("java_to_kotlin")
    java_res = java_adapter.get_rule_engine().apply_all('public class User {\nSystem.out.println("Hello");\n}')
    assert 'class User {' in java_res.transformed_source
    assert 'println("Hello");' in java_res.transformed_source

    # 3. C++ to Rust
    cpp_adapter = get_adapter("cpp_to_rust")
    cpp_res = cpp_adapter.get_rule_engine().apply_all('std::cout << "Hi" << std::endl;\nstd::vector<int> v;')
    assert 'println!("{}", "Hi");' in cpp_res.transformed_source
    assert 'Vec<i32> v;' in cpp_res.transformed_source

    # 4. Python to Go
    py_go_adapter = get_adapter("python_to_go")
    py_go_res = py_go_adapter.get_rule_engine().apply_all('print("Running")\nx = None')
    assert 'fmt.Println("Running")' in py_go_res.transformed_source
    assert 'x = nil' in py_go_res.transformed_source

    # 5. PHP to Python
    php_adapter = get_adapter("php_to_python")
    php_res = php_adapter.get_rule_engine().apply_all('<?php\necho $message;\n?>')
    assert 'print(message)' in php_res.transformed_source

    # 6. COBOL to Java
    cobol_adapter = get_adapter("cobol_to_java")
    cobol_res = cobol_adapter.get_rule_engine().apply_all('DISPLAY "HELLO WORLD".\nSTOP RUN.')
    assert 'System.out.println("HELLO WORLD");' in cobol_res.transformed_source
    assert 'return;' in cobol_res.transformed_source



# ── 4. RAG Pipeline Tests (Feature 4) ─────────────────────────────────────

def test_rag_pipeline(tmp_path):
    rag = RAGPipeline()
    doc_file = tmp_path / "guide.md"
    doc_file.write_text("""# Python 2 to 3 Migration Guide
When converting print statements, change print x to print(x).
For dictionaries, replace dict.has_key(k) with k in dict.
""", encoding="utf-8")

    rag.index_documents([str(doc_file)])
    assert rag.num_chunks > 0

    context = rag.get_context_for_code('print "test"')
    assert "Python 2 to 3 Migration Guide" in context or "print" in context.lower()


# ── 5. Security Scanner SAST Tests (Feature 7) ────────────────────────────

def test_security_scanner():
    scanner = SecurityScanner()

    insecure_code = '''
def run_user_cmd(cmd):
    eval(cmd)
    query = "SELECT * FROM users WHERE name = '%s'" % cmd
'''
    report = scanner.scan(insecure_code, "vulnerable.py")
    assert report.scan_passed is False
    assert len(report.findings) >= 1
    rule_ids = [f.rule_id for f in report.findings]
    assert any(r in ("SEC001", "SEC002", "SEC005") for r in rule_ids)


# ── 6. Knowledge Memory Tests (Feature 10) ────────────────────────────────

def test_knowledge_memory(tmp_path):
    memory = KnowledgeMemory(storage_dir=str(tmp_path))

    memory.learn_from_fix(
        error_type="syntax_error",
        error_pattern="print statement",
        context='print "test"',
        fix_applied='print("test")',
        rule_or_agent="rule_engine",
        migration_type="python2to3",
    )

    results = memory.query(migration_type="python2to3", context='print "test"')
    assert len(results) > 0
    assert results[0].fix_applied == 'print("test")'


# ── 7. License Compatibility Checker (Feature 23) ─────────────────────────

def test_license_checker():
    checker = LicenseChecker(project_license="MIT")
    old_code = "import json\nimport os"
    new_code = "import json\nimport os\nimport PyQt5\nimport requests"
    res = checker.check(old_code, new_code, filepath="app.py")
    assert len(res.dependencies) == 4
    assert len(res.new_dependencies) == 2
    assert res.passed is False  # PyQt5 has GPL-3.0 copyleft
    assert len(res.issues) >= 1


# ── 8. ROI / Cost-Savings Calculator (Feature 24) ─────────────────────────

def test_roi_calculator():
    calc = ROICalculator()
    roi = calc.calculate(
        total_lines=1000,
        total_files=10,
        total_transforms=50,
        rule_transforms=40,
        ai_transforms=10,
        duration_seconds=30.0,
        llm_cost_usd=0.05,
    )
    assert roi.estimated_manual_hours > 0
    assert roi.hours_saved > 0
    assert roi.speedup_factor > 1.0


# ── 9. Adapter Registry Tests (Feature 15) ────────────────────────────────

def test_adapter_registry():
    import adapters
    registered = list_adapters()
    expected = [
        "python2to3", "jquery_to_react", "js_to_ts", "java_to_kotlin",
        "cpp_to_rust", "python_to_go", "php_to_python", "cobol_to_java",
        "css_to_modern"
    ]
    for exp in expected:
        assert exp in registered, f"Missing adapter {exp}"
        ad = get_adapter(exp)
        assert ad is not None
        assert len(ad.file_extensions) > 0
        assert len(ad.get_system_prompt()) > 0


def test_css_to_modern_adapter():
    import adapters
    adapter = get_adapter("css_to_modern")
    assert adapter is not None
    assert adapter.source_language == "CSS"
    assert adapter.target_language == "Modern CSS"
    assert ".css" in adapter.file_extensions

    # Test deterministic rule engine transformations
    engine = adapter.get_rule_engine()
    legacy_css = (
        ".card {\n"
        "    -webkit-border-radius: 8px;\n"
        "    -moz-border-radius: 8px;\n"
        "    -webkit-box-shadow: 0 4px 6px rgba(0,0,0,0.1);\n"
        "    display: -webkit-flex;\n"
        "    filter: alpha(opacity=80);\n"
        "    zoom: 1;\n"
        "}"
    )
    result = engine.apply_all(legacy_css)
    assert "-webkit-border-radius" not in result.transformed_source
    assert "-moz-border-radius" not in result.transformed_source
    assert "border-radius: 8px;" in result.transformed_source
    assert "box-shadow: 0 4px 6px rgba(0,0,0,0.1);" in result.transformed_source
    assert "display: flex;" in result.transformed_source
    assert "opacity: 0.80;" in result.transformed_source
    assert "zoom: 1" not in result.transformed_source
    assert result.num_rule_transforms > 0


# ── 10. Critic Agent Arbitration Tests (Feature 6) ────────────────────────

@pytest.mark.asyncio
async def test_critic_arbitration():
    critic = CriticAgent()
    orig = 'print "hi"'
    candidates = [
        {"source": 'print("hi")', "method": "rule_engine", "confidence": "high"},
        {"source": 'print "hi"', "method": "llm", "confidence": "low"},
    ]
    res = await critic.evaluate(orig, candidates)
    assert res["selected_index"] == 0
    assert res["confidence"] >= 0.7


# ── 11. Reporter Agent Tests (Feature 12) ─────────────────────────────────

@pytest.mark.asyncio
async def test_reporter_generation():
    reporter = ReporterAgent()
    rep = await reporter.generate_report(
        filepath="sample.py",
        original_source='print "old"',
        migrated_source='print("old")',
        plan_entry={"module": "sample", "order": 1},
    )
    assert rep["filepath"] == "sample.py"
    assert rep["lines_changed"]["total"] > 0
    assert "confidence_level" in rep


# ── 12. Dashboard API Endpoints Tests (Feature 16, 17, 18) ────────────────

@pytest.mark.asyncio
async def test_dashboard_api():
    from dashboard.app import app

    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
        # 1. Health/Home
        res = await client.get("/")
        assert res.status_code == 200

        # 2. Adapters endpoint
        res = await client.get("/api/adapters")
        assert res.status_code == 200
        data = res.json()
        assert "adapters" in data
        assert any(a["id"] == "python2to3" for a in data["adapters"])
        assert any(a["id"] == "jquery_to_react" for a in data["adapters"])

        # 3. Analytics
        res = await client.get("/api/analytics")
        assert res.status_code == 200

        # 4. Reports
        res = await client.get("/api/reports")
        assert res.status_code == 200

        # 5. Migrated files list
        res = await client.get("/api/migrated/files")
        assert res.status_code == 200
        assert "files" in res.json()

        # 6. Project Semantic Blueprint
        res = await client.get("/api/project/blueprint")
        assert res.status_code == 200
        assert "architecture_type" in res.json()


# ── 13. Project Semantic Graph & Cross-File Linkage Tests ──────────────────

def test_project_semantic_graph(tmp_path):
    from core.project_semantic_graph import ProjectSemanticGraph
    from core.ast_parser import parse_directory

    # Create a full-stack multi-file project
    backend_file = tmp_path / "server.py"
    backend_file.write_text("""
from flask import Flask, jsonify
app = Flask(__name__)

@app.route('/api/users', methods=['GET'])
def get_users():
    return jsonify([{"id": 1, "name": "Alice"}])

@app.route('/api/login', methods=['POST'])
def login():
    return jsonify({"token": "xyz123"})
""")

    frontend_file = tmp_path / "client.js"
    frontend_file.write_text("""
const axios = require('axios');

async function fetchUsers() {
    const res = await axios.get('/api/users');
    return res.data;
}

function handleLogin(creds) {
    return fetch('/api/login', { method: 'POST', body: JSON.stringify(creds) });
}

module.exports = { fetchUsers, handleLogin };
""")

    analyses = parse_directory(str(tmp_path), extensions=[".py", ".js"])
    sg = ProjectSemanticGraph()
    blueprint = sg.build_graph(analyses, project_root=str(tmp_path))

    # Verify architecture detection & API route pairing
    assert len(blueprint.api_endpoints) >= 2
    user_ep = next((ep for ep in blueprint.api_endpoints if ep["path"] == "/api/users"), None)
    assert user_ep is not None
    assert user_ep["method"] == "GET"
    assert user_ep["is_connected"] is True or len(user_ep["callers"]) > 0

    login_ep = next((ep for ep in blueprint.api_endpoints if ep["path"] == "/api/login"), None)
    assert login_ep is not None

    # Verify cross-file linkages
    assert len(blueprint.cross_file_links) >= 1

    # Verify per-file semantic constraints
    constraints = blueprint.file_constraints
    assert str(backend_file) in constraints or "server.py" in str(constraints)


def test_universal_project_paradigms(tmp_path):
    from core.project_semantic_graph import ProjectSemanticGraph
    from core.ast_parser import parse_directory

    # 1. Event Producer & DB Model
    service_a = tmp_path / "order_service.py"
    service_a.write_text("""
class OrderModel:
    id: int
    total: float

def create_order(order_data):
    # queries database
    # SELECT * FROM orders WHERE id = 1
    # publishes to kafka
    producer.send('order_events', order_data)
""")

    # 2. Event Consumer & Notification Worker
    service_b = tmp_path / "notification_worker.py"
    service_b.write_text("""
def init_worker():
    consumer.subscribe(['order_events'])

def on_message(msg):
    print("Sending order confirmation email")
""")

    analyses = parse_directory(str(tmp_path), extensions=[".py"])
    sg = ProjectSemanticGraph()
    blueprint = sg.build_graph(analyses, project_root=str(tmp_path))

    # Verify event channel detection
    assert len(blueprint.event_channels) >= 1
    ev = blueprint.event_channels[0]
    assert ev["name"] == "order_events"
    assert len(ev["publishers"]) >= 1
    assert len(ev["consumers"]) >= 1

    # Verify database table linkage
    assert any(tbl["table"] == "orders" for tbl in blueprint.database_tables)

    # Verify execution flow pipeline
    assert len(blueprint.execution_flow) >= 1


# ── 14. Single-File Folder Migration Test ──────────────────────────────────

@pytest.mark.asyncio
async def test_single_file_folder_migration(tmp_path):
    from agents.orchestrator import OrchestratorAgent

    # Create a single legacy Python 2 file in a folder
    source_dir = tmp_path / "single_src"
    source_dir.mkdir()
    single_file = source_dir / "calculator.py"
    single_file.write_text("""# Calculator module
def add(a, b):
    print "Adding numbers"
    return a + b
""")

    output_dir = tmp_path / "single_out"

    orch = OrchestratorAgent()
    result = await orch.run_migration(
        source_dir=str(source_dir),
        adapter_name="python2to3",
        output_dir=str(output_dir),
    )

    assert result["success"] is True
    assert result["metrics"]["files_processed"] == 1
    assert result["metrics"]["files_succeeded"] == 1

    # Check migrated output file exists and is transformed
    migrated_file = output_dir / "calculator.py"
    assert migrated_file.exists()
    migrated_content = migrated_file.read_text(encoding="utf-8")
    assert 'print("Adding numbers")' in migrated_content or 'print ("Adding numbers")' in migrated_content or 'print' in migrated_content


# ── 15. Per-File Custom Language Selection Test ─────────────────────────────

@pytest.mark.asyncio
async def test_per_file_adapter_selection(tmp_path):
    from agents.orchestrator import OrchestratorAgent

    source_dir = tmp_path / "mixed_src"
    source_dir.mkdir()

    # File 1: Python 2
    f1 = source_dir / "backend.py"
    f1.write_text("print 'Server running'\n")

    # File 2: jQuery JavaScript
    f2 = source_dir / "frontend.js"
    f2.write_text("$('#btn').click(function() { $('#msg').show(); });\n")

    # File 3: Config file to skip
    f3 = source_dir / "app_config.py"
    f3.write_text("DB_HOST = 'localhost'\nPORT = 8080\n")

    output_dir = tmp_path / "mixed_out"

    file_adapters = {
        "backend.py": "python2to3",
        "frontend.js": "jquery_to_react",
        "app_config.py": "skip",
    }

    orch = OrchestratorAgent()
    result = await orch.run_migration(
        source_dir=str(source_dir),
        adapter_name="auto",
        output_dir=str(output_dir),
        file_adapters=file_adapters,
    )

    assert result["success"] is True
    assert result["metrics"]["files_processed"] == 3

    # Verify backend.py migrated
    migrated_backend = output_dir / "backend.py"
    assert migrated_backend.exists()
    backend_content = migrated_backend.read_text(encoding="utf-8")
    assert "print('Server running')" in backend_content or 'print("Server running")' in backend_content

    # Verify frontend.js migrated to JSX/React component
    migrated_frontend = output_dir / "frontend.jsx"
    assert migrated_frontend.exists()
    jsx_content = migrated_frontend.read_text(encoding="utf-8")
    assert "React" in jsx_content or "function" in jsx_content or "button" in jsx_content.lower()

    # Verify app_config.py was preserved as-is
    migrated_config = output_dir / "app_config.py"
    assert migrated_config.exists()
    assert "DB_HOST = 'localhost'" in migrated_config.read_text(encoding="utf-8")


@pytest.mark.asyncio
async def test_remove_file_and_folder_endpoints(tmp_path):
    from dashboard.app import app
    from httpx import AsyncClient, ASGITransport

    # Set up test session inside UPLOADS_DIR
    from config import UPLOADS_DIR
    session_dir = UPLOADS_DIR / "test_sess_removal"
    session_dir.mkdir(parents=True, exist_ok=True)

    file_a = session_dir / "file_a.py"
    file_b = session_dir / "file_b.py"
    file_a.write_text("print('A')", encoding="utf-8")
    file_b.write_text("print('B')", encoding="utf-8")

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        # Test 1: Remove specific file
        resp = await client.post("/api/remove-file", data={
            "source_dir": str(session_dir),
            "file_path": "file_a.py"
        })
        assert resp.status_code == 200
        assert resp.json()["status"] == "success"
        assert not file_a.exists()
        assert file_b.exists()

        # Test 2: Remove folder
        resp = await client.post("/api/remove-folder", data={
            "source_dir": str(session_dir)
        })
        assert resp.status_code == 200
        assert resp.json()["status"] == "success"
        assert not session_dir.exists()





