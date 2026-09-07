"""
CodeMigrate AI — Adapters Package (Feature 15)

Imports and registers all available language & framework migration adapters.
"""

from adapters.base_adapter import BaseAdapter, register_adapter, get_adapter, list_adapters

# Auto-register all adapters
import adapters.python2to3.rules
import adapters.jquery_to_react.rules
import adapters.js_to_ts.rules
import adapters.java_to_kotlin.rules
import adapters.cpp_to_rust.rules
import adapters.python_to_go.rules
import adapters.php_to_python.rules
import adapters.cobol_to_java.rules
import adapters.css_to_modern.rules

__all__ = [
    "BaseAdapter",
    "register_adapter",
    "get_adapter",
    "list_adapters",
]
