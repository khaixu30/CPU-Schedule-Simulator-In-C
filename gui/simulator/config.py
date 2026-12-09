"""Configuration, repository paths, logging, dual themes, and font resolution."""

import logging
import os
import sys
import tkinter as tk
from tkinter import font as tkfont
from typing import Dict, List, Tuple

# ─── Paths ──────────────────────────────────────────────────────────
PACKAGE_DIR = os.path.dirname(os.path.abspath(__file__))
GUI_DIR     = os.path.dirname(PACKAGE_DIR)
ROOT_DIR    = os.path.dirname(GUI_DIR)

CORE_DIR    = os.path.join(ROOT_DIR, "core")
EXE_NAME    = "scheduler.exe" if sys.platform.startswith("win") else "scheduler"
C_EXE       = os.path.join(CORE_DIR, "build", EXE_NAME)

LOG_DIR     = os.path.join(ROOT_DIR, "logs")
os.makedirs(LOG_DIR, exist_ok=True)
LOG_FILE    = os.path.join(LOG_DIR, "scheduler_debug.log")

MAX_PROC        = 20  # Must match MAX_PROC in core/include/scheduler.h
DEFAULT_QUANTUM = 2   # Must match DEFAULT_QUANTUM in core/src/main.c

# ─── Logging ────────────────────────────────────────────────────────
logging.basicConfig(
    filename=LOG_FILE,
    filemode="w",
    level=logging.DEBUG,
    format="%(asctime)s  %(levelname)-8s  %(message)s",
    datefmt="%H:%M:%S",
)
log = logging.getLogger("scheduler")


def log_sep(title: str = "") -> None:
    """Write a visual separator line to the debug log."""
    log.debug("=" * 60 + (f"  {title}" if title else ""))


# ─── Calm, High-Readability Dual Theme Palettes ─────────────────────
DARK_THEME: Dict[str, str] = {
    "name":          "dark",
    "BG":            "#111827",
    "BG_ALT":        "#161F30",
    "CARD":          "#1B2436",
    "SURFACE":       "#243148",
    "SURFACE_HOVER": "#2E3E5B",
    "BORDER":        "#2F3E58",
    "BORDER_BRIGHT": "#44587A",
    "GRID":          "#27344A",
    "TEXT":          "#F8FAFC",
    "TEXT_SUB":      "#CBD5E1",
    "MUTED":         "#94A3B8",
    "ACCENT":        "#38BDF8",
    "ACCENT_2":      "#0EA5E9",
    "ACCENT_FG":     "#0B1320",
    "ACCENT_SOFT":   "#1A3550",
    "BLUE":          "#60A5FA",
    "BLUE2":         "#3B82F6",
    "BLUE_L":        "#1E293B",
    "BLUE_SOFT":     "#60A5FA",
    "INDIGO":        "#818CF8",
    "GREEN":         "#34D399",
    "GREEN_BG":      "#13322B",
    "AMBER":         "#FBBF24",
    "AMBER_BG":      "#352A14",
    "RED":           "#FB7185",
    "RED_BG":        "#3B1825",
    "IDLE_FILL":     "#253248",
    "IO_FILL":       "#312E81",
    "CS_FILL":       "#FBBF24",
    "EDITOR_BG":     "#141C2B",
    "GUTTER_BG":     "#182234",
    "SYN_KW":        "#C084FC",
    "SYN_TYPE":      "#38BDF8",
    "SYN_PP":        "#F472B6",
    "SYN_STR":       "#34D399",
    "SYN_NUM":       "#FBBF24",
    "SYN_CMT":       "#74869E",
    "SYN_FN":        "#60A5FA",
}

LIGHT_THEME: Dict[str, str] = {
    "name":          "light",
    "BG":            "#F3F6FB",
    "BG_ALT":        "#E8EEF6",
    "CARD":          "#FFFFFF",
    "SURFACE":       "#EEF2F7",
    "SURFACE_HOVER": "#E2E8F0",
    "BORDER":        "#D5DEE9",
    "BORDER_BRIGHT": "#B6C4D6",
    "GRID":          "#E5EBF2",
    "TEXT":          "#0F172A",
    "TEXT_SUB":      "#334155",
    "MUTED":         "#64748B",
    "ACCENT":        "#2563EB",
    "ACCENT_2":      "#1D4ED8",
    "ACCENT_FG":     "#FFFFFF",
    "ACCENT_SOFT":   "#DBEAFE",
    "BLUE":          "#2563EB",
    "BLUE2":         "#1D4ED8",
    "BLUE_L":        "#EFF6FF",
    "BLUE_SOFT":     "#93C5FD",
    "INDIGO":        "#4F46E5",
    "GREEN":         "#059669",
    "GREEN_BG":      "#D1FAE5",
    "AMBER":         "#D97706",
    "AMBER_BG":      "#FEF3C7",
    "RED":           "#E11D48",
    "RED_BG":        "#FFE4E6",
    "IDLE_FILL":     "#E2E8F0",
    "IO_FILL":       "#C7D2FE",
    "CS_FILL":       "#F59E0B",
    "EDITOR_BG":     "#F8FAFC",
    "GUTTER_BG":     "#F1F5F9",
    "SYN_KW":        "#7C3AED",
    "SYN_TYPE":      "#0284C7",
    "SYN_PP":        "#DB2777",
    "SYN_STR":       "#059669",
    "SYN_NUM":       "#D97706",
    "SYN_CMT":       "#94A3B8",
    "SYN_FN":        "#2563EB",
}

ALGO_COLORS: Dict[str, str] = {
    "FCFS":     "#38BDF8",
    "SJF":      "#2DD4BF",
    "PRIORITY": "#A78BFA",
    "SRTF":     "#FBBF24",
    "RR":       "#34D399",
}

ALGO_FLAGS: Dict[str, str] = {
    "FCFS":     "1",
    "SJF":      "2",
    "PRIORITY": "3",
    "SRTF":     "4",
    "RR":       "5",
}

ALGO_ORDER: List[str] = ["FCFS", "SJF", "PRIORITY", "SRTF", "RR"]

ALGO_SHORT: Dict[str, str] = {
    "FCFS":     "FCFS",
    "SJF":      "SJF",
    "PRIORITY": "Priority",
    "SRTF":     "SRTF",
    "RR":       "RR",
}

ALGO_FULL: Dict[str, str] = {
    "FCFS":     "First-Come First-Served",
    "SJF":      "Shortest Job First",
    "PRIORITY": "Priority (Non-Preemptive)",
    "SRTF":     "Shortest Remaining Time",
    "RR":       "Round Robin",
}

GANTT_PALETTE: List[str] = [
    "#38BDF8", "#818CF8", "#34D399", "#FBBF24", "#FB7185",
    "#2DD4BF", "#A78BFA", "#F472B6", "#A3E635", "#FB923C",
]


# ─── Linux-Safe Font Resolution ─────────────────────────────────────
def resolve_fonts(root: tk.Misc) -> Tuple[str, str]:
    """Pick clean sans-serif and monospace font families available on the system."""
    available = set(tkfont.families(root))

    sans_candidates = (
        "IBM Plex Sans",
        "Adwaita Sans",
        "Noto Sans",
        "DejaVu Sans",
        "Liberation Sans",
        "Ubuntu",
        "Helvetica",
        "Arial",
    )
    mono_candidates = (
        "JetBrains Mono",
        "IBM Plex Mono",
        "Adwaita Mono",
        "Hack",
        "DejaVu Sans Mono",
        "Liberation Mono",
        "Noto Sans Mono",
        "Ubuntu Mono",
        "Courier New",
    )

    ui_font = next((f for f in sans_candidates if f in available), "TkDefaultFont")
    mono_font = next((f for f in mono_candidates if f in available), "TkFixedFont")
    return ui_font, mono_font
