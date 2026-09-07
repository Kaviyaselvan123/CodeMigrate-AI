"""
CodeMigrate AI — JavaScript → TypeScript Adapter (Feature 15)

Migrates legacy JavaScript (ES5/ES6/CommonJS) to modern TypeScript with strong
static types, interfaces, type annotations, and clean ES module imports.
"""

from pathlib import Path
from adapters.base_adapter import BaseAdapter, register_adapter
from core.universal_parser import UniversalCodeParser
from core.rule_engine import TransformationRule, Confidence


DOCS_DIR = Path(__file__).resolve().parent / "docs"


class JSToTSAdapter(BaseAdapter):
    """Adapter for JavaScript → TypeScript migration."""

    @property
    def name(self) -> str:
        return "JavaScript → TypeScript"

    @property
    def source_language(self) -> str:
        return "JavaScript"

    @property
    def target_language(self) -> str:
        return "TypeScript"

    @property
    def file_extensions(self) -> list[str]:
        return [".js", ".jsx", ".mjs"]

    @property
    def target_extension(self) -> str:
        return ".ts"

    def get_parser(self):
        return UniversalCodeParser(language="javascript")

    def get_rules(self) -> list[TransformationRule]:
        """Rules for JavaScript to TypeScript conversion."""
        return [
            # 1. Convert var to let/const
            TransformationRule(
                name="var_to_let",
                description="Replace var declarations with let/const",
                pattern=r'\bvar\s+([A-Za-z0-9_]+)\s*=',
                replacement=r'const \1 =',
                confidence=Confidence.MEDIUM,
            ),
            # 2. CommonJS require to ES6 import
            TransformationRule(
                name="require_to_import",
                description="Convert CommonJS require to ES6 import",
                pattern=r'(?:const|let|var)\s+([A-Za-z0-9_{}\s,]*[A-Za-z0-9_{}])\s*=\s*require\([\'"]([^\'"]+)[\'"]\);?',
                replacement=r'import \1 from "\2";',
                confidence=Confidence.HIGH,
            ),
            # 3. module.exports to export default
            TransformationRule(
                name="module_exports_to_export",
                description="Convert module.exports to export default",
                pattern=r'module\.exports\s*=\s*([A-Za-z0-9_]+);?',
                replacement=r'export default \1;',
                confidence=Confidence.HIGH,
            ),
            # 4. exports.foo to export const foo
            TransformationRule(
                name="named_exports_to_export",
                description="Convert exports.name to export const name",
                pattern=r'exports\.([A-Za-z0-9_]+)\s*=',
                replacement=r'export const \1 =',
                confidence=Confidence.HIGH,
            ),
        ]

    def get_rag_doc_paths(self) -> list[str]:
        if DOCS_DIR.exists():
            return [str(p) for p in DOCS_DIR.glob("*.md")]
        return []

    def get_system_prompt(self) -> str:
        return """You are a TypeScript and JavaScript modernizing specialist.
Transform the provided JavaScript code into production-grade TypeScript (.ts / .tsx).
- Add strict type annotations for all function parameters, return types, variables, and object structures.
- Define clean TypeScript `interface` or `type` aliases for structured data.
- Convert CommonJS (`require`/`module.exports`) to standard ES Modules (`import`/`export`).
- Avoid using `any`; use generics, union types, or `unknown` with type guards where appropriate.
- Preserve all runtime business logic and async/await flows.
- Return ONLY the complete TypeScript code inside a ```typescript block."""


# Register this adapter
register_adapter("js_to_ts", JSToTSAdapter)
