"""
CodeMigrate AI — Python 2 → 3 Adapter Parser

Extended Python AST parser that additionally detects Python 2-specific
constructs that need migration attention.
"""

from core.ast_parser import PythonASTParser, FileAnalysis
import re


class Python2Parser(PythonASTParser):
    """
    Extends the base Python parser with Python 2-specific detection.
    Identifies constructs that need migration (print statements,
    old-style classes, Python 2 builtins, etc.).
    """
    
    # Python 2-specific patterns to flag
    PY2_PATTERNS = [
        (r'\bprint\s+[^(]', "print_statement", "Python 2 print statement"),
        (r'\braw_input\s*\(', "raw_input", "Python 2 raw_input()"),
        (r'\bxrange\s*\(', "xrange", "Python 2 xrange()"),
        (r'\bunicode\s*\(', "unicode", "Python 2 unicode()"),
        (r'\.has_key\s*\(', "has_key", "dict.has_key() — Python 2"),
        (r'\.iteritems\s*\(', "iteritems", "dict.iteritems() — Python 2"),
        (r'\.itervalues\s*\(', "itervalues", "dict.itervalues() — Python 2"),
        (r'\.iterkeys\s*\(', "iterkeys", "dict.iterkeys() — Python 2"),
        (r'\bexcept\s+\w+\s*,', "except_comma", "Old-style except clause"),
        (r'\braise\s+\w+\s*,', "raise_comma", "Old-style raise statement"),
        (r'\bexecfile\s*\(', "execfile", "Python 2 execfile()"),
        (r'\s<>\s', "diamond_operator", "<> operator — Python 2"),
        (r'\bbasestring\b', "basestring", "Python 2 basestring"),
        (r'\blong\b', "long_type", "Python 2 long type"),
    ]
    
    def parse_file(self, filepath: str) -> FileAnalysis:
        """Parse file and additionally detect Python 2 patterns."""
        analysis = super().parse_file(filepath)
        
        try:
            with open(filepath, "r", encoding="utf-8", errors="replace") as f:
                source = f.read()
        except (IOError, OSError):
            return analysis
        
        # Detect Python 2-specific constructs
        py2_findings = self._detect_py2_patterns(source)
        if py2_findings:
            analysis.parse_errors.insert(0, f"Python 2 constructs detected: {len(py2_findings)} patterns found")
        
        return analysis
    
    def _detect_py2_patterns(self, source: str) -> list[dict]:
        """Scan source for Python 2-specific patterns."""
        findings = []
        lines = source.splitlines()
        
        for i, line in enumerate(lines, start=1):
            stripped = line.strip()
            if stripped.startswith("#"):
                continue  # Skip comments
            
            for pattern, name, description in self.PY2_PATTERNS:
                if re.search(pattern, line):
                    findings.append({
                        "pattern": name,
                        "description": description,
                        "line": i,
                        "content": line.strip(),
                    })
        
        return findings
    
    def get_py2_pattern_count(self, source: str) -> dict[str, int]:
        """Count occurrences of each Python 2 pattern in source."""
        counts = {}
        for pattern, name, _ in self.PY2_PATTERNS:
            matches = re.findall(pattern, source)
            if matches:
                counts[name] = len(matches)
        return counts
