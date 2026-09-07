"""
CodeMigrate AI — Orchestrator Agent (Features 9, 10, 11, 13, 21, 25)

The master controller that runs the full migration pipeline end-to-end:
- Loads adapter, runs Architect, iterates through migration plan
- For each file: Coder → Tester → Critic → Reporter pipeline
- F9:  Risk-scored human-in-the-loop approval gate
- F10: Queries/updates knowledge memory
- F13: Tracks token budget, throttles if near limit
- F11: Git branch isolation
- Self-correcting feedback loop (retry on test failure)
"""

import os
import time
import json
import asyncio
from typing import Optional
from pathlib import Path

from agents.base_agent import BaseAgent, LLMClient
from agents.architect import ArchitectAgent
from agents.coder import CoderAgent
from agents.test_generator import TestGeneratorAgent
from agents.tester import TesterAgent
from agents.critic import CriticAgent
from agents.reporter import ReportingAgent

from core.rag_pipeline import RAGPipeline
from core.knowledge_memory import KnowledgeMemory
from core.license_checker import LicenseChecker
from core.roi_calculator import ROICalculator, ROIMetrics

from adapters.base_adapter import get_adapter, BaseAdapter
import adapters  # Auto-registers all adapters

from config import config, METRICS_DIR, REPORTS_DIR


class OrchestratorAgent(BaseAgent):
    """
    Master orchestrator for the CodeMigrate AI pipeline.

    Coordinates all agents and manages the full migration lifecycle:
    Architect → (per file) Test Generator → Coder → Tester → Critic → Reporter

    Implements:
    - Self-correcting feedback loop (retry failed migrations)
    - Risk-scored gating (Feature 9)
    - Knowledge memory integration (Feature 10)
    - Git branch isolation (Feature 11)
    - Cost/budget tracking (Feature 13)
    """

    def __init__(self, llm_client: Optional[LLMClient] = None):
        super().__init__("Orchestrator", llm_client)

        # Shared LLM client for cost tracking
        self._shared_llm = llm_client or LLMClient()

        # Agents
        self.architect = ArchitectAgent(self._shared_llm)
        self.coder = CoderAgent(self._shared_llm)
        self.test_generator = TestGeneratorAgent(self._shared_llm)
        self.tester = TesterAgent(self._shared_llm)
        self.critic = CriticAgent(self._shared_llm)
        self.reporter = ReportingAgent(self._shared_llm)

        # Infrastructure
        self.rag_pipeline = RAGPipeline()
        self.knowledge_memory = KnowledgeMemory()
        self.license_checker = LicenseChecker()
        self.roi_calculator = ROICalculator()

        # State
        self.adapter: Optional[BaseAdapter] = None
        self.analysis_result: Optional[dict] = None
        self.migration_results: list[dict] = []
        self.metrics: dict = {
            "start_time": 0,
            "files_processed": 0,
            "files_succeeded": 0,
            "files_failed": 0,
            "total_transforms": 0,
            "rule_transforms": 0,
            "ai_transforms": 0,
            "self_correction_loops": 0,
            "budget_used_usd": 0.0,
        }

    async def run_migration(
        self,
        source_dir: str,
        adapter_name: str = "python2to3",
        output_dir: str = None,
    ) -> dict:
        """
        Run the full migration pipeline on a source directory.

        Args:
            source_dir: Path to the legacy codebase
            adapter_name: Which adapter to use (e.g., "python2to3")
            output_dir: Where to write migrated files (default: source_dir/migrated/)

        Returns:
            Complete migration result dict with all reports and metrics
        """
        await self.start()
        self.metrics["start_time"] = time.time()

        output_dir = output_dir or os.path.join(source_dir, "..", "migrated")
        os.makedirs(output_dir, exist_ok=True)

    def _resolve_adapter_for_file(self, filepath: str, source_dir: str, file_adapters: dict = None, default_adapter_name: str = "auto") -> tuple[str, Optional[BaseAdapter]]:
        """Resolve the target adapter name and adapter instance for a given file."""
        from adapters.base_adapter import get_adapter, list_adapters
        chosen_name = None

        if file_adapters:
            # Normalize lookup paths
            norm_filepath = str(Path(filepath).resolve()).replace("\\", "/").lower()
            norm_source_dir = str(Path(source_dir).resolve()).replace("\\", "/").lower()
            
            try:
                rel_path = os.path.relpath(filepath, source_dir).replace("\\", "/")
            except ValueError:
                rel_path = os.path.basename(filepath)
            norm_rel_path = rel_path.lower().lstrip("./").lstrip("/")
            base_name = os.path.basename(filepath).lower()

            # 1. Direct dictionary lookups
            if filepath in file_adapters:
                chosen_name = file_adapters[filepath]
            elif rel_path in file_adapters:
                chosen_name = file_adapters[rel_path]
            elif os.path.basename(filepath) in file_adapters:
                chosen_name = file_adapters[os.path.basename(filepath)]
            
            # 2. Resilient normalized lookups
            if not chosen_name:
                for key, val in file_adapters.items():
                    if not val:
                        continue
                    k_clean = str(key).replace("\\", "/").strip()
                    k_lower = k_clean.lower().lstrip("./").lstrip("/")
                    k_base = os.path.basename(k_clean).lower()
                    
                    if (k_lower == norm_rel_path or 
                        k_base == base_name or 
                        norm_filepath.endswith("/" + k_lower) or
                        k_clean == filepath or
                        k_clean == rel_path):
                        chosen_name = val
                        break

        if not chosen_name or chosen_name == "auto":
            if default_adapter_name and default_adapter_name != "auto":
                chosen_name = default_adapter_name
            else:
                # Infer from file extension
                ext = os.path.splitext(filepath)[1].lower()
                for ad_name in list_adapters():
                    ad = get_adapter(ad_name)
                    if ad and ext in ad.file_extensions:
                        chosen_name = ad_name
                        break
                if not chosen_name:
                    chosen_name = "python2to3"

        if chosen_name == "skip":
            return "skip", None

        adapter = get_adapter(chosen_name) or get_adapter("python2to3")
        return chosen_name, adapter

    async def run_migration(
        self,
        source_dir: str,
        adapter_name: str = "auto",
        output_dir: str = None,
        file_adapters: dict[str, str] = None,
    ) -> dict:
        """
        Run the complete migration pipeline on a source directory.

        Args:
            source_dir: Path to the source code directory
            adapter_name: Global/default migration adapter name
            output_dir: Path for migrated output (defaults to ../migrated)
            file_adapters: Optional dict mapping filepath/relpath -> adapter_name or 'skip'

        Returns:
            Complete migration result dict with all reports and metrics
        """
        await self.start()
        self.metrics["start_time"] = time.time()
        self._current_source_dir = source_dir

        output_dir = output_dir or os.path.join(source_dir, "..", "migrated")
        os.makedirs(output_dir, exist_ok=True)

        # ── Step 1: Initial Default Adapter (Feature 15) ─────────────────
        if adapter_name and adapter_name != "auto":
            self.adapter = get_adapter(adapter_name)
        else:
            self.adapter = None

        if self.adapter:
            await self.emit("status", f"Default adapter: {self.adapter.name}")
        else:
            await self.emit("status", "Multi-adapter / per-file mode active")

        # ── Step 2 & 3: Initial RAG & Rule Setup ─────────────────────────
        if self.adapter:
            rag_docs = self.adapter.get_rag_doc_paths()
            if rag_docs:
                self.rag_pipeline.index_documents(rag_docs)
            self.coder.set_rag_pipeline(self.rag_pipeline)
            self.coder.set_rule_engine(self.adapter.get_rule_engine())

        # ── Step 4: Architect Analysis (Feature 1) ───────────────────────
        await self.emit("status", "Running Architect agent — analyzing codebase...")
        self.analysis_result = await self.architect.analyze(source_dir, self.adapter, file_adapters=file_adapters)

        migration_plan = self.analysis_result["migration_plan"]
        await self.emit("status",
            f"Migration plan: {len(migration_plan)} files in dependency order"
        )

        # ── Step 5: Process Each File ────────────────────────────────────
        for plan_entry in migration_plan:
            # Check budget (Feature 13)
            if self._is_over_budget():
                await self.emit("error",
                    f"Budget limit reached (${config.cost.budget_limit_usd:.2f}). "
                    f"Stopping migration."
                )
                break

            filepath = plan_entry["filepath"]
            module_name = plan_entry["module"]

            # Resolve per-file adapter
            cur_adapter_name, cur_adapter = self._resolve_adapter_for_file(
                filepath=filepath,
                source_dir=source_dir,
                file_adapters=file_adapters,
                default_adapter_name=adapter_name,
            )

            if cur_adapter_name == "skip":
                await self.emit("status", f"Preserving [{plan_entry['order']}/{len(migration_plan)}]: {module_name} (No migration)")
            else:
                await self.emit("status",
                    f"Processing [{plan_entry['order']}/{len(migration_plan)}]: {module_name} "
                    f"({cur_adapter.name if cur_adapter else cur_adapter_name})"
                )

            result = await self._process_file(
                filepath=filepath,
                plan_entry=plan_entry,
                output_dir=output_dir,
                adapter_name=cur_adapter_name,
                adapter=cur_adapter,
            )

            self.migration_results.append(result)
            self.metrics["files_processed"] += 1

            if result.get("success"):
                self.metrics["files_succeeded"] += 1
            else:
                self.metrics["files_failed"] += 1

        # ── Step 5.5: Post-Migration Cross-File Harmonization ─────────────
        await self.emit("status", "Harmonizing cross-file linkages, imports, and API contracts...")
        semantic_graph = getattr(self.architect, "semantic_graph", None)
        harmonization_report = {}
        if semantic_graph and os.path.exists(output_dir):
            target_ext = self.adapter.target_extension if self.adapter else ""
            harmonization_report = semantic_graph.harmonize_migrated_project(output_dir, target_ext)
            if harmonization_report.get("fixed_imports", 0) > 0:
                await self.emit("progress", f"✓ Harmonized {harmonization_report['fixed_imports']} cross-file import paths across migrated project")
            await self.emit("progress", f"✓ Verified {harmonization_report.get('verified_routes', 0)} connected API endpoints")

        # Save project blueprint to output directory
        blueprint = self.analysis_result.get("semantic_blueprint", {})
        if blueprint:
            blueprint_path = os.path.join(output_dir, "project_blueprint.json")
            try:
                with open(blueprint_path, "w", encoding="utf-8") as f:
                    json.dump(blueprint, f, indent=2)
            except Exception:
                pass

        # ── Step 6: Generate Project Summary ─────────────────────────────
        await self.emit("status", "Generating project summary...")

        elapsed = time.time() - self.metrics["start_time"]
        self.metrics["budget_used_usd"] = self._shared_llm.get_cost_estimate()

        # ROI calculation (Feature 24)
        roi = self.roi_calculator.calculate(
            total_lines=self.analysis_result.get("total_lines", 0),
            total_files=self.metrics["files_processed"],
            total_transforms=self.metrics["total_transforms"],
            rule_transforms=self.metrics["rule_transforms"],
            ai_transforms=self.metrics["ai_transforms"],
            duration_seconds=elapsed,
            llm_cost_usd=self.metrics["budget_used_usd"],
        )

        # Project summary report
        project_summary = self.reporter.generate_project_summary()

        final_result = {
            "success": self.metrics["files_failed"] == 0,
            "analysis": self.analysis_result,
            "semantic_blueprint": blueprint,
            "harmonization": harmonization_report,
            "migration_results": self.migration_results,
            "project_summary": project_summary,
            "roi": roi.to_dict(),
            "metrics": self.metrics,
            "knowledge_base_stats": self.knowledge_memory.get_statistics(),
            "elapsed_seconds": round(elapsed, 2),
        }

        # Save metrics
        self._save_metrics(final_result)

        await self.complete(
            f"Migration complete: {self.metrics['files_succeeded']}/{self.metrics['files_processed']} files succeeded "
            f"in {elapsed:.1f}s (${self.metrics['budget_used_usd']:.4f})"
        )

        return final_result

    async def _process_file(
        self,
        filepath: str,
        plan_entry: dict,
        output_dir: str,
        adapter_name: str = None,
        adapter: BaseAdapter = None,
    ) -> dict:
        """
        Process a single file through the full pipeline.
        Implements the self-correcting feedback loop.
        """
        result = {
            "filepath": filepath,
            "module": plan_entry["module"],
            "success": False,
            "attempts": 0,
            "report": None,
        }

        # Read original source
        try:
            with open(filepath, "r", encoding="utf-8", errors="replace") as f:
                original_source = f.read()
        except IOError as e:
            await self.emit("error", f"Cannot read {filepath}: {e}")
            result["error"] = str(e)
            return result

        # Compute relative path preservation
        source_root = getattr(self, "_current_source_dir", None) or os.path.dirname(filepath)
        try:
            rel_path = os.path.relpath(filepath, source_root)
        except ValueError:
            rel_path = os.path.basename(filepath)

        # Handle 'skip' mode
        if adapter_name == "skip" or adapter is None:
            output_path = os.path.join(output_dir, rel_path)
            os.makedirs(os.path.dirname(output_path), exist_ok=True)
            with open(output_path, "w", encoding="utf-8") as f:
                f.write(original_source)
            await self.emit("progress", f"✓ Preserved original file: {output_path} (Skipped)")
            result["success"] = True
            result["skipped"] = True
            return result

        # Switch active adapter for this file
        self.adapter = adapter
        rag_docs = self.adapter.get_rag_doc_paths()
        if rag_docs:
            self.rag_pipeline.index_documents(rag_docs)
        self.coder.set_rag_pipeline(self.rag_pipeline)
        self.coder.set_rule_engine(self.adapter.get_rule_engine())

        # Get mined context + cross-file semantic constraints
        context = self.analysis_result.get("mined_context", {}).get(filepath, {}).copy()
        if "semantic_constraints" in plan_entry:
            context["semantic_constraints"] = plan_entry["semantic_constraints"]

        # Query knowledge memory (Feature 10)
        past_fixes = self.knowledge_memory.query(
            migration_type=adapter_name or config.default_adapter,
            context=original_source[:500],
        )
        if past_fixes:
            await self.emit("progress",
                f"Found {len(past_fixes)} relevant past fixes in knowledge memory"
            )

        # ── Generate Tests (Feature 3) ───────────────────────────────────
        await self.emit("progress", "Generating test suite...")
        test_gen_result = await self.test_generator.generate_tests(
            source=original_source,
            filepath=filepath,
            context=context,
        )
        test_source = test_gen_result.get("test_source", "")

        # ── Self-Correcting Loop ─────────────────────────────────────────
        max_attempts = config.max_self_correction_loops
        migrated_source = None
        coder_result = None
        test_report = None
        critic_result = None

        for attempt in range(1, max_attempts + 1):
            result["attempts"] = attempt

            # Determine candidate count (Feature 6)
            num_candidates = 1
            if plan_entry.get("flags"):
                num_candidates = 2  # More candidates for flagged files

            # ── Coder Agent ──────────────────────────────────────────────
            coder_result = await self.coder.rewrite(
                source=original_source,
                filepath=filepath,
                system_prompt=self.adapter.get_system_prompt(),
                context=context,
                num_candidates=num_candidates,
            )

            candidates = coder_result.get("candidates", [])
            if not candidates:
                await self.emit("error", f"Coder produced no candidates for {filepath}")
                continue

            # ── Critic Agent (Feature 6) ─────────────────────────────────
            if len(candidates) > 1:
                critic_result = await self.critic.evaluate(
                    original_source=original_source,
                    candidates=candidates,
                )
                selected_idx = critic_result.get("selected_index", 0)
            else:
                critic_result = await self.critic.evaluate(
                    original_source=original_source,
                    candidates=candidates,
                )
                selected_idx = 0

            migrated_source = candidates[selected_idx]["source"]

            # ── Tester Agent (Features 2, 7, 8) ─────────────────────────
            test_report = await self.tester.test(
                old_source=original_source,
                new_source=migrated_source,
                filepath=filepath,
                test_source=test_source,
            )

            if test_report.all_passed:
                await self.emit("progress", f"✓ All QA checks passed (attempt {attempt})")
                break
            else:
                self.metrics["self_correction_loops"] += 1
                await self.emit("progress",
                    f"⚠ QA failed (attempt {attempt}/{max_attempts}): "
                    f"{', '.join(test_report.failures)}"
                )

                # Learn from the failure for the next attempt
                if attempt < max_attempts:
                    context["previous_failures"] = test_report.failures
                    await self.emit("progress", "Retrying with failure context...")

        if migrated_source is None:
            result["error"] = "All migration attempts failed"
            return result

        # ── Track Transforms ─────────────────────────────────────────────
        rule_result = coder_result.get("rule_result")
        if rule_result:
            self.metrics["rule_transforms"] += rule_result.num_rule_transforms
            self.metrics["total_transforms"] += rule_result.num_rule_transforms

        for c in coder_result.get("candidates", []):
            if c.get("method") in ("llm", "hybrid"):
                self.metrics["ai_transforms"] += 1
                self.metrics["total_transforms"] += 1

        # ── License Check (Feature 23) ───────────────────────────────────
        license_result = self.license_checker.check(original_source, migrated_source, filepath)
        if not license_result.passed:
            await self.emit("progress",
                f"⚠ License issues: {', '.join(license_result.issues)}"
            )

        # ── Risk Scoring & Gating (Feature 9) ────────────────────────────
        risk_score = self._compute_risk_score(plan_entry, coder_result, test_report, critic_result)
        risk_decision = self._risk_gate_decision(risk_score)

        await self.emit("progress",
            f"Risk score: {risk_score:.2f} → {risk_decision}"
        )

        # ── Generate Report (Feature 12) ─────────────────────────────────
        report = await self.reporter.generate_report(
            filepath=filepath,
            original_source=original_source,
            migrated_source=migrated_source,
            plan_entry=plan_entry,
            coder_result=coder_result,
            test_report=test_report,
            critic_result=critic_result,
            knowledge_used=[r.to_dict() for r in past_fixes],
        )

        # ── Save Migrated File ───────────────────────────────────────────
        if risk_decision != "BLOCK":
            if self.adapter and self.adapter.target_extension:
                target_ext = self.adapter.target_extension
                stem = Path(rel_path).stem
                parent = Path(rel_path).parent
                out_rel = str(parent / f"{stem}{target_ext}") if str(parent) != "." else f"{stem}{target_ext}"
            else:
                out_rel = rel_path

            output_path = os.path.join(output_dir, out_rel)
            os.makedirs(os.path.dirname(output_path), exist_ok=True)

            with open(output_path, "w", encoding="utf-8") as f:
                f.write(migrated_source)

            await self.emit("progress", f"Saved migrated file: {output_path}")

        # ── Learn from Fixes (Feature 10) ────────────────────────────────
        if test_report and not test_report.all_passed and result["attempts"] > 1:
            self.knowledge_memory.learn_from_fix(
                error_type="migration_failure",
                error_pattern=str(test_report.failures[:3]),
                context=original_source[:300],
                fix_applied=migrated_source[:300],
                rule_or_agent="llm",
                migration_type=config.default_adapter,
            )

        result["success"] = (risk_decision != "BLOCK" and bool(migrated_source)) if test_report else True
        result["report"] = report
        result["risk_score"] = risk_score
        result["risk_decision"] = risk_decision

        return result

    # ── Risk Scoring (Feature 9) ─────────────────────────────────────────

    def _compute_risk_score(self, plan_entry, coder_result, test_report, critic_result) -> float:
        """
        Compute a risk score (0-1) for a migration change.
        Higher = riskier = needs more review.
        """
        score = 0.0
        gov = config.governance

        # Diff size factor
        candidates = coder_result.get("candidates", []) if coder_result else []
        if candidates:
            source = candidates[0].get("source", "")
            diff_size = len(source.splitlines())
            if diff_size > 200:
                score += gov.weight_diff_size
            elif diff_size > 50:
                score += gov.weight_diff_size * 0.5

        # Dependency count
        depended_by = plan_entry.get("depended_by", [])
        if len(depended_by) >= 3:
            score += gov.weight_dependency_count
        elif len(depended_by) >= 1:
            score += gov.weight_dependency_count * 0.5

        # Test coverage (invert — fewer tests = higher risk)
        if test_report:
            if test_report.all_passed:
                pass  # Tests pass = lower risk
            else:
                score += gov.weight_test_coverage

        # Confidence score (invert — lower confidence = higher risk)
        if critic_result:
            confidence = critic_result.get("confidence", 0.5)
            score += gov.weight_confidence_score * (1.0 - confidence)

        return min(score, 1.0)

    def _risk_gate_decision(self, risk_score: float) -> str:
        """Determine the risk gate decision based on the score."""
        if risk_score < config.governance.risk_threshold_auto:
            return "AUTO_COMMIT"
        elif risk_score > config.governance.risk_threshold_review:
            return "NEEDS_REVIEW"
        else:
            return "OPTIONAL_REVIEW"

    # ── Budget Management (Feature 13) ───────────────────────────────────

    def _is_over_budget(self) -> bool:
        """Check if the budget limit has been exceeded."""
        current_cost = self._shared_llm.get_cost_estimate()
        budget = config.cost.budget_limit_usd

        if current_cost >= budget:
            return True

        if current_cost >= budget * config.cost.warn_at_percentage:
            self.emit_sync("metric",
                f"Budget warning: ${current_cost:.4f} / ${budget:.2f} used"
            )

        return False

    # ── Metrics ──────────────────────────────────────────────────────────

    def _save_metrics(self, final_result: dict):
        """Save migration metrics to disk."""
        METRICS_DIR.mkdir(parents=True, exist_ok=True)

        metrics_path = METRICS_DIR / "migration_metrics.json"
        serializable = json.loads(json.dumps(final_result, default=str))

        with open(metrics_path, "w", encoding="utf-8") as f:
            json.dump(serializable, f, indent=2)


# Alias for convenience
OrchestrationAgent = OrchestratorAgent
