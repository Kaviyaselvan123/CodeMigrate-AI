"""
CodeMigrate AI — Test Generator Agent (Feature 3)

Automatically generates test suites for legacy code that has little
or no existing test coverage. These tests become the baseline for
differential testing (Feature 2).
"""

from typing import Optional

from agents.base_agent import BaseAgent, LLMClient


class TestGeneratorAgent(BaseAgent):
    """
    Generates unit tests for legacy code before migration begins.

    Analyzes functions/methods, infers expected behavior from code logic,
    docstrings, and usage patterns, then produces test suites that serve
    as the behavioral baseline for differential testing (Feature 2).
    """
    __test__ = False  # Prevent pytest from treating this agent class as a test suite

    def __init__(self, llm_client: Optional[LLMClient] = None):
        super().__init__("TestGenerator", llm_client)

    async def generate_tests(
        self,
        source: str,
        filepath: str = "",
        context: dict = None,
    ) -> dict:
        """
        Generate a test suite for the given legacy source code.

        Returns:
            dict with:
            - test_source: generated test code
            - test_count: estimated number of test cases
            - coverage_areas: what the tests cover
        """
        await self.start()
        context = context or {}

        await self.emit("progress", f"Analyzing {filepath or 'source'} for test generation...")

        # Build prompt with context
        prompt = self._build_prompt(source, filepath, context)

        await self.emit("progress", "Generating test suite via LLM...")

        test_source = self.call_llm(
            prompt=prompt,
            system_prompt=self._get_system_prompt(),
        )

        # Extract code from potential markdown blocks
        test_source = self._extract_code(test_source)

        # Count approximate test methods
        test_count = test_source.count("def test_")

        await self.emit("progress", f"Generated {test_count} test cases")

        await self.complete(f"Generated {test_count} tests for {filepath or 'source'}")

        return {
            "test_source": test_source,
            "test_count": test_count,
            "filepath": filepath,
            "coverage_areas": self._identify_coverage(source),
        }

    def _build_prompt(self, source: str, filepath: str, context: dict) -> str:
        """Build the test generation prompt."""
        parts = []

        module_name = ""
        if filepath:
            from pathlib import Path
            module_name = Path(filepath).stem

        parts.append("Generate a comprehensive Python unittest test suite for the following code.")
        parts.append("The tests should:")
        parts.append("1. Test all public functions and methods")
        parts.append("2. Include normal cases, edge cases, and error handling")
        parts.append("3. Test input/output pairs based on inferred behavior")
        parts.append("4. Be runnable with `python -m pytest`")
        parts.append("5. Import the code under test using both the module name or import directly, e.g.:")
        if module_name:
            parts.append(f"   `try:\n       from {module_name} import *\n   except ImportError:\n       from module_under_test import *`")
        else:
            parts.append("   `from module_under_test import *`")
        parts.append("")

        if filepath:
            parts.append(f"Source file: `{filepath}`")

        # Add function/class docs from mined context
        if context.get("function_docs"):
            parts.append("\n## Known function documentation:")
            for name, doc in context["function_docs"].items():
                parts.append(f"- `{name}`: {doc}")

        parts.append(f"\n```python\n{source}\n```")
        parts.append("\nOutput ONLY the test code inside a ```python block. Include all necessary imports.")

        return "\n".join(parts)

    def _get_system_prompt(self) -> str:
        return """You are an expert test engineer. Generate comprehensive Python unittest
test suites that thoroughly validate code behavior. Focus on:
- Functional correctness (input → expected output)
- Edge cases and boundary conditions
- Error handling and exception paths
- Side effects (print output, file writes, state changes)

Use unittest.TestCase. Include setUp/tearDown where appropriate.
Output ONLY valid Python test code inside a ```python block."""

    def _identify_coverage(self, source: str) -> list[str]:
        """Identify what areas the tests should cover."""
        areas = []
        lines = source.splitlines()

        for line in lines:
            stripped = line.strip()
            if stripped.startswith("def ") and not stripped.startswith("def _"):
                func_name = stripped.split("(")[0].replace("def ", "")
                areas.append(f"function: {func_name}")
            elif stripped.startswith("class "):
                class_name = stripped.split("(")[0].split(":")[0].replace("class ", "")
                areas.append(f"class: {class_name}")

        return areas

    def _extract_code(self, text: str) -> str:
        """Extract code from markdown code blocks."""
        import re
        match = re.search(r'```(?:[\w+-]+)?\s*\n([\s\S]*?)```', text)
        if match:
            return match.group(1).strip()
        return text.strip()
