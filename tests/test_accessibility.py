"""Guardie statiche di accessibilità sul foglio di stile."""

from __future__ import annotations

import re
from pathlib import Path

STYLE = Path(__file__).resolve().parents[1] / "src" / "wikimeet" / "site" / "style.css"
TOKEN = re.compile(r"--([a-z0-9-]+):\s*(#[0-9a-fA-F]{6});")
PAIRS = [
    ("testo", "sfondo"),
    ("testo", "superficie"),
    ("tenue", "sfondo"),
    ("accento", "sfondo"),
    ("accento", "superficie"),
    ("allarme", "sfondo"),
    ("avviso-testo", "avviso-sfondo"),
]


def _tokens(block: str) -> dict[str, str]:
    return dict(TOKEN.findall(block))


def _luminance(color: str) -> float:
    value = color.lstrip("#")
    channels = [int(value[index : index + 2], 16) / 255 for index in (0, 2, 4)]

    def linear(channel: float) -> float:
        return channel / 12.92 if channel <= 0.04045 else ((channel + 0.055) / 1.055) ** 2.4

    red, green, blue = (linear(channel) for channel in channels)
    return 0.2126 * red + 0.7152 * green + 0.0722 * blue


def _ratio(first: str, second: str) -> float:
    high, low = sorted((_luminance(first), _luminance(second)), reverse=True)
    return (high + 0.05) / (low + 0.05)


def test_contrast_is_at_least_aa_in_both_themes():
    text = STYLE.read_text(encoding="utf-8")
    light_block, dark_block = text.split("@media (prefers-color-scheme: dark)", 1)
    light = _tokens(light_block)
    dark = _tokens(dark_block)
    for theme, tokens in (("chiaro", light), ("scuro", dark)):
        for foreground, background in PAIRS:
            value = _ratio(tokens[foreground], tokens[background])
            assert value >= 4.5, f"{theme}: {foreground} su {background} = {value:.2f}"


def test_style_keeps_focus_dark_mode_print_and_underlined_links():
    text = STYLE.read_text(encoding="utf-8")
    assert ":focus-visible" in text
    assert "prefers-color-scheme: dark" in text
    assert "@media print" in text
    assert "text-decoration: underline" in text
    assert "font: 1rem" in text
