"""
CodeMigrate AI — AST Parser (Core Module)

Parses Python source files into structured representations:
imports, classes, functions, and their relationships.
Used by the Architect agent (Feature 1) and dependency graph builder.
"""

import ast
import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional


@dataclass
class ImportInfo:
    """Represents a single import statement."""
    module: str                     # e.g., "os.path" or "utils"
    names: list[str] = field(default_factory=list)  # e.g., ["join", "exists"]
    is_from_import: bool = False    # True for "from X import Y"
    alias: Optional[str] = None
    line_number: int = 0

    @property
    def full_module(self) -> str:
        return self.module


@dataclass
class FunctionInfo:
    """Represents a function or method definition."""
    name: str
    line_start: int
    line_end: int
    args: list[str] = field(default_factory=list)
    decorators: list[str] = field(default_factory=list)
    docstring: Optional[str] = None
    calls: list[str] = field(default_factory=list)      # Functions this function calls
    is_method: bool = False
    class_name: Optional[str] = None  # If it's a method, which class
    complexity: int = 1  # Cyclomatic complexity estimate


@dataclass
class ClassInfo:
    """Represents a class definition."""
    name: str
    line_start: int
    line_end: int
    bases: list[str] = field(default_factory=list)       # Parent classes
    methods: list[FunctionInfo] = field(default_factory=list)
    decorators: list[str] = field(default_factory=list)
    docstring: Optional[str] = None
    is_orm_model: bool = False  # Feature 14: DB/schema awareness


@dataclass
class FileAnalysis:
    """Complete analysis of a single source file."""
    filepath: str
    language: str = "python"
    imports: list[ImportInfo] = field(default_factory=list)
    functions: list[FunctionInfo] = field(default_factory=list)
    classes: list[ClassInfo] = field(default_factory=list)
    global_variables: list[str] = field(default_factory=list)
    comments: list[str] = field(default_factory=list)  # Feature 22: comment mining
    docstring: Optional[str] = None  # Module-level docstring
    raw_sql_queries: list[str] = field(default_factory=list)  # Feature 14
    lines_of_code: int = 0
    parse_errors: list[str] = field(default_factory=list)

    @property
    def module_name(self) -> str:
        """Derive a module name from the filepath."""
        p = Path(self.filepath)
        return p.stem

    @property
    def has_sql(self) -> bool:
        """Check if any raw SQL queries were detected."""
        return len(self.raw_sql_queries) > 0

    @property
    def module_docstring(self) -> str:
        """Get the module docstring."""
        return self.docstring or ""

    @property
    def all_function_names(self) -> list[str]:
        names = [f.name for f in self.functions]
        for cls in self.classes:
            for m in cls.methods:
                names.append(f"{cls.name}.{m.name}")
        return names


class PythonASTParser:
    """
    Parses Python source files using the `ast` module.
    Extracts imports, functions, classes, dependencies, ORM models,
    raw SQL, and comments.
    """

    # Known ORM base classes (Feature 14)
    ORM_BASE_CLASSES = {
        "Model", "models.Model",             # Django
        "Base", "DeclarativeBase",            # SQLAlchemy
        "Document",                           # MongoEngine
        "db.Model",                           # Flask-SQLAlchemy
    }

    SQL_KEYWORDS = {"SELECT", "INSERT", "UPDATE", "DELETE", "CREATE", "ALTER", "DROP"}

    def parse_file(self, filepath: str) -> FileAnalysis:
        """Parse a Python file and return its full analysis."""
        analysis = FileAnalysis(filepath=filepath)

        try:
            with open(filepath, "r", encoding="utf-8", errors="replace") as f:
                source = f.read()
        except (IOError, OSError) as e:
            analysis.parse_errors.append(f"Could not read file: {e}")
            return analysis

        analysis.lines_of_code = len(source.splitlines())

        # Extract comments (Feature 22)
        analysis.comments = self._extract_comments(source)

        # Extract raw SQL (Feature 14)
        analysis.raw_sql_queries = self._extract_sql_strings(source)

        # Parse AST
        try:
            tree = ast.parse(source, filename=filepath)
        except SyntaxError as e:
            analysis.parse_errors.append(f"SyntaxError: {e}")
            # Still try to extract what we can
            return analysis

        # Module docstring
        analysis.docstring = ast.get_docstring(tree)

        # Walk the AST
        for node in ast.iter_child_nodes(tree):
            if isinstance(node, (ast.Import, ast.ImportFrom)):
                analysis.imports.extend(self._parse_import(node))
            elif isinstance(node, ast.FunctionDef) or isinstance(node, ast.AsyncFunctionDef):
                analysis.functions.append(self._parse_function(node))
            elif isinstance(node, ast.ClassDef):
                analysis.classes.append(self._parse_class(node))
            elif isinstance(node, ast.Assign):
                analysis.global_variables.extend(self._parse_global_assign(node))

        return analysis

    def parse_source(self, source: str, filepath: str = "<string>") -> FileAnalysis:
        """Parse Python source code directly (not from a file)."""
        analysis = FileAnalysis(filepath=filepath)
        analysis.lines_of_code = len(source.splitlines())
        analysis.comments = self._extract_comments(source)
        analysis.raw_sql_queries = self._extract_sql_strings(source)

        try:
            tree = ast.parse(source, filename=filepath)
        except SyntaxError as e:
            analysis.parse_errors.append(f"SyntaxError: {e}")
            return analysis

        analysis.docstring = ast.get_docstring(tree)

        for node in ast.iter_child_nodes(tree):
            if isinstance(node, (ast.Import, ast.ImportFrom)):
                analysis.imports.extend(self._parse_import(node))
            elif isinstance(node, ast.FunctionDef) or isinstance(node, ast.AsyncFunctionDef):
                analysis.functions.append(self._parse_function(node))
            elif isinstance(node, ast.ClassDef):
                analysis.classes.append(self._parse_class(node))
            elif isinstance(node, ast.Assign):
                analysis.global_variables.extend(self._parse_global_assign(node))

        return analysis

    # ── Import Parsing ───────────────────────────────────────────────────

    def _parse_import(self, node) -> list[ImportInfo]:
        imports = []
        if isinstance(node, ast.Import):
            for alias in node.names:
                imports.append(ImportInfo(
                    module=alias.name,
                    names=[alias.name.split(".")[-1]],
                    is_from_import=False,
                    alias=alias.asname,
                    line_number=node.lineno,
                ))
        elif isinstance(node, ast.ImportFrom):
            module = node.module or ""
            names = [alias.name for alias in node.names]
            imports.append(ImportInfo(
                module=module,
                names=names,
                is_from_import=True,
                line_number=node.lineno,
            ))
        return imports

    # ── Function Parsing ─────────────────────────────────────────────────

    def _parse_function(self, node, class_name: str = None) -> FunctionInfo:
        args = []
        for arg in node.args.args:
            args.append(arg.arg)

        decorators = []
        for dec in node.decorator_list:
            if isinstance(dec, ast.Name):
                decorators.append(dec.id)
            elif isinstance(dec, ast.Attribute):
                decorators.append(ast.dump(dec))
            elif isinstance(dec, ast.Call):
                if isinstance(dec.func, ast.Name):
                    decorators.append(dec.func.id)

        # Extract function calls within the body
        calls = self._extract_calls(node)

        # Estimate cyclomatic complexity
        complexity = self._estimate_complexity(node)

        return FunctionInfo(
            name=node.name,
            line_start=node.lineno,
            line_end=node.end_lineno or node.lineno,
            args=args,
            decorators=decorators,
            docstring=ast.get_docstring(node),
            calls=calls,
            is_method=class_name is not None,
            class_name=class_name,
            complexity=complexity,
        )

    # ── Class Parsing ────────────────────────────────────────────────────

    def _parse_class(self, node) -> ClassInfo:
        bases = []
        for base in node.bases:
            if isinstance(base, ast.Name):
                bases.append(base.id)
            elif isinstance(base, ast.Attribute):
                bases.append(self._attribute_to_string(base))

        methods = []
        for item in node.body:
            if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef)):
                methods.append(self._parse_function(item, class_name=node.name))

        decorators = []
        for dec in node.decorator_list:
            if isinstance(dec, ast.Name):
                decorators.append(dec.id)

        # Feature 14: Detect ORM models
        is_orm = any(b in self.ORM_BASE_CLASSES for b in bases)

        return ClassInfo(
            name=node.name,
            line_start=node.lineno,
            line_end=node.end_lineno or node.lineno,
            bases=bases,
            methods=methods,
            decorators=decorators,
            docstring=ast.get_docstring(node),
            is_orm_model=is_orm,
        )

    # ── Helpers ──────────────────────────────────────────────────────────

    def _parse_global_assign(self, node) -> list[str]:
        names = []
        for target in node.targets:
            if isinstance(target, ast.Name):
                names.append(target.id)
        return names

    def _extract_calls(self, node) -> list[str]:
        """Extract all function/method call names within a node."""
        calls = []
        for child in ast.walk(node):
            if isinstance(child, ast.Call):
                if isinstance(child.func, ast.Name):
                    calls.append(child.func.id)
                elif isinstance(child.func, ast.Attribute):
                    calls.append(child.func.attr)
        return list(set(calls))

    def _estimate_complexity(self, node) -> int:
        """Rough cyclomatic complexity: 1 + number of decision points."""
        complexity = 1
        for child in ast.walk(node):
            if isinstance(child, (ast.If, ast.For, ast.While, ast.ExceptHandler)):
                complexity += 1
            elif isinstance(child, ast.BoolOp):
                complexity += len(child.values) - 1
        return complexity

    def _attribute_to_string(self, node) -> str:
        """Convert an ast.Attribute to a dotted string."""
        parts = []
        current = node
        while isinstance(current, ast.Attribute):
            parts.append(current.attr)
            current = current.value
        if isinstance(current, ast.Name):
            parts.append(current.id)
        return ".".join(reversed(parts))

    def _extract_comments(self, source: str) -> list[str]:
        """Extract all comment lines from source (Feature 22)."""
        comments = []
        for line in source.splitlines():
            stripped = line.strip()
            if stripped.startswith("#"):
                comments.append(stripped)
        return comments

    def _extract_sql_strings(self, source: str) -> list[str]:
        """Extract string literals that look like SQL queries (Feature 14)."""
        sql_queries = []
        try:
            tree = ast.parse(source)
            for node in ast.walk(tree):
                if isinstance(node, ast.Constant) and isinstance(node.value, str):
                    upper = node.value.strip().upper()
                    if any(upper.startswith(kw) for kw in self.SQL_KEYWORDS):
                        sql_queries.append(node.value.strip())
        except SyntaxError:
            pass
        return sql_queries


def parse_directory(directory: str, extensions: list[str] = None) -> list[FileAnalysis]:
    """Parse all source files matching extensions in a directory tree."""
    extensions = extensions or [".py"]
    py_parser = PythonASTParser()
    analyses = []

    # Import UniversalCodeParser lazily
    from core.universal_parser import UniversalCodeParser
    universal_parser = UniversalCodeParser()

    for root, dirs, files in os.walk(directory):
        # Skip hidden directories and common non-source directories
        dirs[:] = [d for d in dirs if not d.startswith(".") and d not in {"__pycache__", "node_modules", ".git", "venv", "env"}]
        for filename in files:
            if any(filename.endswith(ext) for ext in extensions):
                filepath = os.path.join(root, filename)
                if filename.endswith(".py"):
                    analysis = py_parser.parse_file(filepath)
                else:
                    analysis = universal_parser.parse_file(filepath)
                analyses.append(analysis)

    return analyses
