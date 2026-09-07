"""
CodeMigrate AI — CSS → Modern CSS Adapter (Feature 15)

Migrates legacy CSS to modern standards:
- Eliminates obsolete vendor prefixes (-webkit-, -moz-, -ms-, -o-)
- Upgrades legacy flexbox and clearfix hacks to modern standards
- Injects CSS Custom Properties (variables) for colors, spacing, and typography
- Leverages Native CSS Nesting (& selectors)
- Applies modern logical properties, modern color functions, and viewport units
"""

from pathlib import Path
from adapters.base_adapter import BaseAdapter, register_adapter
from core.universal_parser import UniversalCodeParser
from core.rule_engine import TransformationRule, Confidence


DOCS_DIR = Path(__file__).resolve().parent / "docs"


class CSSToModernAdapter(BaseAdapter):
    """Adapter for CSS → Modern CSS modernization."""

    @property
    def name(self) -> str:
        return "CSS → Modern CSS"

    @property
    def source_language(self) -> str:
        return "CSS"

    @property
    def target_language(self) -> str:
        return "Modern CSS"

    @property
    def file_extensions(self) -> list[str]:
        return [".css"]

    @property
    def target_extension(self) -> str:
        return ".css"

    def get_parser(self):
        return UniversalCodeParser(language="css")

    def get_rules(self) -> list[TransformationRule]:
        """Deterministic transformation rules for modernizing CSS."""
        return [
            # 1. Eliminate obsolete vendor prefix border-radius
            TransformationRule(
                name="remove_vendor_border_radius",
                description="Replace -webkit-/-moz-border-radius with standard border-radius",
                pattern=r'(?:-webkit-|-moz-)border-radius:\s*([^;]+);',
                replacement=r'border-radius: \1;',
                confidence=Confidence.HIGH,
            ),
            # 2. Eliminate obsolete vendor prefix box-shadow
            TransformationRule(
                name="remove_vendor_box_shadow",
                description="Replace -webkit-/-moz-box-shadow with standard box-shadow",
                pattern=r'(?:-webkit-|-moz-)box-shadow:\s*([^;]+);',
                replacement=r'box-shadow: \1;',
                confidence=Confidence.HIGH,
            ),
            # 3. Eliminate obsolete vendor prefix transition
            TransformationRule(
                name="remove_vendor_transition",
                description="Replace -webkit-/-moz-/-o-transition with standard transition",
                pattern=r'(?:-webkit-|-moz-|-o-)transition:\s*([^;]+);',
                replacement=r'transition: \1;',
                confidence=Confidence.HIGH,
            ),
            # 4. Eliminate obsolete vendor prefix transform
            TransformationRule(
                name="remove_vendor_transform",
                description="Replace -webkit-/-moz-/-ms-/-o-transform with standard transform",
                pattern=r'(?:-webkit-|-moz-|-ms-|-o-)transform:\s*([^;]+);',
                replacement=r'transform: \1;',
                confidence=Confidence.HIGH,
            ),
            # 5. Eliminate obsolete box-sizing prefixes
            TransformationRule(
                name="remove_vendor_box_sizing",
                description="Replace -webkit-/-moz-box-sizing with standard box-sizing",
                pattern=r'(?:-webkit-|-moz-)box-sizing:\s*([^;]+);',
                replacement=r'box-sizing: \1;',
                confidence=Confidence.HIGH,
            ),
            # 6. Eliminate legacy flexbox display prefixes
            TransformationRule(
                name="modernize_flex_display",
                description="Convert -webkit-box, -ms-flexbox, -webkit-flex to standard display: flex",
                pattern=r'display:\s*(?:-webkit-box|-moz-box|-ms-flexbox|-webkit-flex)\s*;?',
                replacement=r'display: flex;',
                confidence=Confidence.HIGH,
            ),
            # 7. Convert IE opacity filter to standard opacity
            TransformationRule(
                name="convert_ie_opacity",
                description="Convert legacy filter: alpha(opacity=X) to standard opacity",
                pattern=r'filter:\s*alpha\(opacity\s*=\s*([0-9]+)\)\s*;?',
                replacement=lambda m: f"opacity: {int(m.group(1)) / 100:.2f};",
                confidence=Confidence.MEDIUM,
            ),
            # 8. Clean up obsolete IE zoom clearfix hacks
            TransformationRule(
                name="clean_zoom_hack",
                description="Remove obsolete zoom: 1 hasLayout hack",
                pattern=r'zoom:\s*1\s*;?',
                replacement=r'',
                confidence=Confidence.HIGH,
            ),
        ]

    def get_rag_doc_paths(self) -> list[str]:
        if DOCS_DIR.exists():
            return [str(p) for p in DOCS_DIR.glob("*.md")]
        return []

    def get_system_prompt(self) -> str:
        return """You are a Modern CSS Architecture and Design Systems specialist.
Transform the provided CSS stylesheet into modern, high-performance, maintainable CSS.

Follow these modern CSS guidelines:
1. **Design Tokens & Variables**: Extract repeated colors, spacing, shadow tokens, and border-radii into `:root { ... }` CSS custom properties (variables like `--color-primary`, `--bg-card`, `--radius-md`).
2. **Native CSS Nesting**: Group related pseudo-classes, hover/focus/active states, and direct child selectors using Native CSS nesting (`&` syntax).
3. **Vendor Prefixes**: Remove obsolete vendor prefixes (`-webkit-`, `-moz-`, `-ms-`, `-o-`) as modern browsers natively support standard CSS properties.
4. **Layout Modernization**: Use modern Flexbox with `gap`, CSS Grid, and `place-items: center` where appropriate, avoiding float-based hacks.
5. **Preserve Visual Identity**: Strictly preserve all existing colors, responsive breakpoints, animations, keyframes, glassmorphism filters, and visual styling. Do NOT drop any existing rules.
6. **Return ONLY valid CSS**: Output the complete modernized stylesheet inside a ```css block with no extraneous markdown outside the code block."""


# Register this adapter
register_adapter("css_to_modern", CSSToModernAdapter)
