"""
CodeMigrate AI — Architect Agent (Features 1, 14, 22)

Responsibilities:
- Build the dependency graph and determine safe migration order (Feature 1)
- Detect ORM models and raw SQL for schema awareness (Feature 14)
- Mine comments, docstrings, and README context (Feature 22)
- Produce a structured migration plan for the Orchestrator
"""

import os
import json
from pathlib import Path
from agents.base_agent import BaseAgent
from core.dependency_graph import DependencyGraph
from core.ast_parser import parse_directory, FileAnalysis
from core.project_semantic_graph import ProjectSemanticGraph, SemanticBlueprint


class ArchitectAgent(BaseAgent):
    """
    The Architect agent analyzes the entire codebase BEFORE any migration begins.
    
    It produces:
    1. A dependency graph of the codebase
    2. A topological migration order (safe order to migrate)
    3. Flags for ORM models, raw SQL, and schema-dependent code
    4. Holistic project semantic blueprint (API routes, cross-file symbol linkages, service topology)
    5. Mined context from comments and documentation
    6. A risk-annotated migration plan with cross-file consistency constraints
    """
    
    def __init__(self, llm_client=None):
        super().__init__("Architect", llm_client)
        self.graph = DependencyGraph()
        self.semantic_graph = ProjectSemanticGraph()
        self.semantic_blueprint: SemanticBlueprint = None
        self.analyses: list[FileAnalysis] = []
        self.migration_plan: list[dict] = []
        self.mined_context: dict[str, dict] = {}  # filepath → context
    
    async def analyze(self, source_dir: str, adapter=None, file_adapters: dict = None) -> dict:
        """
        Analyze the codebase and return a complete architectural blueprint.
        
        Returns:
        - dependency_graph: nodes, edges, cycles
        - semantic_blueprint: cross-file linkages, API routes, service layers
        - migration_plan: ordered list of modules to migrate with constraints
        - orm_modules: modules with ORM models (Feature 14)
        - sql_modules: modules with raw SQL (Feature 14)
        - mined_context: extracted comments and documentation (Feature 22)
        - statistics: overall codebase statistics
        """
        await self.start()
        
        # Step 1: Parse all source files
        await self.emit("progress", f"Parsing source files in {source_dir}...")
        
        from adapters.base_adapter import list_adapters, get_adapter
        if file_adapters:
            all_exts = set()
            for ad_name in file_adapters.values():
                if ad_name and ad_name != "skip":
                    ad = get_adapter(ad_name)
                    if ad:
                        all_exts.update(ad.file_extensions)
            if not all_exts:
                for ad_name in list_adapters():
                    ad = get_adapter(ad_name)
                    if ad:
                        all_exts.update(ad.file_extensions)
            extensions = list(all_exts)
        elif adapter:
            extensions = adapter.file_extensions
        else:
            all_exts = set()
            for ad_name in list_adapters():
                ad = get_adapter(ad_name)
                if ad:
                    all_exts.update(ad.file_extensions)
            extensions = list(all_exts) if all_exts else [".py", ".js", ".jsx", ".ts", ".tsx", ".html", ".htm", ".java", ".cpp", ".php", ".cbl"]

        self.analyses = parse_directory(source_dir, extensions=extensions)
        
        await self.emit("progress", f"Parsed {len(self.analyses)} source files")
        
        # Step 2: Build dependency graph (Feature 1)
        await self.emit("progress", "Building dependency graph...")
        self.graph.build_from_analyses(self.analyses, project_root=source_dir)
        
        graph_stats = self.graph.get_statistics()
        await self.emit("progress", 
            f"Dependency graph: {graph_stats['total_modules']} modules, "
            f"{graph_stats['total_edges']} edges"
        )
        
        # Step 3: Build Semantic Blueprint & Cross-File Topology
        await self.emit("progress", "Building holistic semantic blueprint (API routes & cross-file contracts)...")
        self.semantic_blueprint = self.semantic_graph.build_graph(self.analyses, project_root=source_dir)
        
        num_endpoints = len(self.semantic_blueprint.api_endpoints)
        num_links = len(self.semantic_blueprint.cross_file_links)
        await self.emit("progress",
            f"Semantic Blueprint: {self.semantic_blueprint.architecture_type} architecture, "
            f"{num_endpoints} API endpoints, {num_links} cross-file linkages identified"
        )
        
        # Step 4: Detect cycles
        cycles = self.graph.find_cycles()
        if cycles:
            await self.emit("progress", 
                f"⚠ Found {len(cycles)} circular dependencies — will handle carefully"
            )
        
        # Step 5: Generate migration plan with topological order
        await self.emit("progress", "Computing safe migration order (topological sort)...")
        self.migration_plan = self.graph.get_migration_plan()
        
        # Step 6: Flag ORM/schema modules (Feature 14)
        orm_modules = self.graph.get_orm_modules()
        sql_modules = self.graph.get_sql_modules()
        
        if orm_modules:
            await self.emit("progress", 
                f"🗄 Found {len(orm_modules)} ORM model modules — flagged for schema review"
            )
        if sql_modules:
            await self.emit("progress", 
                f"🗄 Found {len(sql_modules)} modules with raw SQL queries"
            )
        
        # Step 7: Mine context from comments and docs (Feature 22)
        await self.emit("progress", "Mining comments and documentation context...")
        self.mined_context = self._mine_context(source_dir)
        
        # Step 8: Enrich migration plan with mined context and semantic constraints
        for entry in self.migration_plan:
            filepath = entry.get("filepath", "")
            if filepath in self.mined_context:
                entry["context"] = self.mined_context[filepath]
            
            # Attach cross-file semantic constraints
            if filepath in self.semantic_blueprint.file_constraints:
                entry["semantic_constraints"] = self.semantic_blueprint.file_constraints[filepath]
        
        # Compile result
        result = {
            "dependency_graph": self.graph.to_dict(),
            "semantic_blueprint": self.semantic_blueprint.to_dict(),
            "migration_plan": self.migration_plan,
            "orm_modules": [
                {"name": m.name, "filepath": m.filepath}
                for m in orm_modules
            ],
            "sql_modules": [
                {"name": m.name, "filepath": m.filepath}
                for m in sql_modules
            ],
            "mined_context": self.mined_context,
            "statistics": graph_stats,
            "cycles": [[str(n) for n in cycle] for cycle in cycles],
            "total_files": len(self.analyses),
            "total_lines": sum(a.lines_of_code for a in self.analyses),
        }
        
        await self.complete(
            f"Analyzed {len(self.analyses)} files, "
            f"{graph_stats['total_modules']} modules, "
            f"{num_endpoints} API endpoints, "
            f"{result['total_lines']} lines of code"
        )
        
        return result
    
    def _mine_context(self, source_dir: str) -> dict[str, dict]:
        """
        Mine comments, docstrings, and README files for context (Feature 22).
        This context is passed to the Coder agent for more accurate rewrites.
        """
        context = {}
        
        for analysis in self.analyses:
            file_context = {
                "module_docstring": analysis.docstring or "",
                "comments": analysis.comments[:20],  # Limit to top 20 comments
                "function_docs": {},
                "class_docs": {},
            }
            
            for func in analysis.functions:
                if func.docstring:
                    file_context["function_docs"][func.name] = func.docstring
            
            for cls in analysis.classes:
                if cls.docstring:
                    file_context["class_docs"][cls.name] = cls.docstring
                for method in cls.methods:
                    if method.docstring:
                        key = f"{cls.name}.{method.name}"
                        file_context["function_docs"][key] = method.docstring
            
            context[analysis.filepath] = file_context
        
        # Also mine README files in the source directory
        for readme_name in ["README.md", "README.txt", "README", "readme.md"]:
            readme_path = os.path.join(source_dir, readme_name)
            if os.path.isfile(readme_path):
                try:
                    with open(readme_path, "r", encoding="utf-8", errors="replace") as f:
                        readme_content = f.read()
                    context["__readme__"] = {
                        "filepath": readme_path,
                        "content": readme_content[:5000],  # Limit size
                    }
                except IOError:
                    pass
        
        return context
    
    def get_plan_summary(self) -> str:
        """Generate a human-readable summary of the migration plan."""
        if not self.migration_plan:
            return "No migration plan generated yet."
        
        lines = ["## Migration Plan Summary\n"]
        lines.append(f"**Total modules:** {len(self.migration_plan)}")
        lines.append(f"**Migration order:**\n")
        
        for entry in self.migration_plan:
            flags_str = ", ".join(entry.get("flags", [])) if entry.get("flags") else "none"
            lines.append(
                f"{entry['order']}. **{entry['module']}** "
                f"({entry['lines_of_code']} lines, complexity: {entry['complexity']}) "
                f"— Flags: {flags_str}"
            )
        
        return "\n".join(lines)
