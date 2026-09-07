"""
CodeMigrate AI — Universal Code Parser (Feature 1, 14, 15, 22)

Extracts symbols, classes, functions, imports, raw SQL, and comments across
multiple programming languages (JavaScript, TypeScript, Java, Kotlin, C++,
Rust, Go, PHP, COBOL, Python) to build rich FileAnalysis models for any adapter.
"""

import re
from pathlib import Path
from dataclasses import dataclass, field
from core.ast_parser import FileAnalysis, ImportInfo, FunctionInfo, ClassInfo


class UniversalCodeParser:
    """
    Multi-language symbol and syntax extractor for all CodeMigrate adapters.
    """

    SQL_KEYWORDS = {"SELECT", "INSERT", "UPDATE", "DELETE", "CREATE", "ALTER", "DROP"}

    LANGUAGE_EXT_MAP = {
        ".py": "python",
        ".js": "javascript",
        ".jsx": "javascript",
        ".ts": "typescript",
        ".tsx": "typescript",
        ".java": "java",
        ".kt": "kotlin",
        ".cpp": "cpp",
        ".hpp": "cpp",
        ".cc": "cpp",
        ".h": "cpp",
        ".rs": "rust",
        ".go": "go",
        ".php": "php",
        ".cbl": "cobol",
        ".cob": "cobol",
        ".cpy": "cobol",
        ".css": "css",
    }

    def __init__(self, language: str = "generic"):
        self.language = language

    def parse_file(self, filepath: str) -> FileAnalysis:
        """Parse a source file and extract architectural metadata."""
        ext = Path(filepath).suffix.lower()
        lang = self.language if self.language != "generic" else self.LANGUAGE_EXT_MAP.get(ext, "generic")
        analysis = FileAnalysis(filepath=filepath, language=lang)

        try:
            with open(filepath, "r", encoding="utf-8", errors="replace") as f:
                source = f.read()
        except (IOError, OSError) as e:
            analysis.parse_errors.append(f"Could not read file: {e}")
            return analysis

        lines = source.splitlines()
        analysis.lines_of_code = len(lines)

        # 1. Extract Comments & Docstrings
        analysis.comments = self._extract_comments(lines, lang)
        analysis.docstring = self._extract_header_docstring(lines, lang)

        # 2. Extract Imports / Includes
        analysis.imports = self._extract_imports(lines, lang)

        # 3. Extract Classes / Structs / Interfaces
        analysis.classes = self._extract_classes(lines, lang)

        # 4. Extract Standalone Functions / Methods
        analysis.functions = self._extract_functions(lines, lang)

        # 5. Extract Raw SQL
        analysis.raw_sql_queries = self._extract_sql(source)

        return analysis

    def _extract_comments(self, lines: list[str], lang: str) -> list[str]:
        comments = []
        for line in lines:
            s = line.strip()
            if lang in ("python", "php") and s.startswith("#"):
                comments.append(s)
            elif lang == "cobol" and (len(line) > 6 and line[6] == "*"):
                comments.append(s)
            elif s.startswith("//") or s.startswith("/*") or s.startswith("*"):
                comments.append(s)
        return comments

    def _extract_header_docstring(self, lines: list[str], lang: str) -> str:
        doc_lines = []
        in_block = False
        for line in lines[:30]:
            s = line.strip()
            if not in_block:
                if s.startswith('"""') or s.startswith("'''") or s.startswith("/**") or s.startswith("/*"):
                    in_block = True
                    doc_lines.append(s.lstrip('"\'/*').rstrip('"\'/*'))
                    if (s.endswith('"""') or s.endswith("'''") or s.endswith("*/")) and len(s) > 3:
                        break
            else:
                if s.endswith('"""') or s.endswith("'''") or s.endswith("*/"):
                    doc_lines.append(s.rstrip('"\'/*'))
                    break
                doc_lines.append(s.lstrip('*').strip())
        return "\n".join(doc_lines).strip() or None

    def _extract_imports(self, lines: list[str], lang: str) -> list[ImportInfo]:
        imports = []
        for idx, line in enumerate(lines, start=1):
            s = line.strip()
            if lang in ("javascript", "typescript"):
                m = re.match(r'import\s+(?:\{([^}]+)\}|\*\s+as\s+(\w+)|\w+)\s+from\s+[\'"]([^\'"]+)[\'"]', s)
                if m:
                    module = m.group(3)
                    imports.append(ImportInfo(module=module, names=[m.group(1) or m.group(2) or module], is_from_import=True, line_number=idx))
                elif "require(" in s:
                    m2 = re.search(r'require\([\'"]([^\'"]+)[\'"]\)', s)
                    if m2:
                        imports.append(ImportInfo(module=m2.group(1), names=[m2.group(1)], is_from_import=False, line_number=idx))
            elif lang in ("java", "kotlin"):
                if s.startswith("import "):
                    mod = s.replace("import ", "").rstrip(";").strip()
                    imports.append(ImportInfo(module=mod, names=[mod.split(".")[-1]], is_from_import=False, line_number=idx))
            elif lang == "cpp":
                if s.startswith("#include"):
                    mod = s.replace("#include", "").strip().strip('<">')
                    imports.append(ImportInfo(module=mod, names=[mod], is_from_import=False, line_number=idx))
            elif lang == "go":
                if s.startswith("import ") or (s.startswith('"') and s.endswith('"')):
                    mod = s.replace("import", "").strip().strip('()"')
                    if mod:
                        imports.append(ImportInfo(module=mod, names=[mod.split("/")[-1]], is_from_import=False, line_number=idx))
            elif lang == "php":
                if s.startswith("use ") or s.startswith("require") or s.startswith("include"):
                    mod = re.sub(r'^(use|require_once|require|include_once|include)\s+', '', s).rstrip(';').strip('\'" ')
                    imports.append(ImportInfo(module=mod, names=[mod.split("\\")[-1]], is_from_import=False, line_number=idx))
            elif lang == "cobol":
                if "COPY " in s.upper():
                    mod = s.upper().split("COPY ")[1].split(".")[0].strip()
                    imports.append(ImportInfo(module=mod, names=[mod], is_from_import=False, line_number=idx))
            elif lang == "css":
                if s.startswith("@import"):
                    m = re.search(r'@import\s+(?:url\([\'"]?|[\'"])([^\'")]+)', s)
                    if m:
                        mod = m.group(1)
                        imports.append(ImportInfo(module=mod, names=[mod], is_from_import=False, line_number=idx))
        return imports

    def _extract_classes(self, lines: list[str], lang: str) -> list[ClassInfo]:
        classes = []
        for idx, line in enumerate(lines, start=1):
            s = line.strip()
            # JS/TS/Java/Kotlin/PHP/C++
            m = re.search(r'\b(?:class|interface|struct|type)\s+([A-Za-z0-9_]+)', s)
            if m and not s.startswith(("//", "*", "/*", "#")):
                name = m.group(1)
                bases = []
                if "extends " in s:
                    bases.append(s.split("extends ")[1].split()[0].rstrip("{,"))
                if "implements " in s:
                    bases.extend([b.strip().rstrip("{,") for b in s.split("implements ")[1].split(",")])
                classes.append(ClassInfo(
                    name=name,
                    line_start=idx,
                    line_end=idx,
                    bases=bases,
                    methods=[],
                ))
            elif lang == "css":
                m_css = re.match(r'^\.([A-Za-z0-9_-]+)', s)
                if m_css:
                    classes.append(ClassInfo(
                        name=m_css.group(1),
                        line_start=idx,
                        line_end=idx,
                        bases=[],
                        methods=[],
                    ))
        return classes

    def _extract_functions(self, lines: list[str], lang: str) -> list[FunctionInfo]:
        functions = []
        for idx, line in enumerate(lines, start=1):
            s = line.strip()
            # JS/TS function foo() / const foo = () =>
            # Java/Kotlin/C++: type foo(args) / fun foo(args)
            # Go: func foo(args)
            # PHP: function foo(args)
            func_name = None
            if re.search(r'\bfunction\s+([A-Za-z0-9_]+)\s*\(', s):
                func_name = re.search(r'\bfunction\s+([A-Za-z0-9_]+)\s*\(', s).group(1)
            elif re.search(r'\bfunc\s+(?:\([^)]+\)\s+)?([A-Za-z0-9_]+)\s*\(', s):
                func_name = re.search(r'\bfunc\s+(?:\([^)]+\)\s+)?([A-Za-z0-9_]+)\s*\(', s).group(1)
            elif re.search(r'\bfun\s+([A-Za-z0-9_]+)\s*\(', s):
                func_name = re.search(r'\bfun\s+([A-Za-z0-9_]+)\s*\(', s).group(1)
            elif re.search(r'\bfn\s+([A-Za-z0-9_]+)\s*\(', s):
                func_name = re.search(r'\bfn\s+([A-Za-z0-9_]+)\s*\(', s).group(1)
            elif re.search(r'\b(?:public|private|protected|static|void|int|string|bool)\s+([A-Za-z0-9_]+)\s*\([^)]*\)\s*\{?', s):
                m = re.search(r'\b(?:public|private|protected|static|void|int|string|bool)\s+([A-Za-z0-9_]+)\s*\(', s)
                if m and m.group(1) not in ("if", "for", "while", "switch", "catch"):
                    func_name = m.group(1)
            elif lang == "css":
                m_kf = re.search(r'@(?:keyframes|-webkit-keyframes)\s+([A-Za-z0-9_-]+)', s)
                if m_kf:
                    func_name = f"@keyframes {m_kf.group(1)}"

            if func_name and not s.startswith(("//", "*", "/*", "#")):
                functions.append(FunctionInfo(
                    name=func_name,
                    line_start=idx,
                    line_end=idx,
                    args=[],
                    complexity=1 + s.count("if ") + s.count("for ") + s.count("while "),
                ))
        return functions

    def _extract_sql(self, source: str) -> list[str]:
        queries = []
        for kw in self.SQL_KEYWORDS:
            for match in re.finditer(rf'["\']({kw}\s+[^"\']+)["\']', source, flags=re.IGNORECASE):
                queries.append(match.group(1).strip())
        return queries
