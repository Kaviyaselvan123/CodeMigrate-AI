"""
CodeMigrate AI — Critic/Arbiter Agent (Feature 6)

When the Coder produces multiple candidate rewrites for ambiguous code,
this agent evaluates each candidate and selects the best one — or
escalates to human review if no candidate scores confidently.
"""

import json
from typing import Optional

from agents.base_agent import BaseAgent, LLMClient
from config import config


class CriticAgent(BaseAgent):
    """
    Evaluates multiple candidate rewrites and selects the best one.

    Scoring criteria:
    - Test results (does it pass differential/unit tests?)
    - Code style consistency
    - Static analysis signals (security, complexity)
    - Confidence from the Coder agent
    """

    def __init__(self, llm_client: Optional[LLMClient] = None):
        super().__init__("Critic", llm_client)

    async def evaluate(
        self,
        original_source: str,
        candidates: list[dict],
        test_results: list[dict] = None,
        security_results: list[dict] = None,
    ) -> dict:
        """
        Evaluate candidate rewrites and select the best one.

        Args:
            original_source: The original legacy code
            candidates: List of candidate dicts from the Coder agent
            test_results: Optional test results per candidate
            security_results: Optional security scan results per candidate

        Returns:
            dict with:
            - selected_index: index of the best candidate
            - scores: per-candidate scores
            - reasoning: why the selected candidate was chosen
            - confidence: overall confidence in the selection
            - needs_human_review: whether to escalate
        """
        await self.start()

        if len(candidates) <= 1:
            # Single candidate — score it but don't arbitrate
            score = self._score_candidate(
                candidates[0] if candidates else {},
                test_results[0] if test_results else None,
                security_results[0] if security_results else None,
            )
            await self.complete("Single candidate — no arbitration needed")
            return {
                "selected_index": 0,
                "scores": [score],
                "reasoning": "Single candidate provided — accepted.",
                "confidence": score["total"],
                "needs_human_review": score["total"] < 0.5,
            }

        await self.emit("progress", f"Evaluating {len(candidates)} candidates...")

        # Score each candidate
        scores = []
        for i, candidate in enumerate(candidates):
            test_res = test_results[i] if test_results and i < len(test_results) else None
            sec_res = security_results[i] if security_results and i < len(security_results) else None
            score = self._score_candidate(candidate, test_res, sec_res)
            scores.append(score)
            await self.emit("progress",
                f"Candidate {i+1} score: {score['total']:.2f}"
            )

        # Select the best
        best_idx = max(range(len(scores)), key=lambda i: scores[i]["total"])
        best_score = scores[best_idx]["total"]

        # LLM-based comparison for close scores
        reasoning = ""
        if len(candidates) > 1:
            score_diff = max(s["total"] for s in scores) - min(s["total"] for s in scores)
            if score_diff < 0.2:
                await self.emit("progress", "Scores are close — asking LLM to arbitrate...")
                llm_result = self._llm_arbitrate(original_source, candidates)
                reasoning = llm_result.get("reasoning", "")
                llm_pick = llm_result.get("selected_candidate", best_idx)
                if isinstance(llm_pick, int) and 0 <= llm_pick < len(candidates):
                    best_idx = llm_pick
            else:
                reasoning = f"Candidate {best_idx + 1} scored highest ({best_score:.2f}) with clear margin."

        # Determine if human review is needed
        needs_review = best_score < 0.5

        await self.complete(
            f"Selected candidate {best_idx + 1}/{len(candidates)} "
            f"(confidence: {best_score:.2f}, review: {'yes' if needs_review else 'no'})"
        )

        return {
            "selected_index": best_idx,
            "scores": scores,
            "reasoning": reasoning,
            "confidence": best_score,
            "needs_human_review": needs_review,
        }

    def _score_candidate(
        self,
        candidate: dict,
        test_result: dict = None,
        security_result: dict = None,
    ) -> dict:
        """
        Score a single candidate on multiple dimensions.
        Returns a dict with individual scores and a total.
        """
        scores = {}

        # Confidence from the Coder
        confidence_map = {"high": 1.0, "medium": 0.7, "low": 0.4}
        scores["coder_confidence"] = confidence_map.get(
            candidate.get("confidence", "medium"), 0.5
        )

        # Test results
        if test_result:
            scores["tests"] = 1.0 if test_result.get("passed", False) else 0.0
        else:
            scores["tests"] = 0.7  # No tests = assume okay but uncertain

        # Security results
        if security_result:
            scores["security"] = 1.0 if security_result.get("passed", True) else 0.3
        else:
            scores["security"] = 0.8

        # Code quality heuristics
        source = candidate.get("source", "")
        scores["code_quality"] = self._score_code_quality(source)

        # Method score (rule engine > hybrid > pure LLM)
        method_scores = {"rule_engine": 1.0, "hybrid": 0.85, "llm": 0.7}
        scores["method"] = method_scores.get(candidate.get("method", "llm"), 0.7)

        # Weighted total
        weights = {
            "tests": 0.30,
            "security": 0.20,
            "coder_confidence": 0.20,
            "code_quality": 0.15,
            "method": 0.15,
        }

        total = sum(scores.get(k, 0) * w for k, w in weights.items())
        scores["total"] = round(total, 3)

        return scores

    def _score_code_quality(self, source: str) -> float:
        """Heuristic code quality scoring."""
        if not source:
            return 0.0

        score = 1.0
        lines = source.splitlines()

        # Penalize if source is suspiciously short
        if len(lines) < 3:
            score -= 0.3

        # Penalize if there are error markers
        error_markers = ["[LLM Error", "# TODO", "FIXME", "NotImplemented"]
        for marker in error_markers:
            if marker in source:
                score -= 0.1

        # Reward if there are docstrings
        if '"""' in source or "'''" in source:
            score += 0.05

        return max(0.0, min(1.0, score))

    def _llm_arbitrate(self, original: str, candidates: list[dict]) -> dict:
        """Use LLM to compare candidates when scores are close."""
        candidate_sections = []
        for i, c in enumerate(candidates):
            candidate_sections.append(
                f"### Candidate {i+1} (method: {c.get('method', 'unknown')}, "
                f"confidence: {c.get('confidence', 'unknown')})\n"
                f"```python\n{c.get('source', '')[:1500]}\n```"
            )

        prompt = f"""Compare the following candidate rewrites of legacy code and select the best one.

## Original Code
```python
{original[:1500]}
```

{chr(10).join(candidate_sections)}

Respond with JSON only:
{{
  "selected_candidate": <0-indexed number>,
  "reasoning": "<brief explanation>",
  "issues": ["<any issues with the selected candidate>"]
}}"""

        result = self.call_llm_json(
            prompt=prompt,
            system_prompt="You are a code review expert. Compare code candidates and select the best one. Respond with JSON only.",
        )

        return result
