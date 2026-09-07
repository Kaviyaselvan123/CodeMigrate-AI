"""
CodeMigrate AI — Security Scanner (Feature 7)

Static Application Security Testing (SAST) scanner that runs
pattern-based security checks on migrated code. Detects common
vulnerabilities like SQL injection, hardcoded secrets, insecure
deserialization, and more.
"""

import re
from dataclasses import dataclass, field
from enum import Enum
from typing import Optional


class Severity(Enum):
    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"
    CRITICAL = "CRITICAL"

    def __ge__(self, other):
        order = ["LOW", "MEDIUM", "HIGH", "CRITICAL"]
        return order.index(self.value) >= order.index(other.value)

    def __gt__(self, other):
        order = ["LOW", "MEDIUM", "HIGH", "CRITICAL"]
        return order.index(self.value) > order.index(other.value)

    def __le__(self, other):
        return not self.__gt__(other)

    def __lt__(self, other):
        return not self.__ge__(other)


@dataclass
class SecurityFinding:
    """A single security finding from the SAST scan."""
    rule_id: str
    title: str
    description: str
    severity: Severity
    line_number: int
    line_content: str
    filepath: str = ""
    recommendation: str = ""
    cwe_id: Optional[str] = None  # Common Weakness Enumeration

    def to_dict(self) -> dict:
        return {
            "rule_id": self.rule_id,
            "title": self.title,
            "description": self.description,
            "severity": self.severity.value,
            "line": self.line_number,
            "content": self.line_content.strip(),
            "recommendation": self.recommendation,
            "cwe_id": self.cwe_id,
        }


@dataclass
class ScanResult:
    """Result of a security scan on a source file."""
    filepath: str
    findings: list[SecurityFinding] = field(default_factory=list)
    scan_passed: bool = True

    @property
    def critical_count(self) -> int:
        return sum(1 for f in self.findings if f.severity == Severity.CRITICAL)

    @property
    def high_count(self) -> int:
        return sum(1 for f in self.findings if f.severity == Severity.HIGH)

    @property
    def medium_count(self) -> int:
        return sum(1 for f in self.findings if f.severity == Severity.MEDIUM)

    @property
    def low_count(self) -> int:
        return sum(1 for f in self.findings if f.severity == Severity.LOW)

    def to_dict(self) -> dict:
        return {
            "filepath": self.filepath,
            "passed": self.scan_passed,
            "summary": {
                "critical": self.critical_count,
                "high": self.high_count,
                "medium": self.medium_count,
                "low": self.low_count,
                "total": len(self.findings),
            },
            "findings": [f.to_dict() for f in self.findings],
        }


@dataclass
class SecurityRule:
    """A single SAST pattern-matching rule."""
    rule_id: str
    title: str
    description: str
    pattern: str  # Regex pattern
    severity: Severity
    recommendation: str = ""
    cwe_id: Optional[str] = None
    # If True, match only when NOT inside a comment
    skip_comments: bool = True

    def __post_init__(self):
        self._compiled = re.compile(self.pattern)


class SecurityScanner:
    """
    Pattern-based SAST scanner for detecting security vulnerabilities
    in migrated code. Runs as part of the QA pipeline (Feature 7).
    """

    def __init__(self, severity_threshold: str = "MEDIUM"):
        self.rules: list[SecurityRule] = []
        self.severity_threshold = Severity(severity_threshold)
        self._load_default_rules()

    def scan(self, source: str, filepath: str = "") -> ScanResult:
        """
        Scan source code for security vulnerabilities.

        Args:
            source: The source code to scan
            filepath: Optional filepath for reporting

        Returns:
            ScanResult with all findings at or above the severity threshold
        """
        result = ScanResult(filepath=filepath)
        lines = source.splitlines()

        for i, line in enumerate(lines, start=1):
            stripped = line.strip()

            for rule in self.rules:
                # Skip comments if configured
                if rule.skip_comments and stripped.startswith("#"):
                    continue

                if rule._compiled.search(line):
                    finding = SecurityFinding(
                        rule_id=rule.rule_id,
                        title=rule.title,
                        description=rule.description,
                        severity=rule.severity,
                        line_number=i,
                        line_content=line,
                        filepath=filepath,
                        recommendation=rule.recommendation,
                        cwe_id=rule.cwe_id,
                    )

                    if finding.severity >= self.severity_threshold:
                        result.findings.append(finding)

        # Scan passes if no HIGH or CRITICAL findings
        result.scan_passed = result.critical_count == 0 and result.high_count == 0

        return result

    def scan_file(self, filepath: str) -> ScanResult:
        """Scan a file for security vulnerabilities."""
        try:
            with open(filepath, "r", encoding="utf-8", errors="replace") as f:
                source = f.read()
        except IOError as e:
            result = ScanResult(filepath=filepath)
            result.findings.append(SecurityFinding(
                rule_id="SCAN_ERROR",
                title="Scan Error",
                description=f"Could not read file: {e}",
                severity=Severity.LOW,
                line_number=0,
                line_content="",
                filepath=filepath,
            ))
            return result

        return self.scan(source, filepath)

    def add_rule(self, rule: SecurityRule):
        """Add a custom security rule."""
        self.rules.append(rule)

    def _load_default_rules(self):
        """Load the default set of security scanning rules."""
        self.rules = [
            # SQL Injection
            SecurityRule(
                rule_id="SEC001",
                title="Potential SQL Injection",
                description="String formatting used in SQL query construction. Use parameterized queries instead.",
                pattern=r"""(?:SELECT|INSERT|UPDATE|DELETE|CREATE|DROP|ALTER)\s.*%[sd]""",
                severity=Severity.HIGH,
                recommendation="Use parameterized queries or ORM methods instead of string formatting in SQL.",
                cwe_id="CWE-89",
            ),
            SecurityRule(
                rule_id="SEC002",
                title="SQL Injection via f-string",
                description="f-string used in SQL query. Use parameterized queries.",
                pattern=r"""f['\"].*(?:SELECT|INSERT|UPDATE|DELETE).*\{""",
                severity=Severity.HIGH,
                recommendation="Use parameterized queries instead of f-strings for SQL.",
                cwe_id="CWE-89",
            ),

            # Hardcoded Secrets
            SecurityRule(
                rule_id="SEC003",
                title="Hardcoded Password",
                description="Possible hardcoded password detected.",
                pattern=r"""(?:password|passwd|pwd)\s*=\s*['\"][^'\"]{4,}['\"]""",
                severity=Severity.HIGH,
                recommendation="Use environment variables or a secrets manager for credentials.",
                cwe_id="CWE-798",
            ),
            SecurityRule(
                rule_id="SEC004",
                title="Hardcoded API Key",
                description="Possible hardcoded API key or token.",
                pattern=r"""(?:api_key|apikey|secret_key|access_token|auth_token)\s*=\s*['\"][^'\"]{8,}['\"]""",
                severity=Severity.HIGH,
                recommendation="Store API keys in environment variables or a secrets manager.",
                cwe_id="CWE-798",
            ),

            # Dangerous Functions
            SecurityRule(
                rule_id="SEC005",
                title="Use of eval()",
                description="eval() can execute arbitrary code. Avoid unless absolutely necessary.",
                pattern=r"""\beval\s*\(""",
                severity=Severity.HIGH,
                recommendation="Use ast.literal_eval() for safe evaluation of literals, or avoid eval entirely.",
                cwe_id="CWE-95",
            ),
            SecurityRule(
                rule_id="SEC006",
                title="Use of exec()",
                description="exec() can execute arbitrary code.",
                pattern=r"""\bexec\s*\(""",
                severity=Severity.MEDIUM,
                recommendation="Avoid exec() if possible. If needed, sanitize input thoroughly.",
                cwe_id="CWE-95",
            ),

            # Insecure Deserialization
            SecurityRule(
                rule_id="SEC007",
                title="Insecure Deserialization (pickle)",
                description="pickle.loads() on untrusted data can lead to arbitrary code execution.",
                pattern=r"""pickle\.(?:loads?|Unpickler)\s*\(""",
                severity=Severity.HIGH,
                recommendation="Use JSON or other safe serialization formats for untrusted data.",
                cwe_id="CWE-502",
            ),
            SecurityRule(
                rule_id="SEC008",
                title="Insecure YAML Loading",
                description="yaml.load() without SafeLoader can execute arbitrary code.",
                pattern=r"""yaml\.load\s*\([^)]*(?!Loader\s*=\s*yaml\.SafeLoader)""",
                severity=Severity.MEDIUM,
                recommendation="Use yaml.safe_load() or specify Loader=yaml.SafeLoader.",
                cwe_id="CWE-502",
            ),

            # Path Traversal
            SecurityRule(
                rule_id="SEC009",
                title="Potential Path Traversal",
                description="User input in file path without sanitization.",
                pattern=r"""open\s*\(.*(?:request|input|argv|args)""",
                severity=Severity.MEDIUM,
                recommendation="Validate and sanitize file paths. Use os.path.abspath and check against a whitelist.",
                cwe_id="CWE-22",
            ),

            # Subprocess Shell Injection
            SecurityRule(
                rule_id="SEC010",
                title="Shell Injection Risk",
                description="subprocess with shell=True can allow command injection.",
                pattern=r"""subprocess\.(?:call|run|Popen)\s*\(.*shell\s*=\s*True""",
                severity=Severity.HIGH,
                recommendation="Avoid shell=True. Pass commands as a list of arguments.",
                cwe_id="CWE-78",
            ),

            # Weak Cryptography
            SecurityRule(
                rule_id="SEC011",
                title="Weak Hash Algorithm (MD5)",
                description="MD5 is cryptographically broken. Use SHA-256 or better.",
                pattern=r"""(?:hashlib\.md5|MD5\.new)\s*\(""",
                severity=Severity.MEDIUM,
                recommendation="Use hashlib.sha256() or hashlib.sha3_256() instead.",
                cwe_id="CWE-328",
            ),
            SecurityRule(
                rule_id="SEC012",
                title="Weak Hash Algorithm (SHA1)",
                description="SHA-1 is deprecated for security use. Use SHA-256 or better.",
                pattern=r"""hashlib\.sha1\s*\(""",
                severity=Severity.LOW,
                recommendation="Use hashlib.sha256() or better for security-sensitive hashing.",
                cwe_id="CWE-328",
            ),

            # Debug/Development Artifacts
            SecurityRule(
                rule_id="SEC013",
                title="Debug Mode Enabled",
                description="Debug mode should not be enabled in production.",
                pattern=r"""(?:DEBUG|debug)\s*=\s*True""",
                severity=Severity.LOW,
                recommendation="Ensure debug mode is disabled in production deployments.",
                cwe_id="CWE-489",
            ),

            # Insecure HTTP
            SecurityRule(
                rule_id="SEC014",
                title="Insecure HTTP URL",
                description="HTTP URLs are not encrypted. Use HTTPS instead.",
                pattern=r"""['\"]http://(?!localhost|127\.0\.0\.1|0\.0\.0\.0)""",
                severity=Severity.LOW,
                recommendation="Use HTTPS for all external connections.",
                cwe_id="CWE-319",
            ),

            # Temporary File Security
            SecurityRule(
                rule_id="SEC015",
                title="Insecure Temporary File",
                description="Using mktemp() which is insecure. Use mkstemp() instead.",
                pattern=r"""tempfile\.mktemp\s*\(""",
                severity=Severity.MEDIUM,
                recommendation="Use tempfile.mkstemp() or tempfile.NamedTemporaryFile() instead.",
                cwe_id="CWE-377",
            ),
        ]

    def get_summary(self) -> dict:
        """Get scanner configuration summary."""
        return {
            "total_rules": len(self.rules),
            "severity_threshold": self.severity_threshold.value,
            "rules": [
                {
                    "id": r.rule_id,
                    "title": r.title,
                    "severity": r.severity.value,
                }
                for r in self.rules
            ],
        }
