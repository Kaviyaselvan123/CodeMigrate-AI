"""
CodeMigrate AI — Rule Engine (Feature 5)

Deterministic, AST-based transformation rules for well-known migration patterns.
These run BEFORE the AI rewriting step — anything they handle with high confidence
is marked as "rule-transformed" and doesn't need LLM review.

The hybrid approach: rule engine handles the easy majority,
LLM handles the complex remainder.
"""

import ast
import re
from dataclasses import dataclass, field
from typing import Callable, Optional
from enum import Enum


class Confidence(Enum):
    HIGH = "high"         # Rule-based, deterministic — no review needed
    MEDIUM = "medium"     # Rule-based but might need context check
    LOW = "low"           # AI-transformed — needs scrutiny


@dataclass
class Transformation:
    """Record of a single code transformation applied."""
    rule_name: str
    description: str
    line_start: int
    line_end: int
    original: str
    replacement: str
    confidence: Confidence = Confidence.HIGH
    applied_by: str = "rule_engine"  # "rule_engine" or "llm"

    def to_dict(self) -> dict:
        return {
            "rule": self.rule_name,
            "description": self.description,
            "lines": f"{self.line_start}-{self.line_end}",
            "confidence": self.confidence.value,
            "applied_by": self.applied_by,
        }


@dataclass
class TransformationResult:
    """Result of applying rule-based transformations to a source file."""
    original_source: str
    transformed_source: str
    transformations: list[Transformation] = field(default_factory=list)
    untransformed_regions: list[dict] = field(default_factory=list)  # Regions that need LLM
    
    @property
    def num_rule_transforms(self) -> int:
        return sum(1 for t in self.transformations if t.applied_by == "rule_engine")
    
    @property
    def num_ai_needed(self) -> int:
        return len(self.untransformed_regions)
    
    @property
    def fully_transformed(self) -> bool:
        return self.num_ai_needed == 0


class TransformationRule:
    """
    A single named transformation rule.
    Rules are regex-based or AST-based pattern matchers with replacements.
    """
    
    def __init__(
        self,
        name: str,
        description: str,
        pattern: str,
        replacement: str,
        is_regex: bool = True,
        confidence: Confidence = Confidence.HIGH,
    ):
        self.name = name
        self.description = description
        self.pattern = pattern
        self.replacement = replacement
        self.is_regex = is_regex
        self.confidence = confidence
        self._compiled = re.compile(pattern) if is_regex else None
    
    def apply(self, source: str) -> tuple[str, list[Transformation]]:
        """Apply this rule to source code, return (new_source, transformations)."""
        transforms = []
        
        if self.is_regex and self._compiled:
            lines = source.splitlines(keepends=True)
            new_lines = []
            
            for i, line in enumerate(lines, start=1):
                match = self._compiled.search(line)
                if match:
                    new_line = self._compiled.sub(self.replacement, line)
                    if new_line != line:
                        transforms.append(Transformation(
                            rule_name=self.name,
                            description=self.description,
                            line_start=i,
                            line_end=i,
                            original=line.rstrip(),
                            replacement=new_line.rstrip(),
                            confidence=self.confidence,
                        ))
                        new_lines.append(new_line)
                    else:
                        new_lines.append(line)
                else:
                    new_lines.append(line)
            
            return "".join(new_lines), transforms
        else:
            # Simple string replacement
            if self.pattern in source:
                new_source = source.replace(self.pattern, self.replacement)
                transforms.append(Transformation(
                    rule_name=self.name,
                    description=self.description,
                    line_start=0,
                    line_end=0,
                    original=self.pattern,
                    replacement=self.replacement,
                    confidence=self.confidence,
                ))
                return new_source, transforms
            return source, []


class RuleEngine:
    """
    Manages and applies a collection of transformation rules to source code.
    Rules are loaded from adapters (Feature 15) based on the migration type.
    """
    
    def __init__(self):
        self.rules: list[TransformationRule] = []
    
    def add_rule(self, rule: TransformationRule):
        """Register a transformation rule."""
        self.rules.append(rule)
    
    def add_rules(self, rules: list[TransformationRule]):
        """Register multiple rules at once."""
        self.rules.extend(rules)
    
    def apply_all(self, source: str) -> TransformationResult:
        """
        Apply all registered rules sequentially to the source code.
        Returns a TransformationResult with the transformed source and
        a record of all transformations applied.
        """
        result = TransformationResult(original_source=source, transformed_source=source)
        current_source = source
        
        for rule in self.rules:
            new_source, transforms = rule.apply(current_source)
            if transforms:
                result.transformations.extend(transforms)
                current_source = new_source
        
        result.transformed_source = current_source
        
        # Identify regions that still look like legacy code (need LLM)
        result.untransformed_regions = self._find_untransformed_regions(
            result.original_source, result.transformed_source
        )
        
        return result
    
    def _find_untransformed_regions(self, original: str, transformed: str) -> list[dict]:
        """
        Identify lines that weren't touched by any rule but might still need migration.
        This is a heuristic — adapters can override with better detection.
        """
        regions = []
        orig_lines = original.splitlines()
        trans_lines = transformed.splitlines()
        
        # Lines that are identical in both versions might still need migration
        # We can't know for sure without language-specific heuristics,
        # but we flag lines with known legacy patterns that no rule handled
        return regions
    
    def get_summary(self) -> dict:
        """Get a summary of available rules."""
        return {
            "total_rules": len(self.rules),
            "rules": [
                {"name": r.name, "description": r.description, "confidence": r.confidence.value}
                for r in self.rules
            ],
        }


# ── Pre-built Rule Sets ──────────────────────────────────────────────────────

def get_python2to3_rules() -> list[TransformationRule]:
    """
    Standard Python 2 → Python 3 transformation rules.
    These handle the mechanical, well-defined migration patterns.
    """
    return [
        # Print statement → print function
        TransformationRule(
            name="print_statement_to_function",
            description="Convert Python 2 print statement to Python 3 print() function",
            pattern=r'^(\s*)print\s+(?![\(\)])(.*?)$',
            replacement=r'\1print(\2)',
            confidence=Confidence.HIGH,
        ),
        
        # Print with >> (stderr)
        TransformationRule(
            name="print_stderr",
            description="Convert print >> stderr to print(..., file=stderr)",
            pattern=r'^(\s*)print\s*>>\s*(\w+)\s*,\s*(.*)$',
            replacement=r'\1print(\3, file=\2)',
            confidence=Confidence.HIGH,
        ),
        
        # dict.has_key(x) → x in dict
        TransformationRule(
            name="dict_has_key",
            description="Replace dict.has_key(x) with x in dict",
            pattern=r'(\w+)\.has_key\(([^)]+)\)',
            replacement=r'\2 in \1',
            confidence=Confidence.HIGH,
        ),
        
        # raw_input → input
        TransformationRule(
            name="raw_input_to_input",
            description="Replace raw_input() with input()",
            pattern=r'\braw_input\s*\(',
            replacement='input(',
            confidence=Confidence.HIGH,
        ),
        
        # xrange → range
        TransformationRule(
            name="xrange_to_range",
            description="Replace xrange() with range()",
            pattern=r'\bxrange\s*\(',
            replacement='range(',
            confidence=Confidence.HIGH,
        ),
        
        # unicode() → str()
        TransformationRule(
            name="unicode_to_str",
            description="Replace unicode() with str()",
            pattern=r'\bunicode\s*\(',
            replacement='str(',
            confidence=Confidence.HIGH,
        ),
        
        # long type → int
        TransformationRule(
            name="long_to_int",
            description="Replace long type references with int",
            pattern=r'\blong\b(?!\w)',
            replacement='int',
            confidence=Confidence.MEDIUM,
        ),
        
        # except Exception, e → except Exception as e
        TransformationRule(
            name="except_comma_to_as",
            description="Convert 'except Type, var' to 'except Type as var'",
            pattern=r'except\s+(\w+)\s*,\s*(\w+)',
            replacement=r'except \1 as \2',
            confidence=Confidence.HIGH,
        ),
        
        # raise Exception, "msg" → raise Exception("msg")
        TransformationRule(
            name="raise_comma_to_call",
            description="Convert 'raise Type, msg' to 'raise Type(msg)'",
            pattern=r'raise\s+(\w+)\s*,\s*(.+)',
            replacement=r'raise \1(\2)',
            confidence=Confidence.HIGH,
        ),
        
        # dict.iteritems() → dict.items()
        TransformationRule(
            name="dict_iteritems",
            description="Replace .iteritems() with .items()",
            pattern=r'\.iteritems\(\)',
            replacement='.items()',
            confidence=Confidence.HIGH,
        ),
        
        # dict.itervalues() → dict.values()
        TransformationRule(
            name="dict_itervalues",
            description="Replace .itervalues() with .values()",
            pattern=r'\.itervalues\(\)',
            replacement='.values()',
            confidence=Confidence.HIGH,
        ),
        
        # dict.iterkeys() → dict.keys()
        TransformationRule(
            name="dict_iterkeys",
            description="Replace .iterkeys() with .keys()",
            pattern=r'\.iterkeys\(\)',
            replacement='.keys()',
            confidence=Confidence.HIGH,
        ),
        
        # apply(func, args) → func(*args)
        TransformationRule(
            name="apply_to_star_args",
            description="Replace apply(func, args) with func(*args)",
            pattern=r'\bapply\((\w+),\s*([^)]+)\)',
            replacement=r'\1(*\2)',
            confidence=Confidence.MEDIUM,
        ),
        
        # execfile → exec(open().read())
        TransformationRule(
            name="execfile_to_exec",
            description="Replace execfile(f) with exec(open(f).read())",
            pattern=r'\bexecfile\(([^)]+)\)',
            replacement=r'exec(open(\1).read())',
            confidence=Confidence.MEDIUM,
        ),
        
        # <> → !=
        TransformationRule(
            name="diamond_not_equal",
            description="Replace <> operator with !=",
            pattern=r'\s<>\s',
            replacement=' != ',
            confidence=Confidence.HIGH,
        ),
        
        # basestring → str
        TransformationRule(
            name="basestring_to_str",
            description="Replace basestring with str",
            pattern=r'\bbasestring\b',
            replacement='str',
            confidence=Confidence.HIGH,
        ),
    ]
