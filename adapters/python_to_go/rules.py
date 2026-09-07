"""
CodeMigrate AI — Python → Go Adapter (Feature 15)

Migrates Python services and scripts to high-performance, statically typed Go
(Golang) with goroutines, structs, interfaces, and explicit error returns.
"""

from pathlib import Path
from adapters.base_adapter import BaseAdapter, register_adapter
from core.ast_parser import PythonASTParser
from core.rule_engine import TransformationRule, Confidence


DOCS_DIR = Path(__file__).resolve().parent / "docs"


class PythonToGoAdapter(BaseAdapter):
    """Adapter for Python → Go migration."""

    @property
    def name(self) -> str:
        return "Python → Go"

    @property
    def source_language(self) -> str:
        return "Python"

    @property
    def target_language(self) -> str:
        return "Go"

    @property
    def file_extensions(self) -> list[str]:
        return [".py"]

    @property
    def target_extension(self) -> str:
        return ".go"

    def get_parser(self):
        return PythonASTParser()

    def get_rules(self) -> list[TransformationRule]:
        """Rules for Python to Go transformation."""
        return [
            # 1. print(...) to fmt.Println(...)
            TransformationRule(
                name="print_to_fmt",
                description="Convert Python print to Go fmt.Println",
                pattern=r'\bprint\(([^)]+)\)',
                replacement=r'fmt.Println(\1)',
                confidence=Confidence.MEDIUM,
            ),
            # 2. None to nil
            TransformationRule(
                name="none_to_nil",
                description="Convert Python None to Go nil",
                pattern=r'\bNone\b',
                replacement='nil',
                confidence=Confidence.HIGH,
            ),
            # 3. True / False to true / false
            TransformationRule(
                name="booleans_to_go",
                description="Convert True/False to true/false",
                pattern=r'\bTrue\b',
                replacement='true',
                confidence=Confidence.HIGH,
            ),
            TransformationRule(
                name="booleans_false_to_go",
                description="Convert False to false",
                pattern=r'\bFalse\b',
                replacement='false',
                confidence=Confidence.HIGH,
            ),
        ]

    def get_rag_doc_paths(self) -> list[str]:
        if DOCS_DIR.exists():
            return [str(p) for p in DOCS_DIR.glob("*.md")]
        return []

    def get_system_prompt(self) -> str:
        return """You are a backend software engineer specializing in Python to Go (Golang) migration.
Transform the provided Python code into idiomatic, performant Go (.go).
- Define a proper `package main` (or appropriate package) and import required standard packages (e.g. `fmt`, `os`, `sync`, `net/http`, `encoding/json`).
- Convert Python classes to Go `struct` types with associated receiver methods.
- Convert Python dictionaries and lists to Go `map[K]V` and slices `[]T`.
- Replace Python exceptions with Go's multi-value `(Result, error)` return pattern.
- Leverage Go concurrency (goroutines and channels / `sync.WaitGroup`) where asynchronous or multi-threaded logic is present.
- Output ONLY the complete Go code inside a ```go block."""


# Register this adapter
register_adapter("python_to_go", PythonToGoAdapter)
