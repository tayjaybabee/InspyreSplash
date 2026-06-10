"""Font loading helpers for splash typography layers."""

from pathlib import Path

from PySide6.QtGui import QFont, QFontDatabase

from inspyre_splash.paths import require_file


def load_font_family(font_path: str | Path) -> str:
    """Load a custom TTF/OTF font and return its first registered family."""
    resolved = require_file(font_path, 'font')
    font_id = QFontDatabase.addApplicationFont(str(resolved))
    if font_id < 0:
        msg = f'Could not load font: {resolved}'
        raise ValueError(msg)

    families = QFontDatabase.applicationFontFamilies(font_id)
    if not families:
        msg = f'Loaded font did not expose a family name: {resolved}'
        raise ValueError(msg)
    return families[0]


def build_font(
    *,
    font_family: str,
    font_size: int,
    weight: int | QFont.Weight = QFont.Weight.Normal,
    custom_font_path: str | Path | None = None,
) -> QFont:
    """Build a QFont, optionally loading a custom font first."""
    family = load_font_family(custom_font_path) if custom_font_path else font_family
    font = QFont(family, font_size)
    font.setWeight(weight if isinstance(weight, QFont.Weight) else QFont.Weight(weight))
    return font

