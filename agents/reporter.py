"""
CodeMigrate AI — Reporting Agent (Feature 12)

Produces human-readable, explainable migration reports for every
migrated file/module. Reports explain what changed, why, the confidence
level, and what was flagged for attention.
"""

import json
import time
import os
from typing import Optional
from pathlib import Path

from agents.base_agent import BaseAgent, LLMClient
from config import REPORTS_DIR


class ReportingAgent(BaseAgent):
    """
    Compiles per-file migration traces into structured, readable reports.

    Each report includes:
    - Architect's plan for the file (dependency position, flags)
    - Which rules vs AI transforms were applied (Feature 5 tracking)
    - Test/security/performance results
    - Arbiter confidence score (Feature 6)
    - A human-readable summary of what changed and why
    """


    def __init__(self, llm_client: Optional[LLMClient] = None):
        super().__init__("Reporter", llm_client)
        self.reports: list[dict] = []

    async def generate_report(
        self,
        filepath: str,
        original_source: str,
        migrated_source: str,
        plan_entry: dict = None,
        coder_result: dict = None,
        test_report: dict = None,
        critic_result: dict = None,
        knowledge_used: list = None,
    ) -> dict:
        """
        Generate an explainable migration report for a single file.

        Returns a structured report dict.
        """
        await self.start()

        await self.emit("progress", f"Generating migration report for {filepath}...")

        report = {
            "filepath": filepath,
            "timestamp": time.time(),
            "summary": "",
            "plan": plan_entry or {},
            "transformations": self._extract_transform_info(coder_result),
            "test_results": self._extract_test_info(test_report),
            "critic_evaluation": self._extract_critic_info(critic_result),
            "knowledge_applied": knowledge_used or [],
            "diff": self._generate_diff(original_source, migrated_source),
            "confidence_level": "high",
            "flags": [],
            "lines_changed": self._count_changes(original_source, migrated_source),
        }

        # Determine overall confidence
        confidence = self._compute_confidence(coder_result, test_report, critic_result)
        report["confidence_level"] = confidence

        # Generate human-readable summary
        report["summary"] = self._generate_summary(report)

        # Collect flags
        if plan_entry:
            report["flags"].extend(plan_entry.get("flags", []))
        if confidence == "low":
            report["flags"].append("LOW_CONFIDENCE — needs careful human review")

        # Store report
        self.reports.append(report)

        # Save report to disk
        self._save_report(report)

        await self.complete(f"Report generated for {filepath} (confidence: {confidence})")

        return report

    def generate_project_summary(self, all_reports: list[dict] = None) -> dict:
        """Generate a project-wide migration summary from all file reports."""
        reports = all_reports or self.reports

        if not reports:
            return {"summary": "No migration reports generated yet."}

        total_files = len(reports)
        total_lines_changed = sum(r.get("lines_changed", {}).get("total", 0) for r in reports)
        high_confidence = sum(1 for r in reports if r.get("confidence_level") == "high")
        medium_confidence = sum(1 for r in reports if r.get("confidence_level") == "medium")
        low_confidence = sum(1 for r in reports if r.get("confidence_level") == "low")

        all_flags = []
        for r in reports:
            all_flags.extend(r.get("flags", []))

        total_rule_transforms = 0
        total_ai_transforms = 0
        for r in reports:
            ti = r.get("transformations", {})
            total_rule_transforms += ti.get("rule_based_count", 0)
            total_ai_transforms += ti.get("ai_count", 0)

        return {
            "total_files_migrated": total_files,
            "total_lines_changed": total_lines_changed,
            "confidence_distribution": {
                "high": high_confidence,
                "medium": medium_confidence,
                "low": low_confidence,
            },
            "transformations": {
                "rule_based": total_rule_transforms,
                "ai_based": total_ai_transforms,
                "total": total_rule_transforms + total_ai_transforms,
            },
            "flags": list(set(all_flags)),
            "files_needing_review": [
                r["filepath"] for r in reports
                if r.get("confidence_level") in ("low", "medium")
            ],
        }

    # ── Internal Methods ─────────────────────────────────────────────────

    def _extract_transform_info(self, coder_result: dict) -> dict:
        """Extract transformation details from the Coder result."""
        if not coder_result:
            return {}

        rule_result = coder_result.get("rule_result")
        candidates = coder_result.get("candidates", [])

        info = {
            "rule_based_count": 0,
            "rule_transforms": [],
            "ai_count": 0,
            "method": "unknown",
            "model_used": None,
            "doc_updated": coder_result.get("documentation_updated", False),
        }

        if rule_result:
            info["rule_based_count"] = rule_result.num_rule_transforms
            info["rule_transforms"] = [t.to_dict() for t in rule_result.transformations[:20]]

        if candidates:
            selected = candidates[coder_result.get("selected", 0)]
            info["method"] = selected.get("method", "unknown")
            info["model_used"] = selected.get("model_used")
            if info["method"] in ("llm", "hybrid"):
                info["ai_count"] = 1

        return info

    def _extract_test_info(self, test_report) -> dict:
        """Extract test results from the Tester report."""
        if not test_report:
            return {}

        if hasattr(test_report, "to_dict"):
            return test_report.to_dict()
        elif isinstance(test_report, dict):
            return test_report
        return {}

    def _extract_critic_info(self, critic_result: dict) -> dict:
        """Extract critic evaluation details."""
        if not critic_result:
            return {}
        return {
            "confidence": critic_result.get("confidence", 0),
            "reasoning": critic_result.get("reasoning", ""),
            "needs_human_review": critic_result.get("needs_human_review", False),
        }

    def _compute_confidence(self, coder_result, test_report, critic_result) -> str:
        """Compute overall confidence level for the migration."""
        score = 0.7  # Default medium

        # Coder confidence
        if coder_result and coder_result.get("candidates"):
            selected = coder_result["candidates"][coder_result.get("selected", 0)]
            conf_map = {"high": 0.3, "medium": 0.15, "low": 0.0}
            score += conf_map.get(selected.get("confidence", "medium"), 0.15)

        # Test results
        if test_report:
            all_passed = test_report.all_passed if hasattr(test_report, "all_passed") else test_report.get("all_passed", True)
            if all_passed:
                score += 0.2
            else:
                score -= 0.3

        # Critic confidence
        if critic_result:
            critic_conf = critic_result.get("confidence", 0.5)
            score += (critic_conf - 0.5) * 0.4

        if score >= 0.8:
            return "high"
        elif score >= 0.5:
            return "medium"
        else:
            return "low"

    def _generate_diff(self, old: str, new: str) -> list[dict]:
        """Generate a line-by-line diff between old and new code."""
        old_lines = old.splitlines()
        new_lines = new.splitlines()
        diff = []

        max_lines = max(len(old_lines), len(new_lines))
        for i in range(max_lines):
            old_line = old_lines[i] if i < len(old_lines) else None
            new_line = new_lines[i] if i < len(new_lines) else None

            if old_line == new_line:
                diff.append({"type": "unchanged", "line": i + 1, "content": old_line})
            elif old_line is None:
                diff.append({"type": "added", "line": i + 1, "content": new_line})
            elif new_line is None:
                diff.append({"type": "removed", "line": i + 1, "content": old_line})
            else:
                diff.append({"type": "modified", "line": i + 1, "old": old_line, "new": new_line})

        return diff

    def _count_changes(self, old: str, new: str) -> dict:
        """Count the number of line changes."""
        diff = self._generate_diff(old, new)
        return {
            "total": sum(1 for d in diff if d["type"] != "unchanged"),
            "added": sum(1 for d in diff if d["type"] == "added"),
            "removed": sum(1 for d in diff if d["type"] == "removed"),
            "modified": sum(1 for d in diff if d["type"] == "modified"),
            "unchanged": sum(1 for d in diff if d["type"] == "unchanged"),
        }

    def _generate_summary(self, report: dict) -> str:
        """Generate a human-readable summary of the migration."""
        filepath = report.get("filepath", "unknown")
        filename = Path(filepath).name

        parts = [f"Migrated `{filename}`: "]

        transforms = report.get("transformations", {})
        rule_count = transforms.get("rule_based_count", 0)
        ai_count = transforms.get("ai_count", 0)

        if rule_count > 0:
            parts.append(f"{rule_count} transforms via rule engine (high confidence)")
        if ai_count > 0:
            method = transforms.get("method", "AI")
            model = transforms.get("model_used", "")
            parts.append(f"; {ai_count} section(s) rewritten by {method}")
            if model:
                parts.append(f" [{model}]")

        # Test results
        test_info = report.get("test_results", {})
        if test_info:
            passed = test_info.get("all_passed", True)
            parts.append(f"; tests {'✓ passed' if passed else '✗ failed'}")

        # Security
        sec = test_info.get("security", {})
        if sec:
            total_findings = sec.get("summary", {}).get("total", 0)
            parts.append(f"; {total_findings} security finding(s)")

        parts.append(f" — confidence: {report.get('confidence_level', 'unknown')}")

        return "".join(parts)

    def _save_report(self, report: dict):
        """Save a report to the reports directory."""
        REPORTS_DIR.mkdir(parents=True, exist_ok=True)

        filename = Path(report["filepath"]).stem
        report_path = REPORTS_DIR / f"{filename}_migration_report.json"

        # Make the report JSON-serializable
        serializable = json.loads(json.dumps(report, default=str))

        with open(report_path, "w", encoding="utf-8") as f:
            json.dump(serializable, f, indent=2)


# Alias for backward compatibility
ReporterAgent = ReportingAgent
