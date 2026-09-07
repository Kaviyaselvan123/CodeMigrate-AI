"""
CodeMigrate AI — C++ → Rust Adapter (Feature 15)

Migrates C++ code (C++11/14/17/20) to safe, idiomatic Rust with ownership,
borrowing, Result/Option error handling, RAII, and zero-cost abstractions.
"""

from pathlib import Path
from adapters.base_adapter import BaseAdapter, register_adapter
from core.universal_parser import UniversalCodeParser
from core.rule_engine import TransformationRule, Confidence


DOCS_DIR = Path(__file__).resolve().parent / "docs"


class CppToRustAdapter(BaseAdapter):
    """Adapter for C++ → Rust migration."""

    @property
    def name(self) -> str:
        return "C++ → Rust"

    @property
    def source_language(self) -> str:
        return "C++"

    @property
    def target_language(self) -> str:
        return "Rust"

    @property
    def file_extensions(self) -> list[str]:
        return [".cpp", ".hpp", ".cc", ".cxx", ".h"]

    @property
    def target_extension(self) -> str:
        return ".rs"

    def get_parser(self):
        return UniversalCodeParser(language="cpp")

    def get_rules(self) -> list[TransformationRule]:
        """Rules for C++ to Rust transformation."""
        return [
            # 1. std::cout to println!
            TransformationRule(
                name="cout_to_println",
                description="Convert std::cout to Rust println!",
                pattern=r'std::cout\s*<<\s*([^;]+?)\s*<<\s*std::endl;',
                replacement=r'println!("{}", \1);',
                confidence=Confidence.MEDIUM,
            ),
            # 2. std::string to String
            TransformationRule(
                name="string_type_conversion",
                description="Convert std::string to Rust String",
                pattern=r'\bstd::string\b',
                replacement='String',
                confidence=Confidence.HIGH,
            ),
            # 3. std::vector<T> to Vec<T>
            TransformationRule(
                name="vector_to_vec",
                description="Convert std::vector<T> to Vec<T>",
                pattern=r'\bstd::vector<([^>]+)>',
                replacement=r'Vec<\1>',
                confidence=Confidence.HIGH,
            ),
            # 4. bool, int, double basic type aliases
            TransformationRule(
                name="int_to_i32",
                description="Convert int to i32 in signatures",
                pattern=r'\bint\b',
                replacement='i32',
                confidence=Confidence.LOW,
            ),
        ]

    def get_rag_doc_paths(self) -> list[str]:
        if DOCS_DIR.exists():
            return [str(p) for p in DOCS_DIR.glob("*.md")]
        return []

    def get_system_prompt(self) -> str:
        return """You are a systems programming specialist in C++ to Rust migration.
Transform the provided C++ code into idiomatic, safe, memory-safe Rust (.rs).
- Convert classes and structs to Rust `struct` definitions with `impl` blocks.
- Replace manual pointers/allocations with Rust references (`&T`, `&mut T`) or smart pointers (`Box<T>`, `Rc<T>`, `Arc<T>`).
- Replace C++ exceptions or negative error codes with `Result<T, E>` and `Option<T>`.
- Use pattern matching with `match` and `if let`.
- Implement standard Rust traits (`Clone`, `Debug`, `Display`, `Default`, etc.) where appropriate.
- Ensure all code compiles cleanly without `unsafe` blocks unless explicitly requested.
- Output ONLY the complete Rust code inside a ```rust block."""


# Register this adapter
register_adapter("cpp_to_rust", CppToRustAdapter)
