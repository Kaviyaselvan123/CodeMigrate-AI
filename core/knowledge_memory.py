"""
CodeMigrate AI — Knowledge Memory (Feature 10)

Persistent, growing knowledge base of past migration errors and their
successful fixes. The system gets better across multiple runs instead
of starting from zero each time.
"""

import os
import json
import time
from dataclasses import dataclass, field, asdict
from pathlib import Path
from typing import Optional
from collections import Counter

from config import KNOWLEDGE_BASE_DIR


@dataclass
class KnowledgeRecord:
    """A single knowledge record: error pattern → context → fix."""
    record_id: str
    error_type: str          # e.g., "SyntaxError", "test_failure", "security_finding"
    error_pattern: str       # The specific error or pattern
    context: str             # Code context where the error occurred
    fix_applied: str         # The fix that resolved the issue
    rule_or_agent: str       # "rule_engine" or "llm" — who made the fix
    migration_type: str      # e.g., "python2to3"
    confidence: float = 1.0  # How confident we are this fix is correct
    times_applied: int = 1   # How many times this fix has been successfully used
    timestamp: float = field(default_factory=time.time)

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict) -> "KnowledgeRecord":
        return cls(**data)


class KnowledgeMemory:
    """
    Persistent knowledge store for cross-run learning (Feature 10).

    Every time the self-correcting loop fixes a failure, the error pattern
    and fix are stored. On future runs, the Coder agent queries this store
    for similar past patterns and incorporates known-good fixes directly.
    """

    def __init__(self, storage_dir: str = None):
        self.storage_dir = Path(storage_dir or str(KNOWLEDGE_BASE_DIR))
        self.storage_dir.mkdir(parents=True, exist_ok=True)
        self.records: list[KnowledgeRecord] = []
        self._index: dict[str, list[int]] = {}  # error_type → list of record indices
        self._load()

    def store(self, record: KnowledgeRecord):
        """
        Store a new knowledge record.
        If a similar record already exists, increment its usage count.
        """
        # Check for existing similar record
        existing = self._find_exact_match(record)
        if existing is not None:
            self.records[existing].times_applied += 1
            self.records[existing].confidence = min(
                1.0, self.records[existing].confidence + 0.1
            )
        else:
            record.record_id = f"kr_{len(self.records)}_{int(time.time())}"
            self.records.append(record)
            # Update index
            if record.error_type not in self._index:
                self._index[record.error_type] = []
            self._index[record.error_type].append(len(self.records) - 1)

        self._save()

    def query(self, error_type: str = "", error_pattern: str = "",
              context: str = "", migration_type: str = "",
              top_k: int = 5) -> list[KnowledgeRecord]:
        """
        Query the knowledge base for relevant past fixes.

        Args:
            error_type: Type of error to search for
            error_pattern: Specific error pattern
            context: Code context
            migration_type: Migration type filter
            top_k: Maximum results to return

        Returns:
            List of relevant KnowledgeRecords sorted by relevance
        """
        candidates = self.records

        # Filter by migration type if specified
        if migration_type:
            candidates = [r for r in candidates if r.migration_type == migration_type]

        # Filter by error type if specified
        if error_type:
            candidates = [r for r in candidates if r.error_type == error_type]

        # Score remaining candidates by relevance
        scored = []
        for record in candidates:
            score = 0.0

            # Exact error pattern match
            if error_pattern and error_pattern in record.error_pattern:
                score += 5.0
            elif error_pattern:
                # Partial match — check for common tokens
                pattern_tokens = set(error_pattern.lower().split())
                record_tokens = set(record.error_pattern.lower().split())
                overlap = len(pattern_tokens & record_tokens)
                if overlap > 0:
                    score += overlap * 0.5

            # Context similarity
            if context and record.context:
                context_tokens = set(context.lower().split())
                record_context_tokens = set(record.context.lower().split())
                overlap = len(context_tokens & record_context_tokens)
                score += overlap * 0.2

            # Boost by confidence and usage count
            score *= record.confidence
            score += min(record.times_applied * 0.1, 1.0)

            if score > 0:
                scored.append((record, score))

        # Sort by score descending
        scored.sort(key=lambda x: x[1], reverse=True)

        return [record for record, _ in scored[:top_k]]

    def learn_from_fix(self, error_type: str, error_pattern: str,
                       context: str, fix_applied: str,
                       rule_or_agent: str, migration_type: str):
        """
        Convenience method to record a successful fix.
        Called by the Orchestrator when the self-correcting loop resolves an error.
        """
        record = KnowledgeRecord(
            record_id="",
            error_type=error_type,
            error_pattern=error_pattern,
            context=context,
            fix_applied=fix_applied,
            rule_or_agent=rule_or_agent,
            migration_type=migration_type,
        )
        self.store(record)

    def get_statistics(self) -> dict:
        """Get knowledge base statistics."""
        error_type_counts = Counter(r.error_type for r in self.records)
        return {
            "total_records": len(self.records),
            "error_types": dict(error_type_counts),
            "total_fixes_applied": sum(r.times_applied for r in self.records),
            "avg_confidence": (
                sum(r.confidence for r in self.records) / max(len(self.records), 1)
            ),
        }

    # ── Internal Methods ─────────────────────────────────────────────────

    def _find_exact_match(self, record: KnowledgeRecord) -> Optional[int]:
        """Find an existing record that matches exactly."""
        for i, existing in enumerate(self.records):
            if (existing.error_type == record.error_type
                    and existing.error_pattern == record.error_pattern
                    and existing.fix_applied == record.fix_applied
                    and existing.migration_type == record.migration_type):
                return i
        return None

    def _save(self):
        """Persist the knowledge base to disk."""
        filepath = self.storage_dir / "knowledge_base.json"
        data = {
            "records": [r.to_dict() for r in self.records],
            "updated_at": time.time(),
        }
        with open(filepath, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2)

    def _load(self):
        """Load the knowledge base from disk."""
        filepath = self.storage_dir / "knowledge_base.json"
        if not filepath.is_file():
            return

        try:
            with open(filepath, "r", encoding="utf-8") as f:
                data = json.load(f)

            self.records = [
                KnowledgeRecord.from_dict(r) for r in data.get("records", [])
            ]

            # Rebuild index
            self._index = {}
            for i, record in enumerate(self.records):
                if record.error_type not in self._index:
                    self._index[record.error_type] = []
                self._index[record.error_type].append(i)

        except (json.JSONDecodeError, KeyError, TypeError):
            self.records = []
            self._index = {}
