"""
CodeMigrate AI — Coder Agent (Features 4, 5, 19, 20)

The central code rewriting engine. Responsibilities:
- F5: Hybrid rule+AI — runs rule engine first, routes remainder to LLM
- F4: RAG retrieval — queries migration docs before generating
- F19: Auto-generates updated docstrings/comments
- F20: Multi-LLM routing — picks fast vs strong model by complexity
"""

import json
from pathlib import Path
from typing import Optional

from agents.base_agent import BaseAgent, LLMClient
from core.rule_engine import RuleEngine, TransformationResult, Confidence
from core.rag_pipeline import RAGPipeline
from config import config


class CoderAgent(BaseAgent):
    """
    The Coder agent rewrites legacy code to modern equivalents.

    Two-tier approach (Feature 5):
    1. Rule engine applies deterministic, high-confidence transforms first
    2. LLM handles the complex/ambiguous remainder

    Grounded by RAG-retrieved migration docs (Feature 4) and
    uses multi-LLM routing for cost optimization (Feature 20).
    """

    def __init__(self, llm_client: Optional[LLMClient] = None):
        super().__init__("Coder", llm_client)
        self.rule_engine: Optional[RuleEngine] = None
        self.rag_pipeline: Optional[RAGPipeline] = None

    def set_rule_engine(self, engine: RuleEngine):
        """Set the rule engine (loaded from the adapter)."""
        self.rule_engine = engine

    def set_rag_pipeline(self, pipeline: RAGPipeline):
        """Set the RAG pipeline for documentation-grounded generation."""
        self.rag_pipeline = pipeline

    async def rewrite(
        self,
        source: str,
        filepath: str = "",
        system_prompt: str = "",
        context: dict = None,
        num_candidates: int = 1,
    ) -> dict:
        """
        Rewrite legacy source code to modern equivalent.

        Returns a dict with:
        - rule_result: TransformationResult from rule engine
        - candidates: list of candidate rewrites (each with source + metadata)
        - selected: index of the best candidate (0 if only one)
        - documentation_updated: bool
        """
        await self.start()
        context = context or {}

        # ── Step 1: Rule Engine (Feature 5) ──────────────────────────────
        await self.emit("progress", f"Applying rule-based transformations to {filepath or 'source'}...")

        rule_result = None
        current_source = source

        if self.rule_engine:
            rule_result = self.rule_engine.apply_all(source)
            current_source = rule_result.transformed_source
            num_rule_transforms = rule_result.num_rule_transforms

            await self.emit("progress",
                f"Rule engine applied {num_rule_transforms} transformations "
                f"({rule_result.num_ai_needed} regions still need AI)"
            )

            # Cross-language or cross-framework migrations (Java->Kotlin, C++->Rust, JS->TS, React, etc.)
            # ALWAYS require LLM code synthesis to produce valid target language semantics.
            sp_lower = (system_prompt or "").lower()
            ext = Path(filepath).suffix.lower() if filepath else ""
            is_cross_lang = (
                any(k in sp_lower for k in ["kotlin", "rust", "typescript", "golang", "go (.go)", "react", "php", "cobol", "java to", "cpp to", "js to", "python to"])
                or ext in (".java", ".cpp", ".c", ".php", ".cbl", ".cob", ".html")
                or (ext == ".js" and "typescript" in sp_lower)
            )

            if not is_cross_lang and rule_result.num_rule_transforms > 0 and rule_result.fully_transformed:
                await self.emit("progress", "All code handled by rule engine — no LLM needed")
                candidates = [{
                    "source": current_source,
                    "method": "rule_engine",
                    "confidence": "high",
                    "model_used": None,
                }]
                await self.complete(f"Rule engine handled all transforms ({num_rule_transforms} applied)")
                return {
                    "rule_result": rule_result,
                    "candidates": candidates,
                    "selected": 0,
                    "documentation_updated": False,
                }

        # ── Step 2: RAG Retrieval (Feature 4) ────────────────────────────
        rag_context = ""
        if self.rag_pipeline:
            await self.emit("progress", "Retrieving migration documentation (RAG)...")
            rag_context = self.rag_pipeline.get_context_for_code(current_source)
            if rag_context:
                await self.emit("progress", "Found relevant migration docs — grounding generation")

        # ── Step 3: Complexity Scoring & Model Routing (Feature 20) ──────
        complexity = self._score_complexity(current_source)
        model = self._select_model(complexity)

        await self.emit("progress",
            f"Code complexity: {complexity:.2f} — using {'strong' if model == config.llm.strong_model else 'fast'} model"
        )

        # ── Step 4: LLM-Based Rewriting ──────────────────────────────────
        candidates = []

        for i in range(num_candidates):
            await self.emit("progress",
                f"Generating candidate {i+1}/{num_candidates}..."
            )

            prompt = self._build_rewrite_prompt(
                source=current_source,
                original_source=source,
                filepath=filepath,
                rag_context=rag_context,
                mined_context=context,
                candidate_index=i,
                system_prompt=system_prompt,
            )

            full_system_prompt = system_prompt or "You are a code migration expert."

            rewritten = self.call_llm(
                prompt=prompt,
                system_prompt=full_system_prompt,
                model=model,
            )

            # Extract code from markdown blocks if present
            rewritten = self._extract_code(rewritten)
            if not rewritten:
                rewritten = current_source

            candidates.append({
                "source": rewritten,
                "method": "hybrid" if rule_result and rule_result.num_rule_transforms > 0 else "llm",
                "confidence": "high" if complexity < 0.3 else "medium" if complexity < 0.7 else "low",
                "model_used": model,
                "complexity_score": complexity,
            })

        # ── Step 5: Documentation Update (Feature 19) ────────────────────
        doc_updated = False
        if candidates:
            best = candidates[0]["source"]
            updated = self._update_documentation(best, model, filepath)
            if updated and updated != best and not updated.startswith("[LLM Error"):
                candidates[0]["source"] = updated
                doc_updated = True
                await self.emit("progress", "Updated docstrings and comments for migrated code")

        await self.complete(
            f"Generated {len(candidates)} candidate(s) "
            f"(rule: {rule_result.num_rule_transforms if rule_result else 0}, "
            f"AI: {len(candidates)}, model: {model})"
        )

        return {
            "rule_result": rule_result,
            "candidates": candidates,
            "selected": 0,
            "documentation_updated": doc_updated,
        }

    # ── Complexity Scoring (Feature 20) ──────────────────────────────────

    def _score_complexity(self, source: str) -> float:
        """
        Score code complexity on a 0-1 scale for model routing.
        Higher = more complex = needs stronger model.
        """
        lines = source.splitlines()
        num_lines = len(lines)

        if num_lines == 0:
            return 0.0

        score = 0.0

        # Line count factor
        if num_lines > 200:
            score += 0.3
        elif num_lines > 50:
            score += 0.2
        elif num_lines > 20:
            score += 0.1

        # Indentation depth (proxy for nesting)
        max_indent = 0
        for line in lines:
            stripped = line.lstrip()
            if stripped:
                indent = len(line) - len(stripped)
                max_indent = max(max_indent, indent)
        if max_indent > 12:
            score += 0.2
        elif max_indent > 8:
            score += 0.1

        # Class/function count
        class_count = sum(1 for l in lines if l.strip().startswith(("class ", "function ", "const ", "let ")))
        func_count = sum(1 for l in lines if l.strip().startswith(("def ", "function ")))
        if class_count > 3 or func_count > 10:
            score += 0.2

        # Complex patterns
        complex_patterns = [
            "threading", "multiprocessing", "asyncio", "metaclass",
            "__getattr__", "__setattr__", "descriptor", "decorator",
            "contextmanager", "generator", "yield", "async def",
            "prototype", "jquery", "ajax", "callback", "promise", "state",
        ]
        source_lower = source.lower()
        pattern_hits = sum(1 for p in complex_patterns if p in source_lower)
        score += min(pattern_hits * 0.1, 0.3)

        return min(score, 1.0)

    def _select_model(self, complexity: float) -> str:
        """Select LLM model tier based on complexity score (Feature 20)."""
        if complexity >= config.llm.complexity_threshold_high:
            return config.llm.strong_model
        elif complexity <= config.llm.complexity_threshold_low:
            return config.llm.fast_model
        else:
            return config.llm.strong_model  # Default to strong for medium

    # ── Prompt Construction ──────────────────────────────────────────────

    def _build_rewrite_prompt(
        self,
        source: str,
        original_source: str,
        filepath: str,
        rag_context: str,
        mined_context: dict,
        candidate_index: int,
        system_prompt: str = "",
    ) -> str:
        """Build the full prompt for LLM code rewriting."""
        parts = []

        # RAG context (Feature 4)
        if rag_context:
            parts.append(rag_context)
            parts.append("---")

        # Mined context (Feature 22)
        if mined_context:
            if mined_context.get("module_docstring"):
                parts.append(f"## Module Purpose\n{mined_context['module_docstring']}")
            if mined_context.get("comments"):
                parts.append(f"## Key Comments\n" + "\n".join(mined_context["comments"][:10]))
            parts.append("---")

        # Universal Cross-File Semantic Constraints (Project Topology Awareness)
        constraints = mined_context.get("semantic_constraints") if mined_context else None
        if constraints:
            req_exports = constraints.get("required_exports", [])
            req_endpoints = constraints.get("required_endpoints", [])
            consumed_endpoints = constraints.get("consumed_endpoints", [])
            published_events = constraints.get("published_events", [])
            consumed_events = constraints.get("consumed_events", [])
            database_tables = constraints.get("database_tables", [])
            configs_used = constraints.get("configs_used", [])

            if req_exports or req_endpoints or consumed_endpoints or published_events or consumed_events or database_tables or configs_used:
                parts.append("## 🔗 Cross-File Semantic Contracts & Project Linkages (MUST PRESERVE):")
                if req_exports:
                    parts.append("### Required Exports (Imported by other files in the project):")
                    for exp in req_exports:
                        callers = ", ".join(exp.get("imported_by", [])[:3])
                        parts.append(f"- `{exp['name']}` ({exp.get('type', 'symbol')}) [Needed by: {callers}]")
                if req_endpoints:
                    parts.append("### Defined API Endpoints (Consumed by frontend/clients):")
                    for ep in req_endpoints:
                        callers = ", ".join(ep.get("callers", [])[:3])
                        parts.append(f"- `{ep['method']} {ep['path']}` (Handler: `{ep.get('handler', '')}`) [Called by: {callers}]")
                if consumed_endpoints:
                    parts.append("### Consumed API Endpoints (Backend routes called by this file):")
                    for ep in consumed_endpoints:
                        parts.append(f"- `{ep['method']} {ep['path']}` [Defined in: {ep.get('defined_in', '')}]")
                if published_events or consumed_events:
                    parts.append("### Message Queue / Event Channels:")
                    for pub in published_events:
                        parts.append(f"- Produces Event Topic: `{pub['topic']}` ({pub.get('type', 'queue')})")
                    for con in consumed_events:
                        parts.append(f"- Listens on Event Topic: `{con['topic']}` ({con.get('type', 'queue')})")
                if database_tables:
                    parts.append("### Database & Data Persistence Bindings:")
                    for db in database_tables:
                        role = "Defines Entity" if db.get("is_definition") else "Queries Table"
                        parts.append(f"- {role}: `{db['table']}`")
                if configs_used:
                    parts.append(f"### Shared Config & Env Keys: {', '.join([f'`{k}`' for k in configs_used[:5]])}")
                parts.append("---")

        # Determine language block tags
        source_lang, target_lang = self._detect_language(filepath, system_prompt)

        # Main instruction
        if "react" in (system_prompt or "").lower():
            parts.append("## Task: Convert the following JavaScript / jQuery code into a complete, modern React Functional Component (JSX).")
            parts.append("- Refactor procedural / DOM-based logic into React state (`useState`, `useEffect`) and declarative JSX.")
            parts.append("- Include standard React imports (`import React, { useState, useEffect } from 'react';`).")
            parts.append("- Return the complete React component ready for rendering, with `export default`.")
        else:
            parts.append(f"## Task: Migrate the following {source_lang.title()} code to the target modern language ({target_lang.title()})\n")

        if filepath:
            parts.append(f"File: `{filepath}`\n")

        # If rule engine already handled some transforms, show what was done
        if source != original_source:
            parts.append("The following code has already been partially transformed by the rule engine.")
            parts.append("Complete the remaining migration for any legacy patterns the rules didn't handle.\n")

        parts.append(f"```{source_lang}")
        parts.append(source)
        parts.append("```")

        if "react" in (system_prompt or "").lower():
            parts.append("\nOutput ONLY the complete React JSX component code inside a ```jsx block. No conversational text or markdown outside the code block.")
        else:
            parts.append(f"\nOutput ONLY the fully migrated target code. Preserve all business logic and functionality. Return the complete updated code inside a ```{target_lang} block with no markdown outside the code block.")

        # Vary prompt slightly for multiple candidates
        if candidate_index > 0:
            parts.append(f"\n(Attempt {candidate_index + 1}: Try an alternative approach if possible)")

        return "\n".join(parts)

    def _detect_language(self, filepath: str, system_prompt: str) -> tuple[str, str]:
        """
        Detect source language and target language block tags.
        Returns (source_lang_tag, target_lang_tag)
        """
        ext = Path(filepath).suffix.lower() if filepath else ""
        sp_lower = (system_prompt or "").lower()

        # Target language tag
        if "kotlin" in sp_lower or ".kt" in sp_lower:
            target_lang = "kotlin"
        elif "rust" in sp_lower or ".rs" in sp_lower:
            target_lang = "rust"
        elif "typescript" in sp_lower or ".ts" in sp_lower:
            target_lang = "typescript"
        elif "react" in sp_lower or "jsx" in sp_lower:
            target_lang = "jsx"
        elif "golang" in sp_lower or "go (.go)" in sp_lower:
            target_lang = "go"
        elif "python" in sp_lower or ".py" in sp_lower:
            target_lang = "python"
        elif "java" in sp_lower:
            target_lang = "java"
        else:
            target_lang = "text"

        # Source language tag
        if ext == ".java":
            source_lang = "java"
        elif ext in (".cpp", ".cxx", ".cc", ".c", ".h", ".hpp"):
            source_lang = "cpp"
        elif ext in (".js", ".jsx"):
            source_lang = "javascript"
        elif ext in (".ts", ".tsx"):
            source_lang = "typescript"
        elif ext in (".php", ".phtml"):
            source_lang = "php"
        elif ext in (".cbl", ".cob", ".cobol", ".cpy"):
            source_lang = "cobol"
        elif ext in (".py",):
            source_lang = "python"
        elif ext in (".html", ".htm"):
            source_lang = "html"
        else:
            source_lang = target_lang

        return source_lang, target_lang

    # ── Documentation Update (Feature 19) ────────────────────────────────

    def _update_documentation(self, source: str, model: str, filepath: str = "") -> str:
        """Update docstrings and comments in migrated code (Feature 19)."""
        _, target_lang = self._detect_language(filepath, "")
        lang = target_lang if target_lang != "text" else "python"

        prompt = f"""Update the docstrings and inline comments in the following migrated code
to accurately reflect the modern syntax. Remove references to deprecated APIs or legacy patterns. Keep the code functionality exactly the same —
only update documentation strings and comments.

```{lang}
{source}
```

Output ONLY the code with updated documentation inside a ```{lang} block. No explanations."""

        result = self.call_llm(
            prompt=prompt,
            system_prompt="You are a technical documentation specialist. Update code documentation only.",
            model=config.llm.fast_model,  # Fast model is enough for docs
        )

        return self._extract_code(result)

    # ── Utility ──────────────────────────────────────────────────────────

    def _extract_code(self, text: str) -> str:
        """Extract code from potential markdown code blocks."""
        import re
        if text.strip().startswith("[LLM Error"):
            return ""
        # Try to extract from ```[lang] ... ``` blocks
        match = re.search(r'```(?:[\w+-]+)?\s*\n([\s\S]*?)```', text)
        if match:
            return match.group(1).strip()
        # If no code blocks, return as-is (might already be plain code)
        return text.strip()
