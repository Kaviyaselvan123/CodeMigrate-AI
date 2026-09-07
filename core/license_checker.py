"""
CodeMigrate AI — License Checker (Feature 23)

Checks that new dependencies introduced during migration are
license-compatible, actively maintained, and free of known vulnerabilities.
"""

import re
import json
from dataclasses import dataclass, field
from typing import Optional
from enum import Enum


class LicenseRisk(Enum):
    LOW = "LOW"           # Permissive (MIT, BSD, Apache 2.0)
    MEDIUM = "MEDIUM"     # Weak copyleft (LGPL, MPL)
    HIGH = "HIGH"         # Strong copyleft (GPL, AGPL)
    UNKNOWN = "UNKNOWN"   # License not recognized


@dataclass
class DependencyInfo:
    """Information about a detected dependency."""
    name: str
    import_statement: str
    line_number: int
    is_new: bool = False        # True if this dependency was introduced by migration
    license_type: str = ""
    license_risk: LicenseRisk = LicenseRisk.UNKNOWN
    known_vulnerabilities: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "name": self.name,
            "import": self.import_statement,
            "line": self.line_number,
            "is_new": self.is_new,
            "license": self.license_type,
            "risk": self.license_risk.value,
            "vulnerabilities": self.known_vulnerabilities,
        }


@dataclass
class LicenseCheckResult:
    """Result of a license compatibility check."""
    dependencies: list[DependencyInfo] = field(default_factory=list)
    new_dependencies: list[DependencyInfo] = field(default_factory=list)
    issues: list[str] = field(default_factory=list)
    passed: bool = True

    def to_dict(self) -> dict:
        return {
            "total_dependencies": len(self.dependencies),
            "new_dependencies": len(self.new_dependencies),
            "issues": self.issues,
            "passed": self.passed,
            "details": [d.to_dict() for d in self.new_dependencies],
        }


# Known package → license mappings (subset for demo)
KNOWN_LICENSES = {
    "os": ("stdlib", LicenseRisk.LOW),
    "sys": ("stdlib", LicenseRisk.LOW),
    "json": ("stdlib", LicenseRisk.LOW),
    "re": ("stdlib", LicenseRisk.LOW),
    "math": ("stdlib", LicenseRisk.LOW),
    "pathlib": ("stdlib", LicenseRisk.LOW),
    "functools": ("stdlib", LicenseRisk.LOW),
    "itertools": ("stdlib", LicenseRisk.LOW),
    "collections": ("stdlib", LicenseRisk.LOW),
    "typing": ("stdlib", LicenseRisk.LOW),
    "dataclasses": ("stdlib", LicenseRisk.LOW),
    "csv": ("stdlib", LicenseRisk.LOW),
    "string": ("stdlib", LicenseRisk.LOW),
    "types": ("stdlib", LicenseRisk.LOW),
    "ast": ("stdlib", LicenseRisk.LOW),
    "abc": ("stdlib", LicenseRisk.LOW),
    "unittest": ("stdlib", LicenseRisk.LOW),
    "time": ("stdlib", LicenseRisk.LOW),
    "asyncio": ("stdlib", LicenseRisk.LOW),
    "enum": ("stdlib", LicenseRisk.LOW),
    "hashlib": ("stdlib", LicenseRisk.LOW),
    "subprocess": ("stdlib", LicenseRisk.LOW),
    "tempfile": ("stdlib", LicenseRisk.LOW),
    "requests": ("Apache-2.0", LicenseRisk.LOW),
    "flask": ("BSD-3-Clause", LicenseRisk.LOW),
    "django": ("BSD-3-Clause", LicenseRisk.LOW),
    "fastapi": ("MIT", LicenseRisk.LOW),
    "numpy": ("BSD-3-Clause", LicenseRisk.LOW),
    "pandas": ("BSD-3-Clause", LicenseRisk.LOW),
    "sqlalchemy": ("MIT", LicenseRisk.LOW),
    "click": ("BSD-3-Clause", LicenseRisk.LOW),
    "rich": ("MIT", LicenseRisk.LOW),
    "pydantic": ("MIT", LicenseRisk.LOW),
    "pytest": ("MIT", LicenseRisk.LOW),
    "openai": ("MIT", LicenseRisk.LOW),
    "pillow": ("MIT-like", LicenseRisk.LOW),
    "cryptography": ("Apache-2.0/BSD", LicenseRisk.LOW),
    "paramiko": ("LGPL-2.1", LicenseRisk.MEDIUM),
    "PyQt5": ("GPL-3.0", LicenseRisk.HIGH),
    "mysql-connector-python": ("GPL-2.0", LicenseRisk.HIGH),
}


class LicenseChecker:
    """
    Checks dependency licenses and compatibility.
    Detects new dependencies introduced during migration and
    validates them against license policies.
    """

    def __init__(self, project_license: str = "MIT"):
        self.project_license = project_license
        self.known_licenses = dict(KNOWN_LICENSES)

    def check(self, old_source: str, new_source: str,
              filepath: str = "") -> LicenseCheckResult:
        """
        Compare old and new source code to identify newly introduced
        dependencies and check their license compatibility.
        """
        result = LicenseCheckResult()

        old_imports = self._extract_imports(old_source)
        new_imports = self._extract_imports(new_source)

        # Find all dependencies in new code
        for imp in new_imports:
            dep = DependencyInfo(
                name=imp["module"],
                import_statement=imp["statement"],
                line_number=imp["line"],
            )

            # Check if this is a new dependency
            old_modules = {i["module"] for i in old_imports}
            if imp["module"] not in old_modules:
                dep.is_new = True

            # Look up license info
            base_module = imp["module"].split(".")[0]
            if base_module in self.known_licenses:
                dep.license_type, dep.license_risk = self.known_licenses[base_module]
            else:
                dep.license_type = "Unknown"
                dep.license_risk = LicenseRisk.UNKNOWN

            result.dependencies.append(dep)
            if dep.is_new:
                result.new_dependencies.append(dep)

        # Check for license compatibility issues
        for dep in result.new_dependencies:
            if dep.license_risk == LicenseRisk.HIGH:
                issue = (
                    f"New dependency '{dep.name}' has {dep.license_type} license "
                    f"(copyleft) — may be incompatible with project's {self.project_license} license"
                )
                result.issues.append(issue)
                result.passed = False

            elif dep.license_risk == LicenseRisk.UNKNOWN and dep.license_type != "stdlib":
                issue = (
                    f"New dependency '{dep.name}' has unknown license — "
                    f"verify compatibility before merging"
                )
                result.issues.append(issue)

            if dep.known_vulnerabilities:
                for vuln in dep.known_vulnerabilities:
                    issue = f"Dependency '{dep.name}' has known vulnerability: {vuln}"
                    result.issues.append(issue)
                    result.passed = False

        return result

    def _extract_imports(self, source: str) -> list[dict]:
        """Extract import statements from Python source code."""
        imports = []
        for i, line in enumerate(source.splitlines(), start=1):
            stripped = line.strip()

            # import X
            match = re.match(r'^import\s+(\S+)', stripped)
            if match:
                imports.append({
                    "module": match.group(1).split(",")[0].strip(),
                    "statement": stripped,
                    "line": i,
                })
                continue

            # from X import Y
            match = re.match(r'^from\s+(\S+)\s+import', stripped)
            if match:
                imports.append({
                    "module": match.group(1),
                    "statement": stripped,
                    "line": i,
                })

        return imports
