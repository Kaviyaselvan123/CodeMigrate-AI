"""
CodeMigrate AI — ROI Calculator (Feature 24)

Estimates engineer-hours and cost saved by automated migration compared
to manual migration benchmarks.
"""

import time
from dataclasses import dataclass, field


@dataclass
class ROIMetrics:
    """Computed ROI metrics for a migration run."""
    total_lines_migrated: int = 0
    total_files_migrated: int = 0
    total_transformations: int = 0
    rule_based_transforms: int = 0
    ai_transforms: int = 0
    pipeline_duration_seconds: float = 0.0
    llm_cost_usd: float = 0.0

    # Computed savings
    estimated_manual_hours: float = 0.0
    estimated_manual_cost_usd: float = 0.0
    actual_automated_hours: float = 0.0
    actual_automated_cost_usd: float = 0.0
    hours_saved: float = 0.0
    cost_saved_usd: float = 0.0
    speedup_factor: float = 0.0

    def to_dict(self) -> dict:
        return {
            "lines_migrated": self.total_lines_migrated,
            "files_migrated": self.total_files_migrated,
            "transformations": {
                "total": self.total_transformations,
                "rule_based": self.rule_based_transforms,
                "ai_based": self.ai_transforms,
            },
            "pipeline_duration_minutes": round(self.pipeline_duration_seconds / 60, 2),
            "estimated_manual": {
                "hours": round(self.estimated_manual_hours, 2),
                "cost_usd": round(self.estimated_manual_cost_usd, 2),
            },
            "actual_automated": {
                "hours": round(self.actual_automated_hours, 4),
                "cost_usd": round(self.actual_automated_cost_usd, 2),
            },
            "savings": {
                "hours_saved": round(self.hours_saved, 2),
                "cost_saved_usd": round(self.cost_saved_usd, 2),
                "speedup_factor": round(self.speedup_factor, 1),
            },
        }


class ROICalculator:
    """
    Calculates ROI/cost savings of automated migration.
    Uses industry benchmarks for manual migration effort.
    """

    def __init__(
        self,
        manual_hours_per_kloc: float = 8.0,   # Hours per 1000 lines (industry avg)
        engineer_hourly_rate: float = 75.0,     # USD per engineer hour
    ):
        self.manual_hours_per_kloc = manual_hours_per_kloc
        self.engineer_hourly_rate = engineer_hourly_rate

    def calculate(
        self,
        total_lines: int,
        total_files: int,
        total_transforms: int,
        rule_transforms: int,
        ai_transforms: int,
        duration_seconds: float,
        llm_cost_usd: float,
    ) -> ROIMetrics:
        """
        Calculate ROI metrics for a completed migration run.

        Args:
            total_lines: Total lines of code migrated
            total_files: Number of files migrated
            total_transforms: Total transformation count
            rule_transforms: Number of rule-based transforms
            ai_transforms: Number of AI-based transforms
            duration_seconds: Total pipeline duration in seconds
            llm_cost_usd: Total LLM API cost

        Returns:
            ROIMetrics with all computed savings
        """
        metrics = ROIMetrics(
            total_lines_migrated=total_lines,
            total_files_migrated=total_files,
            total_transformations=total_transforms,
            rule_based_transforms=rule_transforms,
            ai_transforms=ai_transforms,
            pipeline_duration_seconds=duration_seconds,
            llm_cost_usd=llm_cost_usd,
        )

        # Estimate manual effort
        kloc = total_lines / 1000
        metrics.estimated_manual_hours = kloc * self.manual_hours_per_kloc
        metrics.estimated_manual_cost_usd = (
            metrics.estimated_manual_hours * self.engineer_hourly_rate
        )

        # Actual automated effort
        metrics.actual_automated_hours = duration_seconds / 3600
        metrics.actual_automated_cost_usd = llm_cost_usd  # Plus compute costs

        # Savings
        metrics.hours_saved = max(
            0, metrics.estimated_manual_hours - metrics.actual_automated_hours
        )
        metrics.cost_saved_usd = max(
            0, metrics.estimated_manual_cost_usd - metrics.actual_automated_cost_usd
        )

        # Speedup factor
        if metrics.actual_automated_hours > 0:
            metrics.speedup_factor = (
                metrics.estimated_manual_hours / metrics.actual_automated_hours
            )
        else:
            metrics.speedup_factor = float("inf")

        return metrics

    def format_summary(self, metrics: ROIMetrics) -> str:
        """Format ROI metrics as a human-readable summary."""
        return f"""## ROI / Cost Savings Summary

| Metric | Manual (Estimated) | Automated (Actual) |
|---|---|---|
| Duration | {metrics.estimated_manual_hours:.1f} hours | {metrics.pipeline_duration_seconds:.1f} seconds |
| Cost | ${metrics.estimated_manual_cost_usd:.2f} | ${metrics.actual_automated_cost_usd:.2f} |

### Savings
- **Hours saved:** {metrics.hours_saved:.1f} engineer-hours
- **Cost saved:** ${metrics.cost_saved_usd:.2f}
- **Speedup:** {metrics.speedup_factor:.0f}x faster than manual migration

### Migration Breakdown
- **Lines migrated:** {metrics.total_lines_migrated:,}
- **Files migrated:** {metrics.total_files_migrated}
- **Rule-based transforms:** {metrics.rule_based_transforms} (high confidence, deterministic)
- **AI-based transforms:** {metrics.ai_transforms} (LLM-generated)
"""
