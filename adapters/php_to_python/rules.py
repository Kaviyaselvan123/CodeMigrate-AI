"""
CodeMigrate AI — PHP → Python 3 Adapter (Feature 15)

Migrates legacy PHP scripts and web services to modern Python 3 / FastAPI / Flask
with type annotations, clean classes, dicts/lists, and structured error handling.
"""

from pathlib import Path
from adapters.base_adapter import BaseAdapter, register_adapter
from core.universal_parser import UniversalCodeParser
from core.rule_engine import TransformationRule, Confidence


DOCS_DIR = Path(__file__).resolve().parent / "docs"


class PHPToPythonAdapter(BaseAdapter):
    """Adapter for PHP → Python 3 migration."""

    @property
    def name(self) -> str:
        return "PHP → Python 3"

    @property
    def source_language(self) -> str:
        return "PHP"

    @property
    def target_language(self) -> str:
        return "Python 3"

    @property
    def file_extensions(self) -> list[str]:
        return [".php"]

    @property
    def target_extension(self) -> str:
        return ".py"

    def get_parser(self):
        return UniversalCodeParser(language="php")

    def get_rules(self) -> list[TransformationRule]:
        """Rules for PHP to Python 3 transformation."""
        return [
            # 1. Remove <?php and ?>
            TransformationRule(
                name="remove_php_tags",
                description="Remove PHP opening and closing tags",
                pattern=r'<\?php|\?>',
                replacement='',
                confidence=Confidence.HIGH,
            ),
            # 2. echo $x to print(x)
            TransformationRule(
                name="echo_to_print",
                description="Convert PHP echo to Python print()",
                pattern=r'\becho\s+([^;]+);',
                replacement=r'print(\1)',
                confidence=Confidence.HIGH,
            ),
            # 3. $var to var
            TransformationRule(
                name="remove_var_dollar_sign",
                description="Strip dollar sign from PHP variable names",
                pattern=r'\$([A-Za-z0-9_]+)',
                replacement=r'\1',
                confidence=Confidence.MEDIUM,
            ),
            # 4. array(...) to dict/list
            TransformationRule(
                name="array_empty_to_list",
                description="Convert empty array() to empty list []",
                pattern=r'\barray\(\)',
                replacement='[]',
                confidence=Confidence.HIGH,
            ),
        ]

    def get_rag_doc_paths(self) -> list[str]:
        if DOCS_DIR.exists():
            return [str(p) for p in DOCS_DIR.glob("*.md")]
        return []

    def get_system_prompt(self) -> str:
        return """You are a full-stack backend engineer specializing in PHP to Python 3 modernization.
Transform the provided PHP source code into clean, idiomatic Python 3 (.py).
- Remove PHP tags, variable dollar signs ($), and semicolons.
- Convert PHP associative arrays into Python `dict` and indexed arrays into Python `list`.
- Convert PHP classes and methods into standard Python classes with `def __init__(self, ...):` and type hints.
- Replace `mysqli_*` / PDO database calls with standard Python DB-API or SQLAlchemy/sqlite3.
- If the PHP code was a web endpoint handling `$_GET` or `$_POST`, transform it into clean Python functions or FastAPI route handlers.
- Output ONLY the complete Python 3 code inside a ```python block."""


# Register this adapter
register_adapter("php_to_python", PHPToPythonAdapter)
