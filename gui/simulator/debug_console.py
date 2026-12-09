"""Floating Debug Console window that tails scheduler_debug.log."""

import os
import tkinter as tk
from typing import Dict, Optional

from .config import DARK_THEME, LOG_FILE
from .widgets import RoundedButton, RoundedCard


class DebugConsole(tk.Toplevel):
    """Floating window that tails scheduler_debug.log in real time."""

    def __init__(
        self,
        master: tk.Misc,
        ui_font: str,
        mono_font: str,
        theme: Optional[Dict[str, str]] = None,
    ) -> None:
        super().__init__(master)
        t = theme or DARK_THEME
        self.title("Debug Log Viewer")
        self.geometry("920x520")
        self.configure(bg=t["BG"])
        self.resizable(True, True)

        bar = RoundedCard(
            self, outer_bg=t["BG"], card_bg=t["CARD"], border_color=t["BORDER"],
            radius=12, pad_x=14, pad_y=8, auto_height=True,
        )
        bar.pack(fill="x", padx=14, pady=(12, 8))

        tk.Label(
            bar.body,
            text=f"Log file: {LOG_FILE}",
            font=(mono_font, 9),
            bg=t["CARD"],
            fg=t["MUTED"],
        ).pack(side="left")

        RoundedButton(
            bar.body,
            text="Refresh",
            command=self._refresh,
            font=(ui_font, 9, "bold"),
            outer_bg=t["CARD"],
            fill=t["ACCENT"],
            fg=t["ACCENT_FG"],
            hover_fill=t["ACCENT_2"],
            radius=8,
            padx=12,
            pady=5,
        ).pack(side="right", padx=(6, 0))

        RoundedButton(
            bar.body,
            text="Clear",
            command=self._clear,
            font=(ui_font, 9, "bold"),
            outer_bg=t["CARD"],
            fill=t["SURFACE"],
            fg=t["TEXT"],
            hover_fill=t["SURFACE_HOVER"],
            outline=t["BORDER"],
            radius=8,
            padx=12,
            pady=5,
        ).pack(side="right")

        body_card = RoundedCard(
            self, outer_bg=t["BG"], card_bg=t["EDITOR_BG"], border_color=t["BORDER"],
            radius=12, pad_x=10, pad_y=10,
        )
        body_card.pack(fill="both", expand=True, padx=14, pady=(0, 14))

        self._text = tk.Text(
            body_card.body,
            bg=t["EDITOR_BG"],
            fg=t["TEXT_SUB"],
            font=(mono_font, 10),
            relief="flat",
            bd=0,
            wrap="none",
            insertbackground=t["ACCENT"],
            padx=10,
            pady=8,
        )
        sb_y = tk.Scrollbar(body_card.body, command=self._text.yview)
        sb_x = tk.Scrollbar(body_card.body, orient="horizontal", command=self._text.xview)
        self._text.configure(yscrollcommand=sb_y.set, xscrollcommand=sb_x.set)

        sb_y.pack(side="right", fill="y")
        sb_x.pack(side="bottom", fill="x")
        self._text.pack(fill="both", expand=True)

        self._text.tag_config("ERROR", foreground=t["RED"])
        self._text.tag_config("WARNING", foreground=t["AMBER"])
        self._text.tag_config("DEBUG", foreground=t["MUTED"])
        self._text.tag_config("SEP", foreground=t["ACCENT"])
        self._text.tag_config("STDIN", foreground=t["GREEN"])
        self._text.tag_config("STDOUT", foreground=t["INDIGO"])

        self._last_size = -1
        self._refresh()
        self._poll()

    def _clear(self) -> None:
        self._text.configure(state="normal")
        self._text.delete("1.0", "end")
        self._text.configure(state="disabled")
        with open(LOG_FILE, "w", encoding="utf-8"):
            pass
        self._last_size = 0

    def _refresh(self) -> None:
        if not os.path.isfile(LOG_FILE):
            return
        try:
            with open(LOG_FILE, "r", encoding="utf-8", errors="replace") as handle:
                content = handle.read()
        except OSError:
            return

        if len(content) == self._last_size:
            return
        self._last_size = len(content)

        self._text.configure(state="normal")
        self._text.delete("1.0", "end")

        for raw_line in content.splitlines():
            line = raw_line + "\n"
            if "ERROR" in raw_line:
                tag = "ERROR"
            elif "WARNING" in raw_line:
                tag = "WARNING"
            elif "=====" in raw_line:
                tag = "SEP"
            elif "STDIN" in raw_line or ("line " in raw_line and "payload" not in raw_line.lower()):
                tag = "STDIN"
            elif "STDOUT" in raw_line or "stdout" in raw_line or "CPU-SIM" in raw_line:
                tag = "STDOUT"
            else:
                tag = "DEBUG"
            self._text.insert("end", line, tag)

        self._text.see("end")
        self._text.configure(state="disabled")

    def _poll(self) -> None:
        if not self.winfo_exists():
            return
        self._refresh()
        self.after(800, self._poll)
