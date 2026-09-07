"""
CodeMigrate AI — jQuery → React Adapter Parser (Stub)

Placeholder parser for JavaScript/jQuery files.
Demonstrates the plugin architecture extensibility (Feature 15).
"""

from core.ast_parser import FileAnalysis
from dataclasses import field
import re


class JQueryParser:
    """
    Basic JavaScript parser that identifies jQuery patterns.
    In a full implementation, this would use a proper JS AST parser
    (e.g., esprima via subprocess or a Python JS parser).
    """
    
    JQUERY_PATTERNS = [
        (r'\$\s*\(', "jquery_selector", "jQuery selector $()"),
        (r'\.click\s*\(', "click_handler", "jQuery .click() event handler"),
        (r'\.on\s*\(', "on_handler", "jQuery .on() event handler"),
        (r'\.ajax\s*\(', "ajax_call", "jQuery $.ajax() call"),
        (r'\.append\s*\(', "dom_append", "jQuery .append() DOM manipulation"),
        (r'\.html\s*\(', "dom_html", "jQuery .html() DOM manipulation"),
        (r'\.css\s*\(', "css_manipulation", "jQuery .css() style manipulation"),
        (r'\.animate\s*\(', "animation", "jQuery .animate()"),
        (r'\.ready\s*\(', "document_ready", "jQuery document ready"),
    ]
    
    def parse_file(self, filepath: str) -> FileAnalysis:
        """Parse a JavaScript/jQuery file."""
        analysis = FileAnalysis(filepath=filepath, language="javascript")
        
        try:
            with open(filepath, "r", encoding="utf-8", errors="replace") as f:
                source = f.read()
        except (IOError, OSError) as e:
            analysis.parse_errors.append(f"Could not read file: {e}")
            return analysis
        
        analysis.lines_of_code = len(source.splitlines())
        
        # Detect jQuery patterns
        patterns_found = []
        for pattern, name, desc in self.JQUERY_PATTERNS:
            if re.search(pattern, source):
                patterns_found.append(name)
        
        if patterns_found:
            analysis.parse_errors.insert(0, f"jQuery patterns detected: {', '.join(patterns_found)}")
        
        return analysis
