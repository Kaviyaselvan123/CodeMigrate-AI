"""
CodeMigrate AI — Base Adapter (Feature 15)

Abstract interface for language/framework migration adapters.
Each adapter provides:
- A parser for the source language
- Rule-based transformation recipes (Feature 5)
- RAG document paths for grounding (Feature 4)
- Language-specific migration guidance

Adding support for a new migration path is a matter of implementing
this interface — the rest of the pipeline works unchanged.
"""

from abc import ABC, abstractmethod
from pathlib import Path
from typing import Optional

from core.ast_parser import FileAnalysis, PythonASTParser
from core.rule_engine import RuleEngine, TransformationRule


class BaseAdapter(ABC):
    """
    Abstract adapter interface for a specific migration path.
    
    Each concrete adapter (e.g., Python2to3Adapter, JQueryToReactAdapter)
    exposes a standard interface so the Orchestrator can load any adapter
    and the rest of the pipeline works identically.
    """
    
    @property
    @abstractmethod
    def name(self) -> str:
        """Human-readable name of this migration path."""
        ...
    
    @property
    @abstractmethod
    def source_language(self) -> str:
        """Source language/framework being migrated from."""
        ...
    
    @property
    @abstractmethod
    def target_language(self) -> str:
        """Target language/framework being migrated to."""
        ...
    
    @property
    @abstractmethod
    def file_extensions(self) -> list[str]:
        """File extensions this adapter handles (e.g., ['.py'])."""
        ...

    @property
    def target_extension(self) -> str:
        """Target file extension after migration (e.g. '.ts', '.kt', '.rs', '.go')."""
        return ""
    
    @abstractmethod
    def get_parser(self):
        """Return a parser instance for the source language."""
        ...
    
    @abstractmethod
    def get_rules(self) -> list[TransformationRule]:
        """Return the rule-based transformation recipes for this migration."""
        ...
    
    @abstractmethod
    def get_rag_doc_paths(self) -> list[str]:
        """Return paths to RAG documents specific to this migration path."""
        ...
    
    @abstractmethod
    def get_system_prompt(self) -> str:
        """Return the system prompt for the LLM when doing this migration."""
        ...
    
    def get_rule_engine(self) -> RuleEngine:
        """Build and return a configured RuleEngine with this adapter's rules."""
        engine = RuleEngine()
        engine.add_rules(self.get_rules())
        return engine
    
    def parse_file(self, filepath: str) -> FileAnalysis:
        """Parse a file using this adapter's parser."""
        parser = self.get_parser()
        return parser.parse_file(filepath)
    
    def can_handle(self, filepath: str) -> bool:
        """Check if this adapter can handle the given file."""
        return any(filepath.endswith(ext) for ext in self.file_extensions)
    
    def get_migration_context(self) -> str:
        """
        Return additional context about this migration path
        to include in LLM prompts.
        """
        return f"Migration: {self.source_language} → {self.target_language}"


# ── Adapter Registry ─────────────────────────────────────────────────────────

_adapters: dict[str, type] = {}


def register_adapter(name: str, adapter_class: type):
    """Register an adapter class by name."""
    _adapters[name] = adapter_class


def get_adapter(name: str) -> Optional[BaseAdapter]:
    """Get an adapter instance by name."""
    cls = _adapters.get(name)
    if cls:
        return cls()
    return None


def list_adapters() -> list[str]:
    """List all registered adapter names."""
    return list(_adapters.keys())
