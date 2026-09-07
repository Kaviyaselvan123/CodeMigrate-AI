"""
CodeMigrate AI — Dependency Graph (Feature 1)

Builds a directed dependency graph from parsed source files,
performs topological sorting to determine safe migration order,
and identifies critical/shared modules.
"""

import os
from collections import defaultdict, deque
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

from core.ast_parser import FileAnalysis, parse_directory


@dataclass
class ModuleNode:
    """Represents a module/file node in the dependency graph."""
    name: str                # Module name (derived from filename)
    filepath: str            # Absolute path
    analysis: Optional[FileAnalysis] = None
    
    # Graph relationships
    depends_on: set = field(default_factory=set)     # Modules this module imports
    depended_by: set = field(default_factory=set)     # Modules that import this one
    
    # Metadata for risk scoring (Feature 9)
    lines_of_code: int = 0
    num_functions: int = 0
    num_classes: int = 0
    complexity_score: float = 0.0
    has_orm_models: bool = False         # Feature 14
    has_sql_queries: bool = False        # Feature 14
    
    @property
    def in_degree(self) -> int:
        """Number of modules that depend on this module."""
        return len(self.depended_by)
    
    @property
    def out_degree(self) -> int:
        """Number of modules this module depends on."""
        return len(self.depends_on)
    
    @property
    def criticality(self) -> float:
        """
        How critical this module is — higher means more modules depend on it.
        Used for risk scoring (Feature 9).
        """
        return self.in_degree + (self.complexity_score * 0.5)


class DependencyGraph:
    """
    Builds and manages the directed dependency graph of a codebase.
    
    Capabilities:
    - Build graph from parsed file analyses
    - Topological sort for safe migration ordering (Feature 1)
    - Identify circular dependencies
    - Compute module criticality for risk scoring (Feature 9)
    - Detect ORM/schema dependencies (Feature 14)
    """
    
    def __init__(self):
        self.nodes: dict[str, ModuleNode] = {}
        self._adjacency: dict[str, set] = defaultdict(set)  # module → set of modules it depends on
        self._reverse_adj: dict[str, set] = defaultdict(set)  # module → set of modules that depend on it
        self._project_modules: set[str] = set()

    def add_module(self, module_name: str, filepath: str = "") -> ModuleNode:
        """Add a module node to the graph."""
        if module_name not in self.nodes:
            self.nodes[module_name] = ModuleNode(name=module_name, filepath=filepath)
            self._project_modules.add(module_name)
        return self.nodes[module_name]

    def add_dependency(self, from_module: str, to_module: str):
        """Register that from_module depends on to_module."""
        self.add_module(from_module)
        self.add_module(to_module)
        self._adjacency[from_module].add(to_module)
        self._reverse_adj[to_module].add(from_module)
        self.nodes[from_module].depends_on.add(to_module)
        self.nodes[to_module].depended_by.add(from_module)

    def has_cycles(self) -> bool:
        """Check if any cycles exist in the graph."""
        return len(self.find_cycles()) > 0
    
    def build_from_analyses(self, analyses: list[FileAnalysis], project_root: str = ""):
        """Build the dependency graph from a list of file analyses."""
        # First pass: register all project modules
        for analysis in analyses:
            module_name = self._filepath_to_module(analysis.filepath, project_root)
            self._project_modules.add(module_name)
            
            node = ModuleNode(
                name=module_name,
                filepath=analysis.filepath,
                analysis=analysis,
                lines_of_code=analysis.lines_of_code,
                num_functions=len(analysis.functions),
                num_classes=len(analysis.classes),
                has_orm_models=any(c.is_orm_model for c in analysis.classes),
                has_sql_queries=len(analysis.raw_sql_queries) > 0,
            )
            
            # Compute complexity score
            all_complexities = [f.complexity for f in analysis.functions]
            for cls in analysis.classes:
                all_complexities.extend([m.complexity for m in cls.methods])
            node.complexity_score = (
                sum(all_complexities) / len(all_complexities) if all_complexities else 1.0
            )
            
            self.nodes[module_name] = node
        
        # Second pass: resolve dependencies (edges)
        for analysis in analyses:
            module_name = self._filepath_to_module(analysis.filepath, project_root)
            
            for imp in analysis.imports:
                dep_module = self._resolve_import(imp.module, module_name)
                if dep_module and dep_module in self._project_modules and dep_module != module_name:
                    self._adjacency[module_name].add(dep_module)
                    self._reverse_adj[dep_module].add(module_name)
                    
                    if module_name in self.nodes:
                        self.nodes[module_name].depends_on.add(dep_module)
                    if dep_module in self.nodes:
                        self.nodes[dep_module].depended_by.add(module_name)
    
    def build_from_directory(self, directory: str):
        """Convenience method: parse a directory and build the graph."""
        analyses = parse_directory(directory)
        self.build_from_analyses(analyses, project_root=directory)
        return analyses
    
    # ── Topological Sort (Feature 1) ─────────────────────────────────────
    
    def topological_sort(self) -> list[str]:
        """
        Return modules in topological order (safe migration order).
        
        Leaf/independent modules come first, shared/core modules later.
        If cycles exist, they are detected and the remaining nodes
        are appended in arbitrary order with a warning.
        """
        in_degree = {}
        for name in self.nodes:
            in_degree[name] = len(self._adjacency.get(name, set()))
        
        # Start with modules that have no dependencies (leaves)
        queue = deque()
        for name, degree in in_degree.items():
            if degree == 0:
                queue.append(name)
        
        order = []
        while queue:
            node = queue.popleft()
            order.append(node)
            
            # Reduce in-degree for all dependents
            for dependent in self._reverse_adj.get(node, set()):
                in_degree[dependent] -= 1
                if in_degree[dependent] == 0:
                    queue.append(dependent)
        
        # If not all nodes are in the order, there's a cycle
        if len(order) < len(self.nodes):
            remaining = set(self.nodes.keys()) - set(order)
            # Append remaining (cyclic) nodes sorted by criticality
            remaining_sorted = sorted(remaining, key=lambda n: self.nodes[n].criticality)
            order.extend(remaining_sorted)
        
        return order
    
    def get_migration_plan(self) -> list[dict]:
        """
        Generate a structured migration plan with ordering, risk info, and flags.
        Returns a list of dicts, one per module in migration order.
        """
        order = self.topological_sort()
        plan = []
        
        for i, module_name in enumerate(order):
            node = self.nodes.get(module_name)
            if not node:
                continue
            
            entry = {
                "order": i + 1,
                "module": module_name,
                "filepath": node.filepath,
                "lines_of_code": node.lines_of_code,
                "depends_on": sorted(node.depends_on),
                "depended_by": sorted(node.depended_by),
                "criticality": round(node.criticality, 2),
                "complexity": round(node.complexity_score, 2),
                "flags": [],
            }
            
            # Flag critical modules
            if node.in_degree >= 3:
                entry["flags"].append("HIGH_DEPENDENCY — many modules depend on this")
            
            # Feature 14: Flag ORM/DB modules
            if node.has_orm_models:
                entry["flags"].append("ORM_MODEL — contains database model definitions")
            if node.has_sql_queries:
                entry["flags"].append("RAW_SQL — contains raw SQL queries, review for schema compatibility")
            
            # Flag high complexity
            if node.complexity_score > 5:
                entry["flags"].append("HIGH_COMPLEXITY — consider multi-candidate generation (F6)")
            
            plan.append(entry)
        
        return plan
    
    # ── Cycle Detection ──────────────────────────────────────────────────
    
    def find_cycles(self) -> list[list[str]]:
        """Find all circular dependencies in the graph."""
        cycles = []
        visited = set()
        rec_stack = set()
        path = []
        
        def dfs(node):
            visited.add(node)
            rec_stack.add(node)
            path.append(node)
            
            for neighbor in self._adjacency.get(node, set()):
                if neighbor not in visited:
                    dfs(neighbor)
                elif neighbor in rec_stack:
                    # Found a cycle
                    cycle_start = path.index(neighbor)
                    cycles.append(path[cycle_start:] + [neighbor])
            
            path.pop()
            rec_stack.discard(node)
        
        for node in self.nodes:
            if node not in visited:
                dfs(node)
        
        return cycles
    
    # ── Query Methods ────────────────────────────────────────────────────
    
    def get_affected_modules(self, changed_module: str) -> set[str]:
        """Get all modules transitively affected by a change to the given module."""
        affected = set()
        queue = deque([changed_module])
        
        while queue:
            current = queue.popleft()
            for dependent in self._reverse_adj.get(current, set()):
                if dependent not in affected:
                    affected.add(dependent)
                    queue.append(dependent)
        
        return affected
    
    def get_orm_modules(self) -> list[ModuleNode]:
        """Get all modules containing ORM model definitions (Feature 14)."""
        return [n for n in self.nodes.values() if n.has_orm_models]
    
    def get_sql_modules(self) -> list[ModuleNode]:
        """Get all modules containing raw SQL queries (Feature 14)."""
        return [n for n in self.nodes.values() if n.has_sql_queries]
    
    def get_critical_modules(self, threshold: int = 3) -> list[ModuleNode]:
        """Get modules with high in-degree (many dependents)."""
        return sorted(
            [n for n in self.nodes.values() if n.in_degree >= threshold],
            key=lambda n: n.in_degree,
            reverse=True,
        )
    
    def get_statistics(self) -> dict:
        """Get overall graph statistics."""
        return {
            "total_modules": len(self.nodes),
            "total_edges": sum(len(deps) for deps in self._adjacency.values()),
            "total_lines_of_code": sum(n.lines_of_code for n in self.nodes.values()),
            "num_orm_modules": len(self.get_orm_modules()),
            "num_sql_modules": len(self.get_sql_modules()),
            "num_critical_modules": len(self.get_critical_modules()),
            "num_cycles": len(self.find_cycles()),
            "avg_complexity": round(
                sum(n.complexity_score for n in self.nodes.values()) / max(len(self.nodes), 1), 2
            ),
        }
    
    # ── Internal Helpers ─────────────────────────────────────────────────
    
    def _filepath_to_module(self, filepath: str, project_root: str) -> str:
        """Convert a filepath to a module name relative to the project root."""
        try:
            rel = os.path.relpath(filepath, project_root)
        except ValueError:
            rel = filepath
        
        # Remove extension and convert separators to dots
        module = Path(rel).with_suffix("").as_posix().replace("/", ".")
        
        # Remove __init__ suffix
        if module.endswith(".__init__"):
            module = module[:-9]
        
        return module
    
    def _resolve_import(self, import_path: str, current_module: str) -> Optional[str]:
        """
        Try to resolve an import path to a project module name.
        Returns None if it's an external/stdlib import.
        """
        # Direct match
        if import_path in self._project_modules:
            return import_path
        
        # Try partial matches (e.g., "utils" might match "myproject.utils")
        for pm in self._project_modules:
            if pm.endswith(f".{import_path}") or pm == import_path:
                return pm
        
        # Check if it's a relative import within the same package
        parts = current_module.split(".")
        if len(parts) > 1:
            parent = ".".join(parts[:-1])
            candidate = f"{parent}.{import_path}"
            if candidate in self._project_modules:
                return candidate
        
        return None
    
    def to_dict(self) -> dict:
        """Serialize the graph to a dictionary (for JSON export / dashboard)."""
        return {
            "nodes": [
                {
                    "name": n.name,
                    "filepath": n.filepath,
                    "lines_of_code": n.lines_of_code,
                    "in_degree": n.in_degree,
                    "out_degree": n.out_degree,
                    "criticality": round(n.criticality, 2),
                    "has_orm": n.has_orm_models,
                    "has_sql": n.has_sql_queries,
                }
                for n in self.nodes.values()
            ],
            "edges": [
                {"from": src, "to": dst}
                for src, dsts in self._adjacency.items()
                for dst in dsts
            ],
            "statistics": self.get_statistics(),
        }
