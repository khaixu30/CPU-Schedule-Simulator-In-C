"""Warm monochrome palette: charcoal #383835 and off-white #e1dbd4."""

INK = "#383835"
PAPER = "#e1dbd4"

DARK = {
    "BG": "#31312e", "CARD": INK, "SURFACE": "#43433f",
    "SURFACE_HOVER": "#4f4f4a", "BORDER": "#5a5952", "EDITOR_BG": "#2e2e2b",
    "TEXT": PAPER, "TEXT_SUB": "#cbc5be", "MUTED": "#a8a39c",
    "ACCENT": PAPER, "ACCENT_2": "#cfc8c0", "ACCENT_FG": INK,
    "ACCENT_SOFT": "#55544e", "INDIGO": "#bdb7af",
    # Status colors keep a faint tint so errors and success stay readable
    "GREEN": "#a9bd9f", "GREEN_BG": "#434a3f",
    "RED": "#d9a097", "RED_BG": "#4d403d",
    "AMBER": "#d3bc85", "AMBER_BG": "#4b4637",
}

LIGHT = {
    "BG": "#d6d0c9", "CARD": PAPER, "SURFACE": "#d3ccc4",
    "SURFACE_HOVER": "#c6bfb6", "BORDER": "#b7b0a6", "EDITOR_BG": "#e7e2dc",
    "TEXT": INK, "TEXT_SUB": "#4a4a46", "MUTED": "#5f5d57",
    "ACCENT": INK, "ACCENT_2": "#4c4c48", "ACCENT_FG": PAPER,
    "ACCENT_SOFT": "#cbc4bb", "INDIGO": "#55554f",
    "GREEN": "#46583d", "GREEN_BG": "#cdd0bf",
    "RED": "#843f36", "RED_BG": "#dcc3ba",
    "AMBER": "#6b5419", "AMBER_BG": "#dbcdae",
}

# Muted tints, so the five algorithms can still be told apart in charts
ALGO_TINTS = ["#8fa08a", "#8a9bab", "#b08d7a", "#b3a06f", "#a28ea0"]


def _to_mono(color: str) -> str:
    """Map any other #rrggbb color onto the ink-to-paper ramp by brightness."""
    r, g, b = (int(color[i:i + 2], 16) for i in (1, 3, 5))
    lum = (0.299 * r + 0.587 * g + 0.114 * b) / 255
    mix = min(1.0, max(0.0, (lum - 0.1) / 0.8))
    lo = (int(INK[i:i + 2], 16) for i in (1, 3, 5))
    hi = (int(PAPER[i:i + 2], 16) for i in (1, 3, 5))
    return "#" + "".join(f"{round(a + (z - a) * mix):02x}" for a, z in zip(lo, hi))


def apply(dark: dict, light: dict, algo_colors: dict) -> None:
    """Recolor the existing dicts in place, so every importer sees the change."""
    for theme, palette in ((dark, DARK), (light, LIGHT)):
        for key, value in list(theme.items()):
            if (key not in palette and isinstance(value, str)
                    and len(value) == 7 and value.startswith("#")):
                theme[key] = _to_mono(value)
        theme.update(palette)
    for i, algo in enumerate(list(algo_colors)):
        algo_colors[algo] = ALGO_TINTS[i % len(ALGO_TINTS)]