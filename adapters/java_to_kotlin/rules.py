"""
CodeMigrate AI — Java → Kotlin Adapter (Feature 15)

Migrates enterprise Java (Java 8/11/17/21) code to idiomatic Kotlin with null
safety, data classes, extension functions, coroutines, and concise syntax.
"""

from pathlib import Path
from adapters.base_adapter import BaseAdapter, register_adapter
from core.universal_parser import UniversalCodeParser
from core.rule_engine import TransformationRule, Confidence


DOCS_DIR = Path(__file__).resolve().parent / "docs"


class JavaToKotlinAdapter(BaseAdapter):
    """Adapter for Java → Kotlin migration."""

    @property
    def name(self) -> str:
        return "Java → Kotlin"

    @property
    def source_language(self) -> str:
        return "Java"

    @property
    def target_language(self) -> str:
        return "Kotlin"

    @property
    def file_extensions(self) -> list[str]:
        return [".java"]

    @property
    def target_extension(self) -> str:
        return ".kt"

    def get_parser(self):
        return UniversalCodeParser(language="java")

    def get_rules(self) -> list[TransformationRule]:
        """Rules for Java to Kotlin transformation."""
        return [
            # 1. System.out.println to println
            TransformationRule(
                name="sysout_to_println",
                description="Convert System.out.println to Kotlin println",
                pattern=r'System\.out\.println\s*\(',
                replacement='println(',
                confidence=Confidence.HIGH,
            ),
            # 2. final String x to val x
            TransformationRule(
                name="final_var_to_val",
                description="Convert final variable to val",
                pattern=r'\bfinal\s+(?:String|int|long|double|boolean|[A-Z][A-Za-z0-9_<>]+)\s+([A-Za-z0-9_]+)\s*=',
                replacement=r'val \1 =',
                confidence=Confidence.MEDIUM,
            ),
            # 3. new Object() to Object()
            TransformationRule(
                name="remove_new_keyword",
                description="Remove new keyword for instantiation",
                pattern=r'\bnew\s+([A-Z][A-Za-z0-9_<>]+)\s*\(',
                replacement=r'\1(',
                confidence=Confidence.HIGH,
            ),
            # 4. public class Foo to class Foo
            TransformationRule(
                name="public_class_to_class",
                description="Convert public class to class",
                pattern=r'\bpublic\s+class\s+([A-Za-z0-9_]+)',
                replacement=r'class \1',
                confidence=Confidence.HIGH,
            ),
        ]

    def get_rag_doc_paths(self) -> list[str]:
        if DOCS_DIR.exists():
            return [str(p) for p in DOCS_DIR.glob("*.md")]
        return []

    def get_system_prompt(self) -> str:
        return """You are an expert Java and Kotlin modernization architect.
Transform the provided Java source code into idiomatic, modern Kotlin (.kt).
- Convert Java POJOs and JavaBeans into concise Kotlin `data class`.
- Utilize Kotlin null-safety (`?`, `?.`, `?:`, `let`).
- Replace verbose getters/setters with Kotlin properties.
- Convert static utility methods into top-level functions or extension functions.
- Use `val` for immutability by default, `var` only when mutable state is required.
- Translate Java Streams/Collections to idiomatic Kotlin standard library collection functions.
- Output ONLY the complete Kotlin code inside a ```kotlin block."""


# Register this adapter
register_adapter("java_to_kotlin", JavaToKotlinAdapter)
