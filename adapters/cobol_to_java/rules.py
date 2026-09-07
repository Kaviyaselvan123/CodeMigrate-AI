"""
CodeMigrate AI — COBOL → Java Adapter (Feature 15)

Migrates mainframe legacy COBOL applications to modern object-oriented Java
services with BigDecimal monetary precision, Spring Boot / POJO structures,
and modular methods replacing sections and paragraphs.
"""

from pathlib import Path
from adapters.base_adapter import BaseAdapter, register_adapter
from core.universal_parser import UniversalCodeParser
from core.rule_engine import TransformationRule, Confidence


DOCS_DIR = Path(__file__).resolve().parent / "docs"


class CobolToJavaAdapter(BaseAdapter):
    """Adapter for COBOL → Java migration."""

    @property
    def name(self) -> str:
        return "COBOL → Java"

    @property
    def source_language(self) -> str:
        return "COBOL"

    @property
    def target_language(self) -> str:
        return "Java"

    @property
    def file_extensions(self) -> list[str]:
        return [".cbl", ".cob", ".cpy"]

    @property
    def target_extension(self) -> str:
        return ".java"

    def get_parser(self):
        return UniversalCodeParser(language="cobol")

    def get_rules(self) -> list[TransformationRule]:
        """Rules for COBOL to Java transformation."""
        return [
            # 1. DISPLAY to System.out.println
            TransformationRule(
                name="display_to_sysout",
                description="Convert COBOL DISPLAY statement to Java System.out.println",
                pattern=r'\bDISPLAY\s+([^.]+)\.',
                replacement=r'System.out.println(\1);',
                confidence=Confidence.MEDIUM,
            ),
            # 2. STOP RUN to System.exit(0)
            TransformationRule(
                name="stop_run_to_exit",
                description="Convert STOP RUN to return / System.exit(0)",
                pattern=r'\bSTOP\s+RUN\.',
                replacement='return;',
                confidence=Confidence.HIGH,
            ),
        ]

    def get_rag_doc_paths(self) -> list[str]:
        if DOCS_DIR.exists():
            return [str(p) for p in DOCS_DIR.glob("*.md")]
        return []

    def get_system_prompt(self) -> str:
        return """You are an enterprise legacy migration engineer specializing in COBOL to Java modernization.
Transform the provided COBOL program into clean, modern, object-oriented Java (.java).
- Convert `DATA DIVISION` / `WORKING-STORAGE SECTION` field definitions (e.g. `PIC 9(n)`, `PIC X(n)`, `COMP-3`) into Java private fields (e.g., `int`, `long`, `String`, `BigDecimal`).
- Use `java.math.BigDecimal` for financial/currency fields to preserve exact arithmetic precision.
- Convert `PROCEDURE DIVISION` paragraphs and `PERFORM` routines into structured, well-named Java methods.
- Replace `EVALUATE` statements with Java `switch` expressions or `if-else` blocks.
- Encapsulate the logic into a cleanly structured Java class with public execution methods.
- Output ONLY the complete Java code inside a ```java block."""


# Register this adapter
register_adapter("cobol_to_java", CobolToJavaAdapter)
