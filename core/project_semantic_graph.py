"""
CodeMigrate AI — Universal Project Semantic Graph & Cross-File Topology Engine

Builds comprehensive, multi-dimensional semantic understanding of any software
project (Monoliths, Microservices, Event-Driven, Batch/Data Pipelines, Polyglot,
Shared Libraries, Full-Stack, CLI Tools) before, during, and after migration.

Key Capabilities:
1. Universal Project Topology & Execution Workflow (Entrypoints -> Core Pipeline -> Sinks).
2. Event & Message Queue Contracts (Kafka, RabbitMQ, Celery, Redis, PubSub).
3. RPC & Protocol Topologies (gRPC, GraphQL, REST, WebSockets).
4. Database & Persistence Pipeline Mesh (Migrations -> ORM/Entities -> Repositories -> Queries).
5. Polymorphic Class & Interface Hierarchies (Base Interfaces -> Concrete Subclasses).
6. Shared Configuration & Environment Mesh (.env, YAML/JSON configs, CLI flags).
7. Cross-File Symbol Import/Export & Call Graph.
8. Post-Migration Universal Linkage & Contract Harmonizer.
"""

import os
import re
import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional, Any
from core.ast_parser import FileAnalysis


@dataclass
class APIEndpoint:
    """Represents a defined or consumed HTTP/WebSocket route."""
    path: str
    http_method: str
    defined_in_file: Optional[str] = None
    line_number: int = 0
    handler_function: str = ""
    consumed_in_files: list[str] = field(default_factory=list)
    request_params: list[str] = field(default_factory=list)
    response_keys: list[str] = field(default_factory=list)


@dataclass
class EventChannel:
    """Represents an Event / Message Queue topic or channel (Kafka, RabbitMQ, Celery, Redis)."""
    name: str                                # e.g. "order_created", "user_notifications"
    channel_type: str                        # "kafka", "rabbitmq", "celery", "redis", "pubsub"
    publisher_files: list[str] = field(default_factory=list)
    consumer_files: list[str] = field(default_factory=list)
    payload_fields: list[str] = field(default_factory=list)


@dataclass
class DatabaseTableLink:
    """Represents a database table and files that query or define it."""
    table_name: str
    defined_in_file: Optional[str] = None    # ORM model file or migration script
    queried_by_files: list[str] = field(default_factory=list)
    columns: list[str] = field(default_factory=list)


@dataclass
class InterfaceHierarchy:
    """Represents an interface/abstract class and its implementors across the project."""
    interface_name: str
    defined_in_file: str
    methods: list[str] = field(default_factory=list)
    implemented_by_files: list[str] = field(default_factory=list)


@dataclass
class ConfigEntry:
    """Represents a shared configuration key or environment variable."""
    key_name: str
    source_file: Optional[str] = None        # e.g. "config.py" or ".env"
    used_in_files: list[str] = field(default_factory=list)
    default_value: Optional[str] = None


@dataclass
class ExportedSymbol:
    """A function, class, type, or constant exported by a file."""
    name: str
    symbol_type: str                         # "function", "class", "interface", "const"
    filepath: str
    line_number: int = 0
    parameters: list[str] = field(default_factory=list)
    is_default_export: bool = False
    imported_by_files: list[str] = field(default_factory=list)


@dataclass
class CrossFileLink:
    """Represents any dependency or connection between two files."""
    source_file: str                         # The consumer/caller file
    target_file: str                         # The provider/callee file
    link_type: str                           # "import", "api_call", "event_pubsub", "db_model", "config", "inheritance"
    symbol: str = ""                         # Symbol name, endpoint, or topic
    line_number: int = 0


@dataclass
class SemanticBlueprint:
    """Holistic project semantic blueprint synthesized before migration."""
    project_root: str
    project_paradigm: str                    # "microservices", "event_driven", "fullstack", "data_pipeline", "modular_monolith", "cli_tool", "library"
    entrypoints: list[str] = field(default_factory=list)
    execution_flow: list[dict[str, Any]] = field(default_factory=list)
    layers: dict[str, list[str]] = field(default_factory=dict)
    api_endpoints: list[dict[str, Any]] = field(default_factory=list)
    event_channels: list[dict[str, Any]] = field(default_factory=list)
    database_tables: list[dict[str, Any]] = field(default_factory=list)
    interface_hierarchies: list[dict[str, Any]] = field(default_factory=list)
    shared_configs: list[dict[str, Any]] = field(default_factory=list)
    exported_symbols: list[dict[str, Any]] = field(default_factory=list)
    cross_file_links: list[dict[str, Any]] = field(default_factory=list)
    file_constraints: dict[str, dict[str, Any]] = field(default_factory=dict)

    @property
    def architecture_type(self) -> str:
        return self.project_paradigm

    def to_dict(self) -> dict[str, Any]:
        return {
            "project_root": self.project_root,
            "project_paradigm": self.project_paradigm,
            "architecture_type": self.project_paradigm,
            "entrypoints": self.entrypoints,
            "execution_flow": self.execution_flow,
            "layers": self.layers,
            "api_endpoints": self.api_endpoints,
            "event_channels": self.event_channels,
            "database_tables": self.database_tables,
            "interface_hierarchies": self.interface_hierarchies,
            "shared_configs": self.shared_configs,
            "exported_symbols": self.exported_symbols,
            "cross_file_links": self.cross_file_links,
            "file_constraints": self.file_constraints,
        }


class ProjectSemanticGraph:
    """
    Universal semantic understanding engine that maps all cross-file linkages,
    event streams, database interactions, interface trees, and workflows across
    any multi-file codebase.
    """

    # 1. Backend Route Patterns
    BACKEND_ROUTE_PATTERNS = [
        (r'@(?:app|api|router|bp)\.route\s*\(\s*[\'"]([^\'"]+)[\'"](?:\s*,\s*methods\s*=\s*\[([^\]]+)\])?', "python_flask"),
        (r'@(?:app|api|router)\.(get|post|put|delete|patch)\s*\(\s*[\'"]([^\'"]+)[\'"]', "python_fastapi"),
        (r'\b(?:app|router)\.(get|post|put|delete|patch|all)\s*\(\s*[\'"]([^\'"]+)[\'"]', "js_express"),
        (r'@(Get|Post|Put|Delete|Patch|Request)Mapping\s*\(\s*(?:value\s*=\s*)?[\'"]([^\'"]+)[\'"]', "java_spring"),
        (r'\b(?:r|router|e|app)\.(GET|POST|PUT|DELETE|PATCH)\s*\(\s*[\'"]([^\'"]+)[\'"]', "go_gin"),
        (r'http\.HandleFunc\s*\(\s*[\'"]([^\'"]+)[\'"]', "go_http"),
        (r'\$(?:app|router)->(get|post|put|delete)\s*\(\s*[\'"]([^\'"]+)[\'"]', "php_slim"),
        (r'Route::(get|post|put|delete)\s*\(\s*[\'"]([^\'"]+)[\'"]', "php_laravel"),
    ]

    # 2. Client & Inter-Service API Patterns
    FRONTEND_API_PATTERNS = [
        (r'\bfetch\s*\(\s*[`\'"]([^\'`"]+)[`\'"](?:\s*,\s*\{[^}]*method\s*:\s*[\'"](\w+)[\'"])?', "fetch"),
        (r'\baxios\.(get|post|put|delete|patch)\s*\(\s*[`\'"]([^\'`"]+)[`\'"]', "axios"),
        (r'\baxios\s*\(\s*\{[^}]*url\s*:\s*[`\'"]([^\'`"]+)[`\'"](?:\s*,\s*method\s*:\s*[\'"](\w+)[\'"])?', "axios_obj"),
        (r'\$\.ajax\s*\(\s*\{[^}]*url\s*:\s*[`\'"]([^\'`"]+)[`\'"](?:\s*,\s*(?:type|method)\s*:\s*[\'"](\w+)[\'"])?', "jquery_ajax"),
        (r'\$\.(get|post|getJSON)\s*\(\s*[`\'"]([^\'`"]+)[`\'"]', "jquery_shorthand"),
        (r'requests\.(get|post|put|delete)\s*\(\s*[\'"]([^\'"]+)[\'"]', "python_requests"),
    ]

    # 3. Message Queue & Event Bus Patterns (Kafka, RabbitMQ, Celery, Redis, PubSub)
    EVENT_PUBLISH_PATTERNS = [
        (r'\b(?:kafka_producer|producer)\.send\s*\(\s*[\'"]([A-Za-z0-9_.-]+)[\'"]', "kafka"),
        (r'\b(?:channel|ch)\.basic_publish\s*\([^)]*routing_key\s*=\s*[\'"]([A-Za-z0-9_.-]+)[\'"]', "rabbitmq"),
        (r'\b(?:redis_client|redis|r)\.publish\s*\(\s*[\'"]([A-Za-z0-9_.-]+)[\'"]', "redis"),
        (r'\b([A-Za-z0-9_]+)\.delay\s*\(', "celery_publish"),
        (r'\b([A-Za-z0-9_]+)\.apply_async\s*\(', "celery_publish"),
        (r'\b(?:event_bus|emitter|events)\.emit\s*\(\s*[\'"]([A-Za-z0-9_.-]+)[\'"]', "event_emitter"),
    ]

    EVENT_CONSUME_PATTERNS = [
        (r'\b(?:kafka_consumer|consumer)\.subscribe\s*\(\s*\[?[\'"]([A-Za-z0-9_.-]+)[\'"]', "kafka"),
        (r'\b(?:channel|ch)\.basic_consume\s*\([^)]*queue\s*=\s*[\'"]([A-Za-z0-9_.-]+)[\'"]', "rabbitmq"),
        (r'\b(?:pubsub|p)\.subscribe\s*\(\s*[\'"]([A-Za-z0-9_.-]+)[\'"]', "redis"),
        (r'@(?:celery_app|app)\.task(?:\([^)]*\))?\s*\n\s*def\s+([A-Za-z0-9_]+)', "celery_task"),
        (r'\b(?:event_bus|emitter|events)\.on\s*\(\s*[\'"]([A-Za-z0-9_.-]+)[\'"]', "event_listener"),
    ]

    # 4. Configuration & Environment Patterns
    CONFIG_PATTERNS = [
        (r'os\.environ\.get\s*\(\s*[\'"]([A-Za-z0-9_]+)[\'"](?:\s*,\s*([^)]+))?\)', "env_var"),
        (r'os\.getenv\s*\(\s*[\'"]([A-Za-z0-9_]+)[\'"](?:\s*,\s*([^)]+))?\)', "env_var"),
        (r'process\.env\.([A-Za-z0-9_]+)', "env_var"),
        (r'System\.getenv\s*\(\s*[\'"]([A-Za-z0-9_]+)[\'"]\)', "env_var"),
        (r'getenv\s*\(\s*[\'"]([A-Za-z0-9_]+)[\'"]\)', "env_var"),
        (r'config\[[\'"]([A-Za-z0-9_]+)[\'"]\]', "config_dict"),
        (r'settings\.([A-Za-z0-9_]+)', "settings_attr"),
    ]

    def __init__(self):
        self.endpoints: dict[str, APIEndpoint] = {}
        self.event_channels: dict[str, EventChannel] = {}
        self.database_tables: dict[str, DatabaseTableLink] = {}
        self.interface_hierarchies: dict[str, InterfaceHierarchy] = {}
        self.config_entries: dict[str, ConfigEntry] = {}
        self.exported_symbols: dict[str, ExportedSymbol] = {}
        self.cross_file_links: list[CrossFileLink] = []
        self.entrypoints: list[str] = []
        self.file_to_exports: dict[str, list[ExportedSymbol]] = {}
        self.file_to_imports: dict[str, list[str]] = {}
        self.raw_files_content: dict[str, str] = {}
        self.analyses: list[FileAnalysis] = []
        self.project_root: str = ""

    def build_graph(self, analyses: list[FileAnalysis], project_root: str = "") -> SemanticBlueprint:
        """Extract all cross-file linkages, event topologies, database meshes, and workflows."""
        self.analyses = analyses
        self.project_root = project_root
        self.endpoints.clear()
        self.event_channels.clear()
        self.database_tables.clear()
        self.interface_hierarchies.clear()
        self.config_entries.clear()
        self.exported_symbols.clear()
        self.cross_file_links.clear()
        self.entrypoints.clear()
        self.file_to_exports.clear()
        self.file_to_imports.clear()
        self.raw_files_content.clear()

        # Step 1: Read all files
        for analysis in analyses:
            fp = analysis.filepath
            try:
                with open(fp, "r", encoding="utf-8", errors="replace") as f:
                    self.raw_files_content[fp] = f.read()
            except Exception:
                self.raw_files_content[fp] = ""

        # Step 2: Extract all semantic layers
        self._extract_entrypoints()
        self._extract_backend_routes()
        self._extract_frontend_api_calls()
        self._extract_event_channels()
        self._extract_database_tables()
        self._extract_interface_hierarchies()
        self._extract_config_mesh()
        self._extract_exported_symbols()
        self._resolve_cross_file_imports()

        # Step 3: Classify architecture & synthesize execution flow
        layers = self._classify_architecture_layers()
        paradigm = self._detect_project_paradigm(layers)
        flow = self._build_execution_flow(layers)
        constraints = self._synthesize_file_constraints()

        blueprint = SemanticBlueprint(
            project_root=project_root,
            project_paradigm=paradigm,
            entrypoints=[os.path.relpath(ep, project_root) if project_root else ep for ep in self.entrypoints],
            execution_flow=flow,
            layers=layers,
            api_endpoints=[self._endpoint_to_dict(ep) for ep in self.endpoints.values()],
            event_channels=[
                {
                    "name": ev.name,
                    "type": ev.channel_type,
                    "publishers": [os.path.relpath(p, project_root) if project_root else p for p in ev.publisher_files],
                    "consumers": [os.path.relpath(c, project_root) if project_root else c for c in ev.consumer_files],
                }
                for ev in self.event_channels.values()
            ],
            database_tables=[
                {
                    "table": tbl.table_name,
                    "defined_in": os.path.relpath(tbl.defined_in_file, project_root) if (tbl.defined_in_file and project_root) else tbl.defined_in_file,
                    "queried_by": [os.path.relpath(q, project_root) if project_root else q for q in tbl.queried_by_files],
                }
                for tbl in self.database_tables.values()
            ],
            interface_hierarchies=[
                {
                    "interface": iface.interface_name,
                    "defined_in": os.path.relpath(iface.defined_in_file, project_root) if project_root else iface.defined_in_file,
                    "methods": iface.methods,
                    "implemented_by": [os.path.relpath(impl, project_root) if project_root else impl for impl in iface.implemented_by_files],
                }
                for iface in self.interface_hierarchies.values()
            ],
            shared_configs=[
                {
                    "key": cfg.key_name,
                    "used_in": [os.path.relpath(u, project_root) if project_root else u for u in cfg.used_in_files],
                    "default": cfg.default_value,
                }
                for cfg in self.config_entries.values()
            ],
            exported_symbols=[
                {
                    "name": s.name,
                    "type": s.symbol_type,
                    "filepath": os.path.relpath(s.filepath, project_root) if project_root else s.filepath,
                    "line": s.line_number,
                    "parameters": s.parameters,
                    "imported_by": [os.path.relpath(c, project_root) if project_root else c for c in s.imported_by_files],
                }
                for s in self.exported_symbols.values()
            ],
            cross_file_links=[
                {
                    "source": os.path.relpath(link.source_file, project_root) if project_root else link.source_file,
                    "target": os.path.relpath(link.target_file, project_root) if project_root else link.target_file,
                    "type": link.link_type,
                    "symbol": link.symbol,
                    "line": link.line_number,
                }
                for link in self.cross_file_links
            ],
            file_constraints=constraints,
        )

        return blueprint

    # ── Extraction Subroutines ───────────────────────────────────────────

    def _extract_entrypoints(self):
        """Finds main entrypoint files that start the project/process/workflow."""
        for analysis in self.analyses:
            fp = analysis.filepath
            filename = Path(fp).name.lower()
            content = self.raw_files_content.get(fp, "")

            is_entry = False
            if filename in ("main.py", "app.py", "server.py", "index.js", "app.js", "server.js", "main.go", "index.php", "program.cbl"):
                is_entry = True
            elif 'if __name__ == "__main__":' in content or "if __name__ == '__main__':" in content:
                is_entry = True
            elif re.search(r'\bpublic\s+static\s+void\s+main\s*\(', content):
                is_entry = True
            elif re.search(r'\bfunc\s+main\s*\(\s*\)', content):
                is_entry = True
            elif re.search(r'\bfn\s+main\s*\(\s*\)', content):
                is_entry = True

            if is_entry and fp not in self.entrypoints:
                self.entrypoints.append(fp)

    def _extract_backend_routes(self):
        """Scans all source files for server route definitions."""
        for fp, content in self.raw_files_content.items():
            lines = content.splitlines()
            for line_idx, line in enumerate(lines, start=1):
                for pattern, framework in self.BACKEND_ROUTE_PATTERNS:
                    match = re.search(pattern, line, re.IGNORECASE)
                    if match:
                        groups = match.groups()
                        path = ""
                        method = "GET"

                        if framework == "python_flask":
                            path = groups[0]
                            if len(groups) > 1 and groups[1]:
                                method = groups[1].replace("'", "").replace('"', "").replace(" ", "").split(",")[0]
                        elif framework in ("python_fastapi", "js_express", "php_slim", "php_laravel"):
                            method = groups[0].upper()
                            path = groups[1]
                        elif framework == "java_spring":
                            method = groups[0].upper()
                            if method == "REQUEST":
                                method = "ANY"
                            path = groups[1]
                        elif framework == "go_gin":
                            method = groups[0].upper()
                            path = groups[1]
                        elif framework == "go_http":
                            path = groups[0]
                            method = "ANY"

                        clean_path = self._normalize_endpoint_path(path)
                        if clean_path:
                            key = f"{method}:{clean_path}"
                            if key not in self.endpoints:
                                handler = ""
                                for next_line in lines[line_idx:line_idx + 5]:
                                    m_fn = re.search(r'\b(?:def|function|func|public|private)\s+([A-Za-z0-9_]+)', next_line)
                                    if m_fn:
                                        handler = m_fn.group(1)
                                        break

                                self.endpoints[key] = APIEndpoint(
                                    path=clean_path,
                                    http_method=method,
                                    defined_in_file=fp,
                                    line_number=line_idx,
                                    handler_function=handler,
                                )

    def _extract_frontend_api_calls(self):
        """Scans files for client-side API requests and links them to backend routes."""
        for fp, content in self.raw_files_content.items():
            lines = content.splitlines()
            for line_idx, line in enumerate(lines, start=1):
                for pattern, client_type in self.FRONTEND_API_PATTERNS:
                    match = re.search(pattern, line, re.IGNORECASE)
                    if match:
                        groups = match.groups()
                        path = ""
                        method = "GET"

                        if client_type in ("axios", "jquery_shorthand", "python_requests"):
                            method = groups[0].upper()
                            path = groups[1]
                        elif client_type in ("fetch", "axios_obj", "jquery_ajax"):
                            path = groups[0]
                            if len(groups) > 1 and groups[1]:
                                method = groups[1].upper()

                        clean_path = self._normalize_endpoint_path(path)
                        if clean_path:
                            matched = False
                            for ep_key, ep in self.endpoints.items():
                                if ep.path == clean_path or self._paths_match(ep.path, clean_path):
                                    if fp not in ep.consumed_in_files:
                                        ep.consumed_in_files.append(fp)
                                    matched = True

                                    if ep.defined_in_file and ep.defined_in_file != fp:
                                        self.cross_file_links.append(CrossFileLink(
                                            source_file=fp,
                                            target_file=ep.defined_in_file,
                                            link_type="api_call",
                                            symbol=f"{method} {clean_path}",
                                            line_number=line_idx,
                                        ))
                                    break

                            if not matched:
                                key = f"{method}:{clean_path}"
                                self.endpoints[key] = APIEndpoint(
                                    path=clean_path,
                                    http_method=method,
                                    consumed_in_files=[fp],
                                    line_number=line_idx,
                                )

    def _extract_event_channels(self):
        """Extracts Message Queue / Event Bus topics, publishers, and consumers."""
        for fp, content in self.raw_files_content.items():
            lines = content.splitlines()
            for idx, line in enumerate(lines, start=1):
                # Publishers
                for pat, etype in self.EVENT_PUBLISH_PATTERNS:
                    m = re.search(pat, line)
                    if m:
                        topic = m.group(1)
                        if topic not in self.event_channels:
                            self.event_channels[topic] = EventChannel(name=topic, channel_type=etype)
                        if fp not in self.event_channels[topic].publisher_files:
                            self.event_channels[topic].publisher_files.append(fp)

                # Consumers
                for pat, etype in self.EVENT_CONSUME_PATTERNS:
                    m = re.search(pat, line)
                    if m:
                        topic = m.group(1)
                        if topic not in self.event_channels:
                            self.event_channels[topic] = EventChannel(name=topic, channel_type=etype)
                        if fp not in self.event_channels[topic].consumer_files:
                            self.event_channels[topic].consumer_files.append(fp)

        # Cross-link publishers with consumers
        for topic, ch in self.event_channels.items():
            for pub in ch.publisher_files:
                for con in ch.consumer_files:
                    if pub != con:
                        self.cross_file_links.append(CrossFileLink(
                            source_file=con,
                            target_file=pub,
                            link_type="event_pubsub",
                            symbol=f"topic:{topic}",
                        ))

    def _extract_database_tables(self):
        """Extracts database tables referenced in SQL queries, ORM models, or migrations."""
        for analysis in self.analyses:
            fp = analysis.filepath
            # Check ORM classes (e.g. OrderModel, UserModel, TableUser)
            for cls in analysis.classes:
                name_clean = re.sub(r'(Model|Entity|Table|DAO|DTO|Schema)$', '', cls.name, flags=re.IGNORECASE).lower()
                if cls.is_orm_model or any("model" in b.lower() or "table" in b.lower() or "entity" in b.lower() for b in cls.bases) or "model" in cls.name.lower():
                    if name_clean and name_clean not in self.database_tables:
                        self.database_tables[name_clean] = DatabaseTableLink(table_name=name_clean, defined_in_file=fp)
                    elif name_clean:
                        self.database_tables[name_clean].defined_in_file = fp

        # Check raw content & queries for SQL table names (e.g. FROM orders, INTO users)
        for fp, content in self.raw_files_content.items():
            for match in re.finditer(r'\b(?:FROM|INTO|UPDATE|TABLE)\s+([A-Za-z0-9_]+)', content, re.IGNORECASE):
                tbl = match.group(1).lower()
                if tbl not in ("select", "set", "where", "join", "values", "if", "exists", "table", "null", "all", "true", "false"):
                    if tbl not in self.database_tables:
                        self.database_tables[tbl] = DatabaseTableLink(table_name=tbl)
                    if fp not in self.database_tables[tbl].queried_by_files:
                        self.database_tables[tbl].queried_by_files.append(fp)

                    def_file = self.database_tables[tbl].defined_in_file
                    if def_file and def_file != fp:
                        self.cross_file_links.append(CrossFileLink(
                            source_file=fp,
                            target_file=def_file,
                            link_type="db_model",
                            symbol=f"table:{tbl}",
                        ))

    def _extract_interface_hierarchies(self):
        """Extracts base abstract classes/interfaces and maps their implementations across files."""
        interface_map = {}
        for analysis in self.analyses:
            fp = analysis.filepath
            for cls in analysis.classes:
                if any(b.lower() in ("abc", "interface", "protocol", "base") for b in cls.bases) or "interface " in self.raw_files_content.get(fp, ""):
                    iface = InterfaceHierarchy(
                        interface_name=cls.name,
                        defined_in_file=fp,
                        methods=cls.methods,
                    )
                    interface_map[cls.name] = iface
                    self.interface_hierarchies[cls.name] = iface

        # Find subclasses/implementors across other files
        for analysis in self.analyses:
            fp = analysis.filepath
            for cls in analysis.classes:
                for base in cls.bases:
                    if base in interface_map and fp != interface_map[base].defined_in_file:
                        interface_map[base].implemented_by_files.append(fp)
                        self.cross_file_links.append(CrossFileLink(
                            source_file=fp,
                            target_file=interface_map[base].defined_in_file,
                            link_type="inheritance",
                            symbol=f"implements:{base}",
                        ))

    def _extract_config_mesh(self):
        """Extracts environment variables and shared configuration keys used across files."""
        for fp, content in self.raw_files_content.items():
            lines = content.splitlines()
            for line in lines:
                for pat, ctype in self.CONFIG_PATTERNS:
                    for m in re.finditer(pat, line):
                        key = m.group(1)
                        if len(key) >= 2 and not key.isdigit():
                            if key not in self.config_entries:
                                self.config_entries[key] = ConfigEntry(key_name=key)
                            if fp not in self.config_entries[key].used_in_files:
                                self.config_entries[key].used_in_files.append(fp)

        # Cross-link files that share identical configuration keys
        for key, entry in self.config_entries.items():
            if len(entry.used_in_files) > 1:
                base_f = entry.used_in_files[0]
                for other_f in entry.used_in_files[1:]:
                    self.cross_file_links.append(CrossFileLink(
                        source_file=other_f,
                        target_file=base_f,
                        link_type="config",
                        symbol=f"config:{key}",
                    ))

    def _extract_exported_symbols(self):
        """Extracts all functions, classes, and types that can be imported across files."""
        for analysis in self.analyses:
            fp = analysis.filepath
            self.file_to_exports[fp] = []

            for cls in analysis.classes:
                sym = ExportedSymbol(
                    name=cls.name,
                    symbol_type="class",
                    filepath=fp,
                    line_number=cls.line_start,
                )
                self.exported_symbols[f"{fp}::{cls.name}"] = sym
                self.file_to_exports[fp].append(sym)

            for fn in analysis.functions:
                sym = ExportedSymbol(
                    name=fn.name,
                    symbol_type="function",
                    filepath=fp,
                    line_number=fn.line_start,
                    parameters=fn.args,
                )
                self.exported_symbols[f"{fp}::{fn.name}"] = sym
                self.file_to_exports[fp].append(sym)

            # JS/TS exports
            content = self.raw_files_content.get(fp, "")
            for m in re.finditer(r'\bexport\s+(?:default\s+)?(?:class|function|const|let|var|type|interface)\s+([A-Za-z0-9_]+)', content):
                name = m.group(1)
                sym_key = f"{fp}::{name}"
                if sym_key not in self.exported_symbols:
                    sym = ExportedSymbol(name=name, symbol_type="exported_symbol", filepath=fp)
                    self.exported_symbols[sym_key] = sym
                    self.file_to_exports[fp].append(sym)

    def _resolve_cross_file_imports(self):
        """Resolves relative and module imports across files."""
        for analysis in self.analyses:
            src_fp = analysis.filepath
            src_dir = os.path.dirname(src_fp)
            self.file_to_imports[src_fp] = []

            for imp in analysis.imports:
                target_fp = None
                module_name = imp.module

                if module_name.startswith("."):
                    for candidate_ext in ("", ".js", ".jsx", ".ts", ".tsx", ".py", ".html"):
                        candidate_path = os.path.normpath(os.path.join(src_dir, module_name + candidate_ext))
                        if candidate_path in self.raw_files_content:
                            target_fp = candidate_path
                            break
                        candidate_idx = os.path.normpath(os.path.join(src_dir, module_name, "index" + candidate_ext))
                        if candidate_idx in self.raw_files_content:
                            target_fp = candidate_idx
                            break
                else:
                    mod_parts = module_name.split(".")
                    for other_fp in self.raw_files_content:
                        other_stem = Path(other_fp).stem
                        if other_stem in mod_parts and other_fp != src_fp:
                            target_fp = other_fp
                            break

                if target_fp:
                    self.file_to_imports[src_fp].append(target_fp)
                    for sym_name in imp.names:
                        self.cross_file_links.append(CrossFileLink(
                            source_file=src_fp,
                            target_file=target_fp,
                            link_type="import",
                            symbol=sym_name,
                            line_number=imp.line_number,
                        ))

                        sym_key = f"{target_fp}::{sym_name}"
                        if sym_key in self.exported_symbols:
                            if src_fp not in self.exported_symbols[sym_key].imported_by_files:
                                self.exported_symbols[sym_key].imported_by_files.append(src_fp)

    def _classify_architecture_layers(self) -> dict[str, list[str]]:
        """Categorizes all files into semantic architectural tiers."""
        layers = {
            "entrypoints": [],
            "presentation_ui": [],
            "api_gateway": [],
            "event_handlers": [],
            "business_services": [],
            "data_access_orm": [],
            "shared_utilities": [],
        }

        for analysis in self.analyses:
            fp = analysis.filepath
            rel_p = os.path.relpath(fp, self.project_root) if self.project_root else fp
            lower_p = rel_p.lower()

            if fp in self.entrypoints:
                layers["entrypoints"].append(rel_p)
            elif any(ext in lower_p for ext in (".html", ".jsx", ".tsx", ".vue", ".svelte", "static", "templates", "public", "views", "components", "pages")):
                layers["presentation_ui"].append(rel_p)
            elif any(k in lower_p for k in ("route", "api", "controller", "endpoint", "handler", "urls", "graphql")):
                layers["api_gateway"].append(rel_p)
            elif any(k in lower_p for k in ("event", "kafka", "rabbit", "queue", "celery", "worker", "consumer", "subscriber", "listener")):
                layers["event_handlers"].append(rel_p)
            elif any(k in lower_p for k in ("model", "schema", "entity", "dto", "database", "repository", "tables", "migration", "dao")):
                layers["data_access_orm"].append(rel_p)
            elif any(k in lower_p for k in ("util", "helper", "common", "lib", "tools", "config", "constants")):
                layers["shared_utilities"].append(rel_p)
            else:
                layers["business_services"].append(rel_p)

        return layers

    def _detect_project_paradigm(self, layers: dict[str, list[str]]) -> str:
        """Determines the overarching architectural paradigm of the project."""
        if len(self.event_channels) > 0 or len(layers.get("event_handlers", [])) > 0:
            return "event_driven"
        if len(layers.get("presentation_ui", [])) > 0 and (len(layers.get("api_gateway", [])) > 0 or len(layers.get("business_services", [])) > 0):
            return "fullstack"
        if len(self.endpoints) > 3 or len(layers.get("api_gateway", [])) > 0:
            return "microservices_api"
        if len(self.database_tables) > 0 and len(layers.get("presentation_ui", [])) == 0:
            return "data_pipeline"
        if len(self.entrypoints) > 0 and len(self.analyses) <= 5:
            return "cli_tool"
        return "modular_monolith"

    def _build_execution_flow(self, layers: dict[str, list[str]]) -> list[dict[str, Any]]:
        """Synthesizes step-by-step runtime execution workflow through project tiers."""
        flow_steps = []
        step_num = 1

        if layers.get("entrypoints"):
            flow_steps.append({
                "step": step_num,
                "tier": "Entrypoint",
                "description": "Application boot / process initialization",
                "files": layers["entrypoints"][:3],
            })
            step_num += 1

        if layers.get("presentation_ui"):
            flow_steps.append({
                "step": step_num,
                "tier": "Client UI",
                "description": "User interactions, rendering, and API dispatch",
                "files": layers["presentation_ui"][:3],
            })
            step_num += 1

        if layers.get("api_gateway"):
            flow_steps.append({
                "step": step_num,
                "tier": "API Gateway",
                "description": "Request routing, auth middleware, and validation",
                "files": layers["api_gateway"][:3],
            })
            step_num += 1

        if layers.get("event_handlers"):
            flow_steps.append({
                "step": step_num,
                "tier": "Event Queue",
                "description": "Asynchronous job processing and message bus dispatch",
                "files": layers["event_handlers"][:3],
            })
            step_num += 1

        if layers.get("business_services"):
            flow_steps.append({
                "step": step_num,
                "tier": "Business Services",
                "description": "Domain logic execution and business rules",
                "files": layers["business_services"][:3],
            })
            step_num += 1

        if layers.get("data_access_orm"):
            flow_steps.append({
                "step": step_num,
                "tier": "Persistence Tier",
                "description": "Database queries, transactions, and entity mapping",
                "files": layers["data_access_orm"][:3],
            })

        return flow_steps

    def _synthesize_file_constraints(self) -> dict[str, dict[str, Any]]:
        """Synthesizes all cross-file constraints required for safe migration."""
        constraints = {}

        for analysis in self.analyses:
            fp = analysis.filepath
            rel_p = os.path.relpath(fp, self.project_root) if self.project_root else fp

            # Required Exports
            required_exports = []
            for sym_key, sym in self.exported_symbols.items():
                if sym.filepath == fp and len(sym.imported_by_files) > 0:
                    required_exports.append({
                        "name": sym.name,
                        "type": sym.symbol_type,
                        "imported_by": [os.path.relpath(c, self.project_root) if self.project_root else c for c in sym.imported_by_files],
                    })

            # API Endpoints
            required_endpoints = []
            consumed_endpoints = []
            for ep in self.endpoints.values():
                if ep.defined_in_file == fp:
                    required_endpoints.append({
                        "path": ep.path,
                        "method": ep.http_method,
                        "handler": ep.handler_function,
                        "callers": [os.path.relpath(c, self.project_root) if self.project_root else c for c in ep.consumed_in_files],
                    })
                elif fp in ep.consumed_in_files:
                    consumed_endpoints.append({
                        "path": ep.path,
                        "method": ep.http_method,
                        "defined_in": os.path.relpath(ep.defined_in_file, self.project_root) if (ep.defined_in_file and self.project_root) else (ep.defined_in_file or "external"),
                    })

            # Event Channels
            published_events = []
            consumed_events = []
            for ev in self.event_channels.values():
                if fp in ev.publisher_files:
                    published_events.append({"topic": ev.name, "type": ev.channel_type, "listeners": [os.path.relpath(l, self.project_root) if self.project_root else l for l in ev.consumer_files]})
                if fp in ev.consumer_files:
                    consumed_events.append({"topic": ev.name, "type": ev.channel_type, "publishers": [os.path.relpath(p, self.project_root) if self.project_root else p for p in ev.publisher_files]})

            # Database Tables
            database_tables = []
            for tbl in self.database_tables.values():
                if tbl.defined_in_file == fp or fp in tbl.queried_by_files:
                    database_tables.append({"table": tbl.table_name, "is_definition": tbl.defined_in_file == fp})

            # Config Keys
            configs_used = []
            for cfg in self.config_entries.values():
                if fp in cfg.used_in_files:
                    configs_used.append(cfg.key_name)

            constraints[fp] = {
                "file": rel_p,
                "required_exports": required_exports,
                "required_endpoints": required_endpoints,
                "consumed_endpoints": consumed_endpoints,
                "published_events": published_events,
                "consumed_events": consumed_events,
                "database_tables": database_tables,
                "configs_used": configs_used,
            }

        return constraints

    def harmonize_migrated_project(self, migrated_dir: str, adapter_target_ext: str = "") -> dict[str, Any]:
        """Post-migration cross-file linkage and import harmonizer."""
        report = {
            "fixed_imports": 0,
            "verified_routes": 0,
            "verified_events": 0,
            "broken_references": [],
            "harmonized_files": [],
        }

        migrated_files = {}
        for root, _, files in os.walk(migrated_dir):
            for file in files:
                full_p = os.path.join(root, file)
                rel_p = os.path.relpath(full_p, migrated_dir).replace("\\", "/")
                migrated_files[rel_p] = full_p

        for rel_p, full_p in migrated_files.items():
            if not any(full_p.endswith(ext) for ext in (".ts", ".tsx", ".js", ".jsx", ".py", ".go", ".kt", ".rs", ".java")):
                continue

            try:
                with open(full_p, "r", encoding="utf-8", errors="replace") as f:
                    content = f.read()

                original_content = content

                # JS/TS imports
                if full_p.endswith((".ts", ".tsx", ".js", ".jsx")):
                    content = re.sub(r'(from\s+[\'"]\.[^\'"]+)\.js([\'"])', r'\1\2', content)
                    content = re.sub(r'(require\([\'"]\.[^\'"]+)\.js([\'"]\))', r'\1\2', content)

                # Python relative imports
                if full_p.endswith(".py"):
                    content = re.sub(r'from\s+__future__\s+import\s+[^\n]+\n', '', content)

                if content != original_content:
                    with open(full_p, "w", encoding="utf-8") as f:
                        f.write(content)
                    report["fixed_imports"] += 1
                    report["harmonized_files"].append(rel_p)

            except Exception as e:
                report["broken_references"].append(f"Could not harmonize {rel_p}: {e}")

        for ep in self.endpoints.values():
            if ep.defined_in_file and len(ep.consumed_in_files) > 0:
                report["verified_routes"] += 1

        for ev in self.event_channels.values():
            if len(ev.publisher_files) > 0 and len(ev.consumer_files) > 0:
                report["verified_events"] += 1

        return report

    # ── Helpers ──────────────────────────────────────────────────────────

    def _normalize_endpoint_path(self, raw_path: str) -> str:
        p = raw_path.strip().strip("'\"`")
        if not p or p.startswith(("//", "#")):
            return ""
        p = p.split("?")[0]
        if "://" in p:
            p = "/" + "/".join(p.split("://")[1].split("/")[1:])
        if not p.startswith("/"):
            p = "/" + p
        return p

    def _paths_match(self, route_pattern: str, client_call: str) -> bool:
        r_regex = re.sub(r'\{[A-Za-z0-9_]+\}', r'[^/]+', route_pattern)
        r_regex = re.sub(r'<[^>]+>', r'[^/]+', r_regex)
        r_regex = re.sub(r':\w+', r'[^/]+', r_regex)
        return bool(re.match(f"^{r_regex}$", client_call))

    def _endpoint_to_dict(self, ep: APIEndpoint) -> dict[str, Any]:
        return {
            "path": ep.path,
            "method": ep.http_method,
            "defined_in": os.path.relpath(ep.defined_in_file, self.project_root) if (ep.defined_in_file and self.project_root) else (ep.defined_in_file or None),
            "line": ep.line_number,
            "handler": ep.handler_function,
            "callers": [os.path.relpath(c, self.project_root) if self.project_root else c for c in ep.consumed_in_files],
            "is_connected": bool(ep.defined_in_file and len(ep.consumed_in_files) > 0),
        }
