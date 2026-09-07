"""
CodeMigrate AI — jQuery → React Adapter (Feature 15 — Stub)

Demonstrates plugin extensibility: a stub adapter for jQuery → React migration.
Shows that adding a new migration path is a scoped, modular task.
"""

from pathlib import Path

from adapters.base_adapter import BaseAdapter, register_adapter
from adapters.jquery_to_react.parser import JQueryParser
from core.rule_engine import TransformationRule, Confidence


class JQueryToReactAdapter(BaseAdapter):
    """Stub adapter for jQuery → React migration (demonstrates extensibility)."""
    
    @property
    def name(self) -> str:
        return "jQuery → React"
    
    @property
    def source_language(self) -> str:
        return "jQuery/JavaScript"
    
    @property
    def target_language(self) -> str:
        return "React/JSX"
    
    @property
    def file_extensions(self) -> list[str]:
        return [".js", ".html"]

    @property
    def target_extension(self) -> str:
        return ".jsx"
    
    def get_parser(self):
        return JQueryParser()
    
    def get_rules(self) -> list[TransformationRule]:
        """Basic jQuery → React transformation rules."""
        return [
            TransformationRule(
                name="document_ready_to_useEffect",
                description="Convert $(document).ready() to React useEffect",
                pattern=r'\$\(document\)\.ready\(function\s*\(\)\s*\{',
                replacement='useEffect(() => {',
                confidence=Confidence.MEDIUM,
            ),
            TransformationRule(
                name="jquery_selector_comment",
                description="Flag jQuery selectors for manual React conversion",
                pattern=r'\$\(["\']([^"\']+)["\']\)',
                replacement=r'/* TODO: Convert jQuery selector $("\1") to React ref/state */ document.querySelector("\1")',
                confidence=Confidence.LOW,
            ),
        ]
    
    def get_rag_doc_paths(self) -> list[str]:
        return []  # No docs yet — stub adapter
    
    def get_system_prompt(self) -> str:
        return """You are an expert frontend software engineer specializing in JavaScript / jQuery to React migration.
Your task is to transform legacy JavaScript and jQuery code into modern React functional components with JSX and React Hooks (useState, useEffect, useCallback, etc.).
- Refactor DOM manipulation into React state and declarative JSX.
- Preserve all variables, functions, and logic as state, helper functions, or component props.
- Return the full React functional component code including standard imports (e.g. `import React, { useState, useEffect } from 'react';`) and export default statement.
- Ensure the output is valid React JSX code ready for production."""


# Register this adapter
register_adapter("jquery_to_react", JQueryToReactAdapter)
