"""
CodeMigrate AI — Python 2 → 3 Adapter (Feature 15)

Full adapter implementation for Python 2 to Python 3 migration.
Provides parser, rule-based transformations, RAG document paths,
and LLM system prompts specific to this migration path.
"""

from pathlib import Path

from adapters.base_adapter import BaseAdapter, register_adapter
from adapters.python2to3.parser import Python2Parser
from core.rule_engine import TransformationRule, get_python2to3_rules


class Python2to3Adapter(BaseAdapter):
    """
    Adapter for Python 2 → Python 3 migration.
    
    Handles:
    - Print statement → function
    - Old-style exceptions
    - Deprecated builtins (xrange, raw_input, unicode, etc.)
    - Dict method changes (.iteritems, .has_key, etc.)
    - String/bytes handling (partial — complex cases go to LLM)
    - Old-style classes
    """
    
    @property
    def name(self) -> str:
        return "Python 2 → Python 3"
    
    @property
    def source_language(self) -> str:
        return "Python 2"
    
    @property
    def target_language(self) -> str:
        return "Python 3"
    
    @property
    def file_extensions(self) -> list[str]:
        return [".py"]
    
    def get_parser(self):
        return Python2Parser()
    
    def get_rules(self) -> list[TransformationRule]:
        return get_python2to3_rules()
    
    def get_rag_doc_paths(self) -> list[str]:
        """Return paths to Python 2→3 migration documentation."""
        docs_dir = Path(__file__).parent / "docs"
        return [str(p) for p in docs_dir.glob("*.md")] if docs_dir.exists() else []
    
    def get_system_prompt(self) -> str:
        return """You are an expert Python migration engineer specializing in Python 2 to Python 3 migration.

Your task is to rewrite Python 2 code to Python 3 while:
1. Preserving exact functional behavior (semantic equivalence)
2. Using modern Python 3 idioms and best practices
3. Properly handling unicode/bytes changes
4. Updating all deprecated APIs to their Python 3 equivalents
5. Maintaining code readability and style consistency

Key migration areas:
- print statement → print() function
- Old-style exceptions → new syntax (except X as e)
- dict methods: .iteritems()/.itervalues()/.iterkeys() → .items()/.values()/.keys()
- raw_input() → input()
- xrange() → range()
- unicode() → str()
- Integer division behavior
- String/bytes/unicode handling
- Removed builtins: reduce, apply, execfile, etc.
- metaclass syntax changes
- Relative imports

Output ONLY the migrated Python 3 code. Do not include explanations."""
    
    def get_migration_context(self) -> str:
        return """Migration: Python 2 → Python 3
Key changes:
- Print is now a function
- Strings are Unicode by default
- Integer division returns float (use // for floor division)
- dict.keys()/values()/items() return views, not lists
- Many builtins moved to functools/itertools
- New exception syntax required
- New metaclass syntax
- Relative imports require explicit dot notation"""


# Register this adapter
register_adapter("python2to3", Python2to3Adapter)
