"""Syntax-highlighted C code editor with synchronized line-number gutter."""

import re
import tkinter as tk
from typing import Dict, Optional

from .config import DARK_THEME

_C_KEYWORDS = (
    "auto", "break", "case", "continue", "default", "do", "else", "enum",
    "extern", "for", "goto", "if", "inline", "register", "restrict", "return",
    "sizeof", "static", "struct", "switch", "typedef", "union", "volatile",
    "while",
)
_C_TYPES = (
    "void", "char", "short", "int", "long", "float", "double", "signed",
    "unsigned", "bool", "size_t", "ssize_t", "int8_t", "int16_t", "int32_t",
    "int64_t", "uint8_t", "uint16_t", "uint32_t", "uint64_t", "pid_t", "FILE",
    "const",
)

_KW_RE = re.compile(r"\b(" + "|".join(_C_KEYWORDS) + r")\b")
_TYPE_RE = re.compile(r"\b(" + "|".join(_C_TYPES) + r")\b")
_PP_RE = re.compile(r"^\s*#.*$", re.MULTILINE)
_NUM_RE = re.compile(r"\b(?:0x[0-9a-fA-F]+|\d+(?:\.\d+)?[uUlLfF]*)\b")
_STR_RE = re.compile(r'"(?:\\.|[^"\\])*"|\'(?:\\.|[^\'\\])*\'')
_FN_RE = re.compile(r"\b([a-zA-Z_][a-zA-Z0-9_]*)\s*(?=\()")
_LINE_CMT_RE = re.compile(r"//[^\n]*")
_BLK_CMT_RE = re.compile(r"/\*[\s\S]*?\*/")


class CCodeEditor(tk.Frame):
    """C source editor with line numbers, auto-indent, and live syntax highlighting."""

    FONT_SIZE = 11

    def __init__(
        self,
        master: tk.Misc,
        mono_font: str,
        theme: Optional[Dict[str, str]] = None,
        height: int = 16,
    ) -> None:
        self._theme = theme or DARK_THEME
        self._mono_font = mono_font
        super().__init__(
            master,
            bg=self._theme["EDITOR_BG"],
            bd=0,
            highlightthickness=0,
        )

        self._hl_job: Optional[str] = None
        self._suppress_modified = False

        self._gutter = tk.Text(
            self,
            width=4,
            padx=8,
            pady=10,
            takefocus=0,
            border=0,
            bd=0,
            highlightthickness=0,
            bg=self._theme["GUTTER_BG"],
            fg=self._theme["MUTED"],
            font=(mono_font, self.FONT_SIZE),
            state="disabled",
            wrap="none",
            cursor="arrow",
        )
        self._gutter.pack(side="left", fill="y")

        self._vsb = tk.Scrollbar(self, orient="vertical", command=self._on_vsb)
        self._vsb.pack(side="right", fill="y")

        self._hsb = tk.Scrollbar(self, orient="horizontal")
        self._hsb.pack(side="bottom", fill="x")

        self._text = tk.Text(
            self,
            height=height,
            padx=12,
            pady=10,
            border=0,
            bd=0,
            highlightthickness=0,
            bg=self._theme["EDITOR_BG"],
            fg=self._theme["TEXT"],
            insertbackground=self._theme["ACCENT"],
            selectbackground=self._theme["SURFACE_HOVER"],
            selectforeground=self._theme["TEXT"],
            font=(mono_font, self.FONT_SIZE),
            wrap="none",
            undo=True,
            maxundo=64,
            yscrollcommand=self._on_text_yscroll,
            xscrollcommand=self._hsb.set,
        )
        self._text.pack(side="left", fill="both", expand=True)
        self._hsb.configure(command=self._text.xview)

        self._configure_tags()

        self._text.bind("<KeyRelease>", self._schedule_update)
        self._text.bind("<<Modified>>", self._on_modified)
        self._text.bind("<Tab>", self._on_tab)
        self._text.bind("<Return>", self._on_return)
        self._text.bind("<KP_Enter>", self._on_return)
        for seq in ("<MouseWheel>", "<Button-4>", "<Button-5>"):
            self._text.bind(seq, self._sync_gutter_scroll)
            self._gutter.bind(seq, self._forward_wheel_to_text)

    def _configure_tags(self) -> None:
        t = self._theme
        self._text.tag_configure(
            "KW", foreground=t["SYN_KW"], font=(self._mono_font, self.FONT_SIZE, "bold")
        )
        self._text.tag_configure("TYPE", foreground=t["SYN_TYPE"])
        self._text.tag_configure("PP", foreground=t["SYN_PP"])
        self._text.tag_configure("FN", foreground=t["SYN_FN"])
        self._text.tag_configure("NUM", foreground=t["SYN_NUM"])
        self._text.tag_configure("STR", foreground=t["SYN_STR"])
        self._text.tag_configure(
            "CMT", foreground=t["SYN_CMT"], font=(self._mono_font, self.FONT_SIZE, "italic")
        )

        self._text.tag_raise("NUM")
        self._text.tag_raise("TYPE")
        self._text.tag_raise("KW")
        self._text.tag_raise("PP")
        self._text.tag_raise("STR")
        self._text.tag_raise("CMT")

    def apply_theme(self, theme: Dict[str, str]) -> None:
        self._theme = theme
        self.configure(bg=theme["EDITOR_BG"])
        self._gutter.configure(bg=theme["GUTTER_BG"], fg=theme["MUTED"])
        self._text.configure(
            bg=theme["EDITOR_BG"],
            fg=theme["TEXT"],
            insertbackground=theme["ACCENT"],
            selectbackground=theme["SURFACE_HOVER"],
            selectforeground=theme["TEXT"],
        )
        self._configure_tags()
        self._highlight()

    def get_code(self) -> str:
        return self._text.get("1.0", "end-1c")

    def set_code(self, code: str) -> None:
        """Replace editor contents cleanly without leaking pending highlight/modified events."""
        if self._hl_job is not None:
            try:
                self.after_cancel(self._hl_job)
            except tk.TclError:
                pass
            self._hl_job = None

        self._suppress_modified = True
        try:
            self._text.delete("1.0", "end")
            self._text.insert("1.0", code)
            self._text.edit_reset()
            self._text.edit_modified(False)
        finally:
            self._suppress_modified = False

        self._text.yview_moveto(0.0)
        self._text.xview_moveto(0.0)
        self._update_gutter()
        self._highlight()

    def _on_vsb(self, *args) -> None:
        self._text.yview(*args)
        self._gutter.yview(*args)

    def _on_text_yscroll(self, first: str, last: str) -> None:
        self._vsb.set(first, last)
        self._gutter.yview_moveto(first)

    def _sync_gutter_scroll(self, _event=None) -> None:
        self.after_idle(self._align_gutter_idle)

    def _align_gutter_idle(self) -> None:
        if self.winfo_exists():
            self._gutter.yview_moveto(self._text.yview()[0])

    def _forward_wheel_to_text(self, event: tk.Event) -> str:
        if event.num == 4:
            self._text.yview_scroll(-3, "units")
        elif event.num == 5:
            self._text.yview_scroll(3, "units")
        elif event.delta:
            self._text.yview_scroll(int(-1 * (event.delta / 120)) * 3, "units")
        self._sync_gutter_scroll()
        return "break"

    def _on_tab(self, _event: tk.Event) -> str:
        self._text.insert("insert", "    ")
        return "break"

    def _on_return(self, _event: tk.Event) -> str:
        line_start = self._text.index("insert linestart")
        line_text = self._text.get(line_start, "insert")
        indent = re.match(r"^\s*", line_text).group(0)  # type: ignore[union-attr]
        if line_text.rstrip().endswith("{"):
            indent += "    "
        self._text.insert("insert", "\n" + indent)
        self._text.see("insert")
        self._schedule_update()
        return "break"

    def _on_modified(self, _event=None) -> None:
        if self._suppress_modified:
            self._text.edit_modified(False)
            return
        if self._text.edit_modified():
            self._text.edit_modified(False)
            self._schedule_update()

    def _schedule_update(self, _event=None) -> None:
        if not self.winfo_exists():
            return
        self._update_gutter()
        if self._hl_job is not None:
            try:
                self.after_cancel(self._hl_job)
            except tk.TclError:
                pass
        self._hl_job = self.after(120, self._highlight)

    def _update_gutter(self) -> None:
        total_lines = int(self._text.index("end-1c").split(".")[0])
        nums = "\n".join(str(i) for i in range(1, total_lines + 1))
        width = max(3, len(str(total_lines)) + 1)
        self._gutter.configure(state="normal", width=width)
        self._gutter.delete("1.0", "end")
        self._gutter.insert("1.0", nums)
        self._gutter.configure(state="disabled")
        self._gutter.yview_moveto(self._text.yview()[0])

    def _highlight(self) -> None:
        self._hl_job = None
        if not self.winfo_exists():
            return
        code = self.get_code()
        for tag in ("KW", "TYPE", "PP", "FN", "NUM", "STR", "CMT"):
            self._text.tag_remove(tag, "1.0", "end")

        patterns = (
            ("FN", _FN_RE, 1),
            ("NUM", _NUM_RE, 0),
            ("TYPE", _TYPE_RE, 1),
            ("KW", _KW_RE, 1),
            ("PP", _PP_RE, 0),
            ("STR", _STR_RE, 0),
            ("CMT", _LINE_CMT_RE, 0),
            ("CMT", _BLK_CMT_RE, 0),
        )
        for tag, regex, grp in patterns:
            for m in regex.finditer(code):
                s, e = m.span(grp)
                self._text.tag_add(tag, f"1.0+{s}c", f"1.0+{e}c")
