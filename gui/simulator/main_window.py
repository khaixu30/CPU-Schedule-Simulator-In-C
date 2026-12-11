# """Main desktop application window for the CPU Scheduling Simulator."""

# import os
# import queue
# import re
# import threading
# import tkinter as tk
# from tkinter import filedialog, messagebox, ttk
# import traceback
# from typing import Dict, List, Optional, Tuple

# from .backend import run_cpu_sim
# from .c_profiler import CompileError, profile_c_program, profile_multi_c_programs
# from .charts import (
#     draw_compare_chart,
#     draw_cpu_core_canvas,
#     draw_gantt_chart,
#     draw_instruction_mix_chart,
#     draw_placeholder,
#     draw_single_chart,
# )
# from .code_editor import CCodeEditor
# from .config import (
#     ALGO_COLORS,
#     ALGO_FULL,
#     ALGO_ORDER,
#     ALGO_SHORT,
#     C_EXE,
#     DARK_THEME,
#     DEFAULT_QUANTUM,
#     LIGHT_THEME,
#     LOG_FILE,
#     MAX_PROC,
#     log,
#     resolve_fonts,
# )
# from .debug_console import DebugConsole
# from .models import (
#     C_PRESETS,
#     MULTI_C_PRESETS,
#     BurstProcess,
#     CProfileReport,
#     CpuSimResult,
# )
# from .widgets import RoundedButton, RoundedCard, draw_rounded_rect


# class SchedulerApp(tk.Tk):
#     """Main desktop workstation for simulating real C programs & CPU scheduling."""

#     def __init__(self) -> None:
#         super().__init__()
#         self.title("CPU Scheduling Simulator")

#         sw = self.winfo_screenwidth()
#         sh = self.winfo_screenheight()
#         win_w = min(1560, max(1220, sw - 80))
#         win_h = min(940, max(780, sh - 80))
#         pos_x = max(0, (sw - win_w) // 2)
#         pos_y = max(0, (sh - win_h) // 2)
#         self.geometry(f"{win_w}x{win_h}+{pos_x}+{pos_y}")
#         self.minsize(1160, 740)

#         self._ui_font, self._mono_font = resolve_fonts(self)
#         self._theme_name = "dark"
#         self._t: Dict[str, str] = DARK_THEME

#         # Persistent Workspace State
#         self._workspace = tk.StringVar(value="c_studio")  # "c_studio" | "manual"
#         self._c_submode = tk.StringVar(value="single_c")  # "single_c" | "multi_c"
#         self._manual_mode = tk.StringVar(value="compare")  # "single" | "compare"
#         self._manual_algo = tk.StringVar(value="FCFS")
#         self._opt_level = tk.StringVar(value="-O0")
#         self._tick_scale_var = tk.StringVar(value="Auto")
#         self._quantum_var = tk.StringVar(value=str(DEFAULT_QUANTUM))
#         self._cs_cost_var = tk.StringVar(value="1")

#         self._preset_name = tk.StringVar(value="Convoy Effect (fork)")
#         self._single_c_code = C_PRESETS["Convoy Effect (fork)"]
#         self._multi_c_items: List[Dict[str, object]] = [
#             {"name": n, "arrival": a, "priority": p, "code": c}
#             for n, a, p, c in MULTI_C_PRESETS
#         ]
#         self._multi_selected_idx = 0
#         self._loading_multi_meta = False

#         self._manual_data: List[Tuple[str, str, str, str, str]] = [
#             ("1", "0", "8", "3", "0"),
#             ("2", "1", "4", "1", "2"),
#             ("3", "2", "2", "0", "0"),
#             ("4", "3", "5", "2", "3"),
#             ("5", "4", "3", "4", "0"),
#         ]
#         self._manual_rows: List[List[tk.Entry]] = []

#         # Simulation & Profiler Results
#         self._profile_report: Optional[CProfileReport] = None
#         self._sim_results: Dict[str, CpuSimResult] = {}
#         self._right_tab = "compare"   # "compare" | "cpu_lab" | "telemetry"
#         self._drawer_tab = "stdout"   # "stdout" | "bursts" | "asm"
#         self._live_algo = tk.StringVar(value="SRTF")
#         self._live_tick = 0
#         self._playing = False
#         self._play_job: Optional[str] = None
#         self._play_speed_var = tk.StringVar(value="1x")
#         self._running_job = False
#         self._status_var = tk.StringVar(
#             value="Ready — Choose a C program or manual workload, then click Run"
#         )

#         self._debug_win: Optional[DebugConsole] = None
#         self._root_container: Optional[tk.Frame] = None
#         self._ui_queue: queue.Queue = queue.Queue()

#         # Widget registries for in-place state updates (no destructive rebuilds)
#         self._ws_btns: Dict[str, RoundedButton] = {}
#         self._c_submode_btns: Dict[str, RoundedButton] = {}
#         self._preset_btns: Dict[str, RoundedButton] = {}
#         self._multi_tab_btns: List[RoundedButton] = []
#         self._drawer_btns: Dict[str, RoundedButton] = {}
#         self._right_tab_btns: Dict[str, RoundedButton] = {}
#         self._live_algo_btns: Dict[str, RoundedButton] = {}
#         self._run_c_btn: Optional[RoundedButton] = None
#         self._run_manual_btn: Optional[RoundedButton] = None

#         log.debug("App started. C backend: %s (exists=%s)", C_EXE, os.path.isfile(C_EXE))
#         self._build_all()
#         self._poll_ui_queue()

#     def _poll_ui_queue(self) -> None:
#         self._drain_ui_queue()
#         if self.winfo_exists():
#             self.after(50, self._poll_ui_queue)

#     def _drain_ui_queue(self) -> None:
#         while True:
#             try:
#                 cb = self._ui_queue.get_nowait()
#             except queue.Empty:
#                 break
#             cb()

#     # ── State Persistence Helpers ─────────────────────────────────────
#     def _save_c_editor_state(self) -> None:
#         """Persist current C editor text into the active submode's backing store."""
#         if not hasattr(self, "_c_editor") or not self._c_editor.winfo_exists():
#             return
#         code = self._c_editor.get_code()
#         if self._c_submode.get() == "single_c":
#             self._single_c_code = code
#         elif 0 <= self._multi_selected_idx < len(self._multi_c_items):
#             self._multi_c_items[self._multi_selected_idx]["code"] = code

#     def _save_manual_state(self) -> None:
#         """Persist manual table entries into `self._manual_data`."""
#         if not self._manual_rows:
#             return
#         saved: List[Tuple[str, str, str, str, str]] = []
#         for row in self._manual_rows:
#             try:
#                 if not row[0].winfo_exists():
#                     return
#                 vals = tuple(e.get().strip() for e in row)
#             except tk.TclError:
#                 return
#             if any(vals):
#                 saved.append(vals)  # type: ignore[arg-type]
#         if saved:
#             self._manual_data = saved

#     def _save_active_state(self) -> None:
#         """Persist state from whichever workspace is currently mounted."""
#         if self._workspace.get() == "c_studio":
#             self._save_c_editor_state()
#         else:
#             self._save_manual_state()

#     # ── Top-level Build & Theme Toggle ────────────────────────────────
#     def _build_all(self) -> None:
#         self._stop_playback()
#         if self._root_container is not None:
#             self._root_container.destroy()

#         self._ws_btns.clear()
#         self._c_submode_btns.clear()
#         self._preset_btns.clear()
#         self._multi_tab_btns.clear()
#         self._drawer_btns.clear()
#         self._right_tab_btns.clear()
#         self._live_algo_btns.clear()
#         self._manual_rows = []
#         self._run_c_btn = None
#         self._run_manual_btn = None

#         t = self._t
#         self.configure(bg=t["BG"])
#         self._configure_ttk_styles()

#         root = tk.Frame(self, bg=t["BG"])
#         root.pack(fill="both", expand=True)
#         self._root_container = root

#         self._build_header(root)
#         self._build_body(root)
#         self._refresh_kpi_cards()
#         self._refresh_right_views()

#     def _toggle_theme(self) -> None:
#         self._save_active_state()
#         self._theme_name = "light" if self._theme_name == "dark" else "dark"
#         self._t = DARK_THEME if self._theme_name == "dark" else LIGHT_THEME
#         self._build_all()

#     def _configure_ttk_styles(self) -> None:
#         t = self._t
#         style = ttk.Style(self)
#         try:
#             style.theme_use("clam")
#         except tk.TclError:
#             pass
#         style.configure(
#             "Sim.Treeview",
#             background=t["CARD"],
#             foreground=t["TEXT"],
#             fieldbackground=t["CARD"],
#             borderwidth=0,
#             rowheight=26,
#             font=(self._mono_font, 10),
#         )
#         style.configure(
#             "Sim.Treeview.Heading",
#             background=t["SURFACE"],
#             foreground=t["TEXT"],
#             relief="flat",
#             padding=(6, 4),
#             font=(self._ui_font, 9, "bold"),
#         )
#         style.map(
#             "Sim.Treeview",
#             background=[("selected", t["SURFACE_HOVER"])],
#             foreground=[("selected", t["TEXT"])],
#         )

#     # ── Command Header ───────────────────────────────────────────────
#     def _build_header(self, parent: tk.Frame) -> None:
#         t = self._t
#         outer = tk.Frame(parent, bg=t["BG"])
#         outer.pack(fill="x", padx=12, pady=(10, 0))

#         bar = RoundedCard(
#             outer,
#             outer_bg=t["BG"],
#             card_bg=t["CARD"],
#             border_color=t["BORDER"],
#             radius=14,
#             pad_x=12,
#             pad_y=8,
#             auto_height=True,
#         )
#         bar.pack(fill="x")

#         # Rounded CPU emblem
#         logo = tk.Canvas(bar.body, width=38, height=38, bg=t["CARD"], bd=0, highlightthickness=0)
#         logo.pack(side="left", padx=(0, 12))
#         draw_rounded_rect(
#             logo, 6, 6, 32, 32, radius=7,
#             fill=t["ACCENT_SOFT"], outline=t["ACCENT"], width=1.8,
#         )
#         draw_rounded_rect(logo, 13, 13, 25, 25, radius=3, fill=t["ACCENT"], outline="")
#         for offset in (13, 19, 25):
#             logo.create_line(offset, 2, offset, 6, fill=t["ACCENT"], width=1.8)
#             logo.create_line(offset, 32, offset, 36, fill=t["ACCENT"], width=1.8)
#             logo.create_line(2, offset, 6, offset, fill=t["ACCENT"], width=1.8)
#             logo.create_line(32, offset, 36, offset, fill=t["ACCENT"], width=1.8)

#         title_box = tk.Frame(bar.body, bg=t["CARD"])
#         title_box.pack(side="left")
#         tk.Label(
#             title_box,
#             text="CPU Scheduling Simulator",
#             font=(self._ui_font, 14, "bold"),
#             bg=t["CARD"],
#             fg=t["TEXT"],
#         ).pack(anchor="w")
#         tk.Label(
#             title_box,
#             text="Real C Profiling  •  Algorithm Comparison  •  Tick-by-Tick CPU Lab",
#             font=(self._ui_font, 9),
#             bg=t["CARD"],
#             fg=t["MUTED"],
#         ).pack(anchor="w")

#         # Segmented Workspace Switcher
#         nav_wrap = RoundedCard(
#             bar.body,
#             outer_bg=t["CARD"],
#             card_bg=t["SURFACE"],
#             border_color=t["BORDER"],
#             radius=12,
#             pad_x=4,
#             pad_y=4,
#             auto_height=True,
#         )
#         nav_wrap.pack(side="left", padx=(28, 12))
#         for key, lbl in (("c_studio", "C Program Studio"), ("manual", "Manual Workload")):
#             active = (self._workspace.get() == key)
#             btn = RoundedButton(
#                 nav_wrap.body,
#                 text=lbl,
#                 command=lambda k=key: self._switch_workspace(k),
#                 font=(self._ui_font, 10, "bold"),
#                 outer_bg=t["SURFACE"],
#                 fill=t["ACCENT"] if active else t["SURFACE"],
#                 fg=t["ACCENT_FG"] if active else t["TEXT_SUB"],
#                 hover_fill=t["ACCENT_2"] if active else t["SURFACE_HOVER"],
#                 radius=9,
#                 padx=14,
#                 pady=6,
#             )
#             btn.pack(side="left", padx=2)
#             self._ws_btns[key] = btn

#         # Right Header Controls
#         RoundedButton(
#             bar.body,
#             text="Debug Log",
#             command=self._open_debug,
#             font=(self._ui_font, 9, "bold"),
#             outer_bg=t["CARD"],
#             fill=t["SURFACE"],
#             fg=t["ACCENT"],
#             hover_fill=t["SURFACE_HOVER"],
#             outline=t["BORDER"],
#             radius=10,
#             padx=12,
#             pady=6,
#         ).pack(side="right", padx=(8, 0))

#         RoundedButton(
#             bar.body,
#             text="Light Theme" if t["name"] == "dark" else "Dark Theme",
#             command=self._toggle_theme,
#             font=(self._ui_font, 9, "bold"),
#             outer_bg=t["CARD"],
#             fill=t["SURFACE"],
#             fg=t["TEXT_SUB"],
#             hover_fill=t["SURFACE_HOVER"],
#             outline=t["BORDER"],
#             radius=10,
#             padx=12,
#             pady=6,
#         ).pack(side="right", padx=6)

#         # Quantum & Context Switch Cost settings
#         cfg_box = tk.Frame(bar.body, bg=t["CARD"])
#         cfg_box.pack(side="right", padx=(8, 14))
#         for lbl, var in (("RR Quantum:", self._quantum_var), ("CS Cost:", self._cs_cost_var)):
#             tk.Label(
#                 cfg_box, text=lbl, font=(self._ui_font, 9, "bold"),
#                 bg=t["CARD"], fg=t["MUTED"],
#             ).pack(side="left", padx=(10, 5))
#             ent_card = RoundedCard(
#                 cfg_box, outer_bg=t["CARD"], card_bg=t["SURFACE"],
#                 border_color=t["BORDER"], radius=8, pad_x=6, pad_y=3, auto_height=True,
#             )
#             ent_card.pack(side="left")
#             tk.Entry(
#                 ent_card.body, textvariable=var, width=3,
#                 font=(self._mono_font, 10, "bold"),
#                 bg=t["SURFACE"], fg=t["ACCENT"],
#                 insertbackground=t["ACCENT"],
#                 relief="flat", bd=0, justify="center",
#             ).pack()

#     def _switch_workspace(self, ws: str) -> None:
#         if self._workspace.get() == ws:
#             return
#         self._save_active_state()
#         self._workspace.set(ws)
#         t = self._t
#         for key, btn in self._ws_btns.items():
#             active = (key == ws)
#             btn.set_colors(
#                 fill=t["ACCENT"] if active else t["SURFACE"],
#                 fg=t["ACCENT_FG"] if active else t["TEXT_SUB"],
#                 hover_fill=t["ACCENT_2"] if active else t["SURFACE_HOVER"],
#             )
#         self._mount_left_workspace()

#     def _open_debug(self) -> None:
#         if self._debug_win is None or not self._debug_win.winfo_exists():
#             self._debug_win = DebugConsole(self, self._ui_font, self._mono_font, self._t)
#         else:
#             self._debug_win.lift()
#             self._debug_win.focus_force()

#     # ── Main Split Panes ─────────────────────────────────────────────
#     def _build_body(self, parent: tk.Frame) -> None:
#         t = self._t
#         paned = tk.PanedWindow(
#             parent,
#             orient="horizontal",
#             bg=t["BG"],
#             sashwidth=6,
#             sashrelief="flat",
#             bd=0,
#         )
#         paned.pack(fill="both", expand=True, padx=12, pady=(8, 6))

#         self._left_card = RoundedCard(
#             paned,
#             outer_bg=t["BG"],
#             card_bg=t["CARD"],
#             border_color=t["BORDER"],
#             radius=14,
#             pad_x=12,
#             pad_y=10,
#         )
#         right_wrap = tk.Frame(paned, bg=t["BG"])

#         paned.add(self._left_card, minsize=470, width=580)
#         paned.add(right_wrap, minsize=560)

#         self._mount_left_workspace()
#         self._build_right_panel(right_wrap)

#         # Bottom Rounded Status Bar
#         s_outer = tk.Frame(parent, bg=t["BG"])
#         s_outer.pack(fill="x", side="bottom", padx=12, pady=(0, 8))
#         sbar = RoundedCard(
#             s_outer,
#             outer_bg=t["BG"],
#             card_bg=t["CARD"],
#             border_color=t["BORDER"],
#             radius=12,
#             pad_x=14,
#             pad_y=6,
#             auto_height=True,
#         )
#         sbar.pack(fill="x")
#         self._status_lbl = tk.Label(
#             sbar.body, textvariable=self._status_var,
#             font=(self._ui_font, 10), bg=t["CARD"], fg=t["ACCENT"], anchor="w",
#         )
#         self._status_lbl.pack(fill="x")

#     def _mount_left_workspace(self) -> None:
#         """Populate the left rounded card without disturbing the header or right pane."""
#         body = self._left_card.body
#         for child in body.winfo_children():
#             child.destroy()
#         self._c_submode_btns.clear()
#         self._preset_btns.clear()
#         self._multi_tab_btns.clear()
#         self._drawer_btns.clear()
#         self._manual_rows = []
#         self._run_c_btn = None
#         self._run_manual_btn = None

#         if self._workspace.get() == "c_studio":
#             self._build_c_studio_left(body)
#         else:
#             self._build_manual_left(body)

#     # ── LEFT PANE: C Program Studio ──────────────────────────────────
#     def _build_c_studio_left(self, parent: tk.Frame) -> None:
#         t = self._t
#         top = tk.Frame(parent, bg=t["CARD"])
#         top.pack(fill="x", pady=(0, 10))

#         sub_pill = RoundedCard(
#             top, outer_bg=t["CARD"], card_bg=t["SURFACE"],
#             border_color=t["BORDER"], radius=11, pad_x=4, pad_y=4, auto_height=True,
#         )
#         sub_pill.pack(side="left")
#         for key, lbl in (("single_c", "Single / Fork C"), ("multi_c", "Multi-C Suite")):
#             active = (self._c_submode.get() == key)
#             btn = RoundedButton(
#                 sub_pill.body, text=lbl,
#                 command=lambda k=key: self._switch_c_submode(k),
#                 font=(self._ui_font, 9, "bold"),
#                 outer_bg=t["SURFACE"],
#                 fill=t["INDIGO"] if active else t["SURFACE"],
#                 fg="#FFFFFF" if active else t["TEXT_SUB"],
#                 hover_fill=t["INDIGO"] if active else t["SURFACE_HOVER"],
#                 radius=8, padx=12, pady=5,
#             )
#             btn.pack(side="left", padx=2)
#             self._c_submode_btns[key] = btn

#         RoundedButton(
#             top, text="Save .c", command=self._save_c_file,
#             font=(self._ui_font, 9), outer_bg=t["CARD"],
#             fill=t["SURFACE"], fg=t["TEXT_SUB"], hover_fill=t["SURFACE_HOVER"],
#             outline=t["BORDER"], radius=9, padx=10, pady=5,
#         ).pack(side="right", padx=(6, 0))
#         RoundedButton(
#             top, text="Open .c", command=self._load_c_file,
#             font=(self._ui_font, 9), outer_bg=t["CARD"],
#             fill=t["SURFACE"], fg=t["TEXT_SUB"], hover_fill=t["SURFACE_HOVER"],
#             outline=t["BORDER"], radius=9, padx=10, pady=5,
#         ).pack(side="right")

#         # Sub-toolbar host (presets for Single C, or file tabs + metadata for Multi-C)
#         self._c_toolbar_host = tk.Frame(parent, bg=t["CARD"])
#         self._c_toolbar_host.pack(fill="x", pady=(0, 10))
#         self._populate_c_toolbar()

#         # Syntax-Highlighted C Editor inside rounded container
#         editor_card = RoundedCard(
#             parent, outer_bg=t["CARD"], card_bg=t["EDITOR_BG"],
#             border_color=t["BORDER"], radius=12, pad_x=4, pad_y=4,
#         )
#         editor_card.pack(fill="both", expand=True, pady=(0, 10))
#         self._c_editor = CCodeEditor(editor_card.body, self._mono_font, theme=t, height=15)
#         self._c_editor.pack(fill="both", expand=True)
#         self._load_active_c_into_editor()

#         # Compiler & Run Action Row
#         act_card = RoundedCard(
#             parent, outer_bg=t["CARD"], card_bg=t["SURFACE"],
#             border_color=t["BORDER"], radius=12, pad_x=10, pad_y=8, auto_height=True,
#         )
#         act_card.pack(fill="x", pady=(0, 10))

#         tk.Label(
#             act_card.body, text="Opt:", font=(self._ui_font, 9, "bold"),
#             bg=t["SURFACE"], fg=t["MUTED"],
#         ).pack(side="left", padx=(0, 4))
#         opt_menu = tk.OptionMenu(act_card.body, self._opt_level, "-O0", "-O1", "-O2")
#         opt_menu.configure(
#             font=(self._mono_font, 9, "bold"), bg=t["CARD"], fg=t["TEXT"],
#             highlightthickness=0, relief="flat", activebackground=t["SURFACE_HOVER"],
#             bd=0, padx=8, pady=3,
#         )
#         opt_menu.pack(side="left", padx=(0, 10))

#         tk.Label(
#             act_card.body, text="Tick:", font=(self._ui_font, 9, "bold"),
#             bg=t["SURFACE"], fg=t["MUTED"],
#         ).pack(side="left", padx=(0, 4))
#         tick_menu = tk.OptionMenu(act_card.body, self._tick_scale_var, "Auto", "1 ms", "2 ms", "5 ms", "10 ms")
#         tick_menu.configure(
#             font=(self._mono_font, 9, "bold"), bg=t["CARD"], fg=t["TEXT"],
#             highlightthickness=0, relief="flat", activebackground=t["SURFACE_HOVER"],
#             bd=0, padx=8, pady=3,
#         )
#         tick_menu.pack(side="left", padx=(0, 10))

#         self._run_c_btn = RoundedButton(
#             act_card.body,
#             text="Compile, Profile & Simulate",
#             command=self._run_c_pipeline,
#             font=(self._ui_font, 10, "bold"),
#             outer_bg=t["SURFACE"],
#             fill=t["ACCENT"],
#             fg=t["ACCENT_FG"],
#             hover_fill=t["ACCENT_2"],
#             radius=10,
#             padx=16,
#             pady=7,
#         )
#         self._run_c_btn.pack(side="right", fill="x", expand=True)

#         # Bottom Telemetry Drawer
#         self._build_c_drawer(parent)
#         self._refresh_single_proc_banner()

#     def _load_active_c_into_editor(self) -> None:
#         if not hasattr(self, "_c_editor") or not self._c_editor.winfo_exists():
#             return
#         if self._c_submode.get() == "single_c":
#             self._c_editor.set_code(self._single_c_code)
#         elif 0 <= self._multi_selected_idx < len(self._multi_c_items):
#             code = str(self._multi_c_items[self._multi_selected_idx]["code"])
#             self._c_editor.set_code(code)

#     def _populate_c_toolbar(self) -> None:
#         for child in self._c_toolbar_host.winfo_children():
#             child.destroy()
#         self._preset_btns.clear()
#         self._multi_tab_btns.clear()

#         t = self._t
#         if self._c_submode.get() == "single_c":
#             prow = tk.Frame(self._c_toolbar_host, bg=t["CARD"])
#             prow.pack(fill="x")
#             tk.Label(
#                 prow, text="Presets:", font=(self._ui_font, 9, "bold"),
#                 bg=t["CARD"], fg=t["MUTED"],
#             ).pack(side="left", padx=(0, 8))
#             for pname in C_PRESETS:
#                 short = pname.split(" (")[0]
#                 is_cur = (self._preset_name.get() == pname)
#                 btn = RoundedButton(
#                     prow, text=short,
#                     command=lambda p=pname: self._load_c_preset(p),
#                     font=(self._ui_font, 9, "bold" if is_cur else "normal"),
#                     outer_bg=t["CARD"],
#                     fill=t["ACCENT_SOFT"] if is_cur else t["SURFACE"],
#                     fg=t["ACCENT"] if is_cur else t["TEXT_SUB"],
#                     hover_fill=t["SURFACE_HOVER"],
#                     outline=t["ACCENT"] if is_cur else t["BORDER"],
#                     radius=9, padx=9, pady=4,
#                 )
#                 btn.pack(side="left", padx=(0, 6))
#                 self._preset_btns[pname] = btn
#         else:
#             self._build_multi_c_bar(self._c_toolbar_host)

#     def _refresh_single_proc_banner(self) -> None:
#         if not hasattr(self, "_single_proc_host"):
#             self._single_proc_host = tk.Frame(self._left_card.body, bg=self._t["CARD"])
#         if not self._single_proc_host.winfo_exists():
#             return
#         for w in self._single_proc_host.winfo_children():
#             w.destroy()

#         if self._profile_report and len(self._profile_report.processes) == 1:
#             t = self._t
#             pack_kw: Dict[str, object] = {"fill": "x", "pady": (0, 10)}
#             if hasattr(self, "_c_drawer") and self._c_drawer.winfo_exists():
#                 pack_kw["before"] = self._c_drawer
#             self._single_proc_host.pack(**pack_kw)  # type: ignore[arg-type]
#             banner = RoundedCard(
#                 self._single_proc_host, outer_bg=t["CARD"], card_bg=t["AMBER_BG"],
#                 border_color=t["AMBER"], radius=11, pad_x=10, pad_y=6, auto_height=True,
#             )
#             banner.pack(fill="x")
#             tk.Label(
#                 banner.body,
#                 text="Single process detected. Clone into 4 mixed tasks to compare algorithms:",
#                 font=(self._ui_font, 9), bg=t["AMBER_BG"], fg=t["AMBER"], anchor="w",
#             ).pack(side="left", padx=(0, 8))
#             RoundedButton(
#                 banner.body, text="Clone 4x",
#                 command=self._clone_single_to_workload,
#                 font=(self._ui_font, 9, "bold"), outer_bg=t["AMBER_BG"],
#                 fill=t["AMBER"], fg="#0F172A", hover_fill=t["AMBER"],
#                 radius=8, padx=10, pady=3,
#             ).pack(side="right")
#         else:
#             self._single_proc_host.pack_forget()

#     def _build_multi_c_bar(self, parent: tk.Frame) -> None:
#         t = self._t
#         wrap = RoundedCard(
#             parent, outer_bg=t["CARD"], card_bg=t["SURFACE"],
#             border_color=t["BORDER"], radius=12, pad_x=10, pad_y=8, auto_height=True,
#         )
#         wrap.pack(fill="x")

#         # Top control row: file tabs wrapped cleanly + Add/Del buttons
#         header_row = tk.Frame(wrap.body, bg=t["SURFACE"])
#         header_row.pack(fill="x", pady=(0, 8))

#         btns_ctrl = tk.Frame(header_row, bg=t["SURFACE"])
#         btns_ctrl.pack(side="right", anchor="ne")
#         RoundedButton(
#             btns_ctrl, text="+ Add", command=self._add_multi_c,
#             font=(self._ui_font, 9, "bold"), outer_bg=t["SURFACE"],
#             fill=t["GREEN_BG"], fg=t["GREEN"], hover_fill=t["GREEN_BG"],
#             outline=t["GREEN"], radius=8, padx=9, pady=4,
#         ).pack(side="left", padx=(6, 0))
#         if len(self._multi_c_items) > 1:
#             RoundedButton(
#                 btns_ctrl, text="Remove", command=self._del_multi_c,
#                 font=(self._ui_font, 9, "bold"), outer_bg=t["SURFACE"],
#                 fill=t["RED_BG"], fg=t["RED"], hover_fill=t["RED_BG"],
#                 outline=t["RED"], radius=8, padx=9, pady=4,
#             ).pack(side="left", padx=(6, 0))

#         files_grid = tk.Frame(header_row, bg=t["SURFACE"])
#         files_grid.pack(side="left", fill="x", expand=True)

#         per_row = 3
#         self._multi_tab_btns = []
#         for i, item in enumerate(self._multi_c_items):
#             sel = (i == self._multi_selected_idx)
#             r, c = divmod(i, per_row)
#             btn = RoundedButton(
#                 files_grid,
#                 text=str(item["name"]),
#                 command=lambda idx=i: self._select_multi_c(idx),
#                 font=(self._mono_font, 9, "bold" if sel else "normal"),
#                 outer_bg=t["SURFACE"],
#                 fill=t["ACCENT"] if sel else t["CARD"],
#                 fg=t["ACCENT_FG"] if sel else t["TEXT_SUB"],
#                 hover_fill=t["ACCENT_2"] if sel else t["SURFACE_HOVER"],
#                 outline="" if sel else t["BORDER"],
#                 radius=8,
#                 padx=10,
#                 pady=4,
#             )
#             btn.grid(row=r, column=c, padx=(0, 6), pady=(0, 4), sticky="w")
#             self._multi_tab_btns.append(btn)

#         # Selected task metadata (Name, Arrival, Priority)
#         meta = tk.Frame(wrap.body, bg=t["SURFACE"])
#         meta.pack(fill="x")
#         cur = self._multi_c_items[self._multi_selected_idx]

#         self._mc_name_var = tk.StringVar(value=str(cur["name"]))
#         self._mc_arr_var = tk.StringVar(value=str(cur["arrival"]))
#         self._mc_prio_var = tk.StringVar(value=str(cur["priority"]))

#         for lbl, var, w in (
#             ("File:", self._mc_name_var, 16),
#             ("Arrival:", self._mc_arr_var, 4),
#             ("Priority:", self._mc_prio_var, 4),
#         ):
#             tk.Label(
#                 meta, text=lbl, font=(self._ui_font, 9, "bold"),
#                 bg=t["SURFACE"], fg=t["MUTED"],
#             ).pack(side="left", padx=(0, 4))
#             ec = RoundedCard(
#                 meta, outer_bg=t["SURFACE"], card_bg=t["CARD"],
#                 border_color=t["BORDER"], radius=7, pad_x=6, pad_y=3, auto_height=True,
#             )
#             ec.pack(side="left", padx=(0, 12))
#             tk.Entry(
#                 ec.body, textvariable=var, width=w, font=(self._mono_font, 9),
#                 bg=t["CARD"], fg=t["TEXT"], insertbackground=t["ACCENT"],
#                 relief="flat", bd=0,
#             ).pack()
#             var.trace_add("write", lambda *_a: self._sync_multi_meta())

#     def _sync_multi_meta(self) -> None:
#         if self._loading_multi_meta:
#             return
#         idx = self._multi_selected_idx
#         if not (0 <= idx < len(self._multi_c_items)):
#             return
#         cur = self._multi_c_items[idx]
#         new_name = self._mc_name_var.get().strip() or f"task_{idx + 1}.c"
#         cur["name"] = new_name
#         if idx < len(self._multi_tab_btns) and self._multi_tab_btns[idx].winfo_exists():
#             self._multi_tab_btns[idx].set_text(new_name)
#         try:
#             cur["arrival"] = max(0, int(self._mc_arr_var.get().strip() or "0"))
#         except ValueError:
#             pass
#         try:
#             cur["priority"] = max(0, int(self._mc_prio_var.get().strip() or "0"))
#         except ValueError:
#             pass

#     def _refresh_multi_meta_fields(self) -> None:
#         cur = self._multi_c_items[self._multi_selected_idx]
#         self._loading_multi_meta = True
#         try:
#             self._mc_name_var.set(str(cur["name"]))
#             self._mc_arr_var.set(str(cur["arrival"]))
#             self._mc_prio_var.set(str(cur["priority"]))
#         finally:
#             self._loading_multi_meta = False

#     def _select_multi_c(self, idx: int) -> None:
#         if idx == self._multi_selected_idx or not (0 <= idx < len(self._multi_c_items)):
#             return
#         # Save the previous file's code BEFORE updating _multi_selected_idx
#         self._save_c_editor_state()
#         self._multi_selected_idx = idx

#         t = self._t
#         for i, btn in enumerate(self._multi_tab_btns):
#             sel = (i == idx)
#             btn.set_colors(
#                 fill=t["ACCENT"] if sel else t["CARD"],
#                 fg=t["ACCENT_FG"] if sel else t["TEXT_SUB"],
#                 hover_fill=t["ACCENT_2"] if sel else t["SURFACE_HOVER"],
#                 outline="" if sel else t["BORDER"],
#             )
#         self._refresh_multi_meta_fields()
#         self._load_active_c_into_editor()

#     def _add_multi_c(self) -> None:
#         if len(self._multi_c_items) >= MAX_PROC:
#             messagebox.showwarning("Limit", f"Maximum {MAX_PROC} C programs supported.")
#             return
#         self._save_c_editor_state()
#         n = len(self._multi_c_items) + 1
#         self._multi_c_items.append({
#             "name": f"task_{n}.c",
#             "arrival": n - 1,
#             "priority": n % 4,
#             "code": (
#                 f"#include <stdio.h>\n"
#                 f"int main(void) {{\n"
#                 f"    volatile long s = 0;\n"
#                 f"    for (long i = 0; i < {n * 1500000}L; i++) s += i;\n"
#                 f'    printf("Task {n} sum=%ld\\n", s);\n'
#                 f"    return 0;\n"
#                 f"}}\n"
#             ),
#         })
#         self._multi_selected_idx = len(self._multi_c_items) - 1
#         self._populate_c_toolbar()
#         self._load_active_c_into_editor()

#     def _del_multi_c(self) -> None:
#         if len(self._multi_c_items) <= 1:
#             return
#         self._multi_c_items.pop(self._multi_selected_idx)
#         self._multi_selected_idx = max(0, min(self._multi_selected_idx, len(self._multi_c_items) - 1))
#         self._populate_c_toolbar()
#         self._load_active_c_into_editor()

#     def _switch_c_submode(self, sub: str) -> None:
#         if self._c_submode.get() == sub:
#             return
#         # Save active editor into the PREVIOUS submode before switching
#         self._save_c_editor_state()
#         self._c_submode.set(sub)

#         t = self._t
#         for key, btn in self._c_submode_btns.items():
#             active = (key == sub)
#             btn.set_colors(
#                 fill=t["INDIGO"] if active else t["SURFACE"],
#                 fg="#FFFFFF" if active else t["TEXT_SUB"],
#                 hover_fill=t["INDIGO"] if active else t["SURFACE_HOVER"],
#             )
#         self._populate_c_toolbar()
#         self._load_active_c_into_editor()

#     def _load_c_preset(self, pname: str) -> None:
#         self._preset_name.set(pname)
#         self._single_c_code = C_PRESETS[pname]
#         t = self._t
#         for key, btn in self._preset_btns.items():
#             is_cur = (key == pname)
#             btn.set_colors(
#                 fill=t["ACCENT_SOFT"] if is_cur else t["SURFACE"],
#                 fg=t["ACCENT"] if is_cur else t["TEXT_SUB"],
#                 hover_fill=t["SURFACE_HOVER"],
#                 outline=t["ACCENT"] if is_cur else t["BORDER"],
#             )
#         self._load_active_c_into_editor()

#     def _load_c_file(self) -> None:
#         path = filedialog.askopenfilename(
#             title="Open C Source File",
#             filetypes=[("C Source", "*.c *.h"), ("All Files", "*.*")],
#         )
#         if not path:
#             return
#         with open(path, "r", encoding="utf-8", errors="replace") as handle:
#             code = handle.read()
#         if self._c_submode.get() == "single_c":
#             self._single_c_code = code
#         else:
#             fname = os.path.basename(path)
#             self._multi_c_items[self._multi_selected_idx]["name"] = fname
#             self._multi_c_items[self._multi_selected_idx]["code"] = code
#             self._refresh_multi_meta_fields()
#             if self._multi_selected_idx < len(self._multi_tab_btns):
#                 self._multi_tab_btns[self._multi_selected_idx].set_text(fname)
#         self._c_editor.set_code(code)
#         self._set_status(f"Loaded {os.path.basename(path)}", self._t["ACCENT"])

#     def _save_c_file(self) -> None:
#         path = filedialog.asksaveasfilename(
#             title="Save C Source File",
#             defaultextension=".c",
#             filetypes=[("C Source", "*.c"), ("All Files", "*.*")],
#         )
#         if not path:
#             return
#         with open(path, "w", encoding="utf-8") as handle:
#             handle.write(self._c_editor.get_code())
#         self._set_status(f"Saved {os.path.basename(path)}", self._t["GREEN"])

#     def _build_c_drawer(self, parent: tk.Frame) -> None:
#         t = self._t
#         drawer = RoundedCard(
#             parent, outer_bg=t["CARD"], card_bg=t["SURFACE"],
#             border_color=t["BORDER"], radius=12, pad_x=10, pad_y=6, auto_height=True,
#         )
#         drawer.pack(fill="x")
#         self._c_drawer = drawer

#         hdr = tk.Frame(drawer.body, bg=t["SURFACE"])
#         hdr.pack(fill="x", pady=(0, 6))
#         self._drawer_btns.clear()
#         for key, lbl in (
#             ("stdout", "Program Output & GCC"),
#             ("bursts", "Extracted Bursts"),
#             ("asm", "x86-64 Assembly"),
#         ):
#             active = (self._drawer_tab == key)
#             btn = RoundedButton(
#                 hdr, text=lbl,
#                 command=lambda k=key: self._set_drawer_tab(k),
#                 font=(self._ui_font, 9, "bold"),
#                 outer_bg=t["SURFACE"],
#                 fill=t["CARD"] if active else t["SURFACE"],
#                 fg=t["ACCENT"] if active else t["MUTED"],
#                 hover_fill=t["CARD"] if active else t["SURFACE_HOVER"],
#                 outline=t["BORDER"] if active else "",
#                 radius=8, padx=10, pady=4,
#             )
#             btn.pack(side="left", padx=(0, 6))
#             self._drawer_btns[key] = btn

#         self._drawer_text = tk.Text(
#             drawer.body, bg=t["EDITOR_BG"], fg=t["TEXT_SUB"],
#             font=(self._mono_font, 9), relief="flat", bd=0, wrap="none", padx=10, pady=6, height=7
#         )
#         sb = tk.Scrollbar(drawer.body, command=self._drawer_text.yview)
#         self._drawer_text.configure(yscrollcommand=sb.set)
#         sb.pack(side="right", fill="y")
#         self._drawer_text.pack(fill="x")
#         self._render_drawer_content()

#     def _set_drawer_tab(self, tab: str) -> None:
#         if self._drawer_tab == tab:
#             return
#         self._drawer_tab = tab
#         t = self._t
#         for key, btn in self._drawer_btns.items():
#             active = (key == tab)
#             btn.set_colors(
#                 fill=t["CARD"] if active else t["SURFACE"],
#                 fg=t["ACCENT"] if active else t["MUTED"],
#                 hover_fill=t["CARD"] if active else t["SURFACE_HOVER"],
#                 outline=t["BORDER"] if active else "",
#             )
#         self._render_drawer_content()

#     def _render_drawer_content(self) -> None:
#         if not hasattr(self, "_drawer_text") or not self._drawer_text.winfo_exists():
#             return
#         self._drawer_text.configure(state="normal")
#         self._drawer_text.delete("1.0", "end")
#         rep = self._profile_report
#         if rep is None:
#             self._drawer_text.insert(
#                 "1.0",
#                 "Click 'Compile, Profile & Simulate' to inspect real C execution,\n"
#                 "extracted CPU/I/O bursts, and disassembled x86-64 instructions.",
#             )
#         elif self._drawer_tab == "stdout":
#             info = (
#                 f"GCC compile: {rep.compile_ms:.1f} ms  |  ELF size: {rep.binary_size:,} B  |  "
#                 f"Wall time: {rep.wall_ms:.1f} ms  |  Scale: 1 tick = {rep.tick_scale_ms:.2f} ms\n"
#             )
#             if rep.compiler_output:
#                 info += f"\nCompiler warnings:\n{rep.compiler_output}\n"
#             info += f"\n--- Program Output ---\n{rep.stdout_text or '(no stdout)'}"
#             if rep.stderr_text:
#                 info += f"\n--- Stderr ---\n{rep.stderr_text}"
#             self._drawer_text.insert("1.0", info)
#         elif self._drawer_tab == "bursts":
#             lines = [f"Tick Scale: 1 tick = {rep.tick_scale_ms:.2f} ms   ({len(rep.processes)} processes)"]
#             for p in rep.processes:
#                 seq = " -> ".join(
#                     f"{'CPU' if i % 2 == 0 else 'I/O'}({b})" for i, b in enumerate(p.bursts)
#                 )
#                 lines.append(
#                     f"P{p.pid:<2} {p.name:<15} arr={p.arrival:<2} pri={p.priority:<2} "
#                     f"cpu={p.real_cpu_ms:6.2f}ms io={p.real_io_ms:5.2f}ms | {seq}"
#                 )
#             self._drawer_text.insert("1.0", "\n".join(lines))
#         else:
#             asm = "\n".join(rep.inst_mix.asm_lines) if rep.inst_mix.asm_lines else "(No disassembly available)"
#             self._drawer_text.insert("1.0", asm)
#         self._drawer_text.configure(state="disabled")

#     # ── LEFT PANE: Manual Process Workload ───────────────────────────
#     def _build_manual_left(self, parent: tk.Frame) -> None:
#         t = self._t
#         top = tk.Frame(parent, bg=t["CARD"])
#         top.pack(fill="x", pady=(0, 12))

#         tk.Label(
#             top, text="Simulation Mode:", font=(self._ui_font, 10, "bold"),
#             bg=t["CARD"], fg=t["MUTED"],
#         ).pack(side="left", padx=(0, 8))
#         for key, lbl in (("compare", "Compare All 5"), ("single", "Single Algorithm")):
#             active = (self._manual_mode.get() == key)
#             RoundedButton(
#                 top, text=lbl,
#                 command=lambda k=key: self._set_manual_mode(k),
#                 font=(self._ui_font, 9, "bold"),
#                 outer_bg=t["CARD"],
#                 fill=t["ACCENT"] if active else t["SURFACE"],
#                 fg=t["ACCENT_FG"] if active else t["TEXT_SUB"],
#                 hover_fill=t["ACCENT_2"] if active else t["SURFACE_HOVER"],
#                 outline="" if active else t["BORDER"],
#                 radius=9, padx=12, pady=5,
#             ).pack(side="left", padx=(0, 6))

#         if self._manual_mode.get() == "single":
#             arow = tk.Frame(parent, bg=t["CARD"])
#             arow.pack(fill="x", pady=(0, 10))
#             for algo in ALGO_ORDER:
#                 active = (self._manual_algo.get() == algo)
#                 col = ALGO_COLORS[algo]
#                 RoundedButton(
#                     arow, text=ALGO_SHORT[algo],
#                     command=lambda a=algo: self._set_manual_algo(a),
#                     font=(self._ui_font, 9, "bold"),
#                     outer_bg=t["CARD"],
#                     fill=col if active else t["SURFACE"],
#                     fg="#0B1320" if active else t["TEXT_SUB"],
#                     hover_fill=col if active else t["SURFACE_HOVER"],
#                     outline=col if active else t["BORDER"],
#                     radius=9, padx=11, pady=5,
#                 ).pack(side="left", padx=(0, 6))

#         rbar = tk.Frame(parent, bg=t["CARD"])
#         rbar.pack(fill="x", pady=(2, 8))
#         tk.Label(
#             rbar, text=f"Process Workload (max {MAX_PROC})",
#             font=(self._ui_font, 10, "bold"), bg=t["CARD"], fg=t["TEXT"],
#         ).pack(side="left")
#         RoundedButton(
#             rbar, text="+ Add Row", command=self._add_manual_row,
#             font=(self._ui_font, 9, "bold"), outer_bg=t["CARD"],
#             fill=t["GREEN_BG"], fg=t["GREEN"], hover_fill=t["GREEN_BG"],
#             outline=t["GREEN"], radius=8, padx=10, pady=4,
#         ).pack(side="right", padx=(6, 0))
#         RoundedButton(
#             rbar, text="Remove", command=self._del_manual_row,
#             font=(self._ui_font, 9, "bold"), outer_bg=t["CARD"],
#             fill=t["RED_BG"], fg=t["RED"], hover_fill=t["RED_BG"],
#             outline=t["RED"], radius=8, padx=10, pady=4,
#         ).pack(side="right")

#         hdr_card = RoundedCard(
#             parent, outer_bg=t["CARD"], card_bg=t["SURFACE"],
#             border_color=t["BORDER"], radius=10, pad_x=6, pad_y=4, auto_height=True,
#         )
#         hdr_card.pack(fill="x", pady=(0, 6))
#         for col, lbl in enumerate(["#", "PID", "Arrival", "CPU", "Priority", "I/O Wait"]):
#             tk.Label(
#                 hdr_card.body, text=lbl, font=(self._ui_font, 9, "bold"),
#                 bg=t["SURFACE"], fg=t["ACCENT"], width=8 if col > 0 else 4,
#             ).grid(row=0, column=col, padx=3, pady=3)

#         scroll_wrap = RoundedCard(
#             parent, outer_bg=t["CARD"], card_bg=t["CARD"],
#             border_color=t["BORDER"], radius=12, pad_x=6, pad_y=6,
#         )
#         scroll_wrap.pack(fill="x", pady=(0, 8))
#         canvas = tk.Canvas(scroll_wrap.body, bg=t["CARD"], bd=0, highlightthickness=0, height=min(len(self._manual_data), 8) * 38)
#         sb = tk.Scrollbar(scroll_wrap.body, orient="vertical", command=canvas.yview)
#         canvas.configure(yscrollcommand=sb.set)
#         sb.pack(side="right", fill="y")
#         canvas.pack(side="left", fill="both", expand=True)
#         tbl = tk.Frame(canvas, bg=t["CARD"])
#         win = canvas.create_window((0, 0), window=tbl, anchor="nw")
#         tbl.bind("<Configure>", lambda _e: canvas.configure(scrollregion=canvas.bbox("all")))
#         canvas.bind("<Configure>", lambda e: canvas.itemconfig(win, width=e.width))

#         self._manual_rows = []
#         vcmd = (self.register(lambda p: p == "" or (p.isascii() and p.isdigit())), "%P")
#         for r_idx, tup in enumerate(self._manual_data):
#             rbg = t["CARD"] if r_idx % 2 == 0 else t["SURFACE"]
#             rf = tk.Frame(tbl, bg=rbg)
#             rf.pack(fill="x", pady=1)
#             tk.Label(
#                 rf, text=str(r_idx + 1), width=4,
#                 font=(self._mono_font, 10), bg=rbg, fg=t["MUTED"],
#             ).grid(row=0, column=0, padx=3, pady=4)
#             entries: List[tk.Entry] = []
#             for c_idx in range(5):
#                 ent = tk.Entry(
#                     rf, width=8, font=(self._mono_font, 10), bg=rbg, fg=t["TEXT"],
#                     insertbackground=t["ACCENT"], relief="flat", bd=0, justify="center",
#                     validate="key", validatecommand=vcmd,
#                     highlightbackground=t["BORDER"], highlightthickness=1,
#                 )
#                 ent.insert(0, tup[c_idx] if c_idx < len(tup) else "0")
#                 ent.grid(row=0, column=c_idx + 1, padx=3, pady=4, ipady=3)
#                 ent.bind("<<Paste>>", lambda _e, r=r_idx, c=c_idx: self._paste_manual(r, c))
#                 entries.append(ent)
#             self._manual_rows.append(entries)

#         btns = tk.Frame(parent, bg=t["CARD"])
#         btns.pack(fill="x")
#         self._run_manual_btn = RoundedButton(
#             btns, text="Run CPU Simulation", command=self._run_manual_pipeline,
#             font=(self._ui_font, 10, "bold"), outer_bg=t["CARD"],
#             fill=t["ACCENT"], fg=t["ACCENT_FG"], hover_fill=t["ACCENT_2"],
#             radius=10, padx=18, pady=8,
#         )
#         self._run_manual_btn.pack(side="left", fill="x", expand=True, padx=(0, 8))
#         RoundedButton(
#             btns, text="Reset", command=self._clear_manual,
#             font=(self._ui_font, 10, "bold"), outer_bg=t["CARD"],
#             fill=t["RED_BG"], fg=t["RED"], hover_fill=t["RED_BG"],
#             outline=t["RED"], radius=10, padx=16, pady=8,
#         ).pack(side="left")

#     def _set_manual_mode(self, mode: str) -> None:
#         if self._manual_mode.get() == mode:
#             return
#         self._save_manual_state()
#         self._manual_mode.set(mode)
#         self._mount_left_workspace()

#     def _set_manual_algo(self, algo: str) -> None:
#         self._save_manual_state()
#         self._manual_algo.set(algo)
#         self._mount_left_workspace()

#     def _add_manual_row(self) -> None:
#         self._save_manual_state()
#         if len(self._manual_data) >= MAX_PROC:
#             return
#         nxt = len(self._manual_data) + 1
#         self._manual_data.append((str(nxt), str(nxt), "4", "1", "0"))
#         self._mount_left_workspace()

#     def _del_manual_row(self) -> None:
#         self._save_manual_state()
#         if len(self._manual_data) > 1:
#             self._manual_data.pop()
#             self._mount_left_workspace()

#     def _clear_manual(self) -> None:
#         self._manual_data = [("1", "0", "4", "0", "0")]
#         self._sim_results = {}
#         self._profile_report = None
#         self._mount_left_workspace()
#         self._refresh_kpi_cards()
#         self._refresh_right_views()

#     def _paste_manual(self, row: int, col: int) -> str:
#         try:
#             text = self.clipboard_get()
#         except tk.TclError:
#             return "break"
#         lines = [ln for ln in text.replace("\r", "").split("\n") if ln.strip()]
#         for d_row, line in enumerate(lines):
#             tokens = [tok for tok in re.split(r"[\s,;]+", line.strip()) if tok.isdigit()]
#             if not tokens:
#                 continue
#             tr = row + d_row
#             if tr >= len(self._manual_rows):
#                 break
#             if len(lines) == 1 and len(tokens) == 1:
#                 self._manual_rows[tr][col].delete(0, "end")
#                 self._manual_rows[tr][col].insert(0, tokens[0])
#             else:
#                 for dc, tok in enumerate(tokens[:5]):
#                     self._manual_rows[tr][dc].delete(0, "end")
#                     self._manual_rows[tr][dc].insert(0, tok)
#         return "break"

#     # ── RIGHT PANE: KPIs, Views & Live CPU Lab ───────────────────────
#     def _build_right_panel(self, parent: tk.Frame) -> None:
#         t = self._t
#         # Top KPI Cards
#         kpi_row = tk.Frame(parent, bg=t["BG"])
#         kpi_row.pack(fill="x", pady=(0, 8))
#         self._kpi_cards: List[Tuple[tk.Label, tk.Label]] = []
#         for idx, (title, accent_key) in enumerate([
#             ("Best Algorithm", "GREEN"),
#             ("Lowest Avg Wait", "ACCENT"),
#             ("CPU Utilization", "INDIGO"),
#             ("Response / Ctx Sw", "AMBER"),
#         ]):
#             card = RoundedCard(
#                 kpi_row, outer_bg=t["BG"], card_bg=t["CARD"],
#                 border_color=t["BORDER"], radius=12, pad_x=12, pad_y=8, auto_height=True,
#             )
#             card.pack(side="left", fill="x", expand=True, padx=(0 if idx == 0 else 8, 0))

#             top_line = tk.Frame(card.body, bg=t["CARD"])
#             top_line.pack(fill="x", pady=(0, 4))
#             dot = tk.Canvas(top_line, width=10, height=10, bg=t["CARD"], bd=0, highlightthickness=0)
#             dot.pack(side="left", padx=(0, 6))
#             dot.create_oval(1, 1, 9, 9, fill=t[accent_key], outline="")
#             tk.Label(
#                 top_line, text=title, font=(self._ui_font, 9, "bold"),
#                 bg=t["CARD"], fg=t["MUTED"], anchor="w",
#             ).pack(side="left")

#             val_lbl = tk.Label(
#                 card.body, text="—", font=(self._ui_font, 15, "bold"),
#                 bg=t["CARD"], fg=t["TEXT"], anchor="w",
#             )
#             val_lbl.pack(fill="x")
#             sub_lbl = tk.Label(
#                 card.body, text="Awaiting simulation", font=(self._ui_font, 9),
#                 bg=t["CARD"], fg=t["MUTED"], anchor="w",
#             )
#             sub_lbl.pack(fill="x", pady=(2, 0))
#             self._kpi_cards.append((val_lbl, sub_lbl))

#         # Result View Tabs
#         tab_bar = tk.Frame(parent, bg=t["BG"])
#         tab_bar.pack(fill="x", pady=(0, 10))
#         self._right_tab_btns.clear()
#         for key, lbl in (
#             ("compare", "Comparison & Gantt"),
#             ("cpu_lab", "Live CPU Core Lab"),
#             ("telemetry", "Hardware Profile"),
#         ):
#             active = (self._right_tab == key)
#             btn = RoundedButton(
#                 tab_bar, text=lbl,
#                 command=lambda k=key: self._set_right_tab(k),
#                 font=(self._ui_font, 10, "bold"),
#                 outer_bg=t["BG"],
#                 fill=t["CARD"] if active else t["SURFACE"],
#                 fg=t["ACCENT"] if active else t["MUTED"],
#                 hover_fill=t["CARD"] if active else t["SURFACE_HOVER"],
#                 outline=t["ACCENT"] if active else t["BORDER"],
#                 radius=10, padx=16, pady=7,
#             )
#             btn.pack(side="left", padx=(0, 8))
#             self._right_tab_btns[key] = btn

#         self._right_body = tk.Frame(parent, bg=t["BG"])
#         self._right_body.pack(fill="both", expand=True)
#         self._mount_right_tab_body()

#     def _mount_right_tab_body(self) -> None:
#         for child in self._right_body.winfo_children():
#             child.destroy()
#         self._live_algo_btns.clear()
#         if self._right_tab == "compare":
#             self._build_compare_view(self._right_body)
#         elif self._right_tab == "cpu_lab":
#             self._build_cpu_lab_view(self._right_body)
#         else:
#             self._build_telemetry_view(self._right_body)

#     def _set_right_tab(self, tab: str) -> None:
#         if self._right_tab == tab:
#             return
#         self._stop_playback()
#         self._right_tab = tab
#         t = self._t
#         for key, btn in self._right_tab_btns.items():
#             active = (key == tab)
#             btn.set_colors(
#                 fill=t["CARD"] if active else t["SURFACE"],
#                 fg=t["ACCENT"] if active else t["MUTED"],
#                 hover_fill=t["CARD"] if active else t["SURFACE_HOVER"],
#                 outline=t["ACCENT"] if active else t["BORDER"],
#             )
#         self._mount_right_tab_body()
#         self._refresh_right_views()

#     def _build_compare_view(self, parent: tk.Frame) -> None:
#         t = self._t
#         gantt_card = RoundedCard(
#             parent, outer_bg=t["BG"], card_bg=t["CARD"],
#             border_color=t["BORDER"], radius=14, pad_x=12, pad_y=10, auto_height=True,
#         )
#         gantt_card.pack(fill="x", pady=(0, 10))
#         tk.Label(
#             gantt_card.body, text="CPU Execution Gantt Timeline",
#             font=(self._ui_font, 10, "bold"), bg=t["CARD"], fg=t["TEXT"], anchor="w",
#         ).pack(fill="x", pady=(0, 6))
#         self._gantt_wrap = tk.Frame(gantt_card.body, bg=t["CARD"])
#         self._gantt_wrap.pack(fill="x")

#         chart_card = RoundedCard(
#             parent, outer_bg=t["BG"], card_bg=t["CARD"],
#             border_color=t["BORDER"], radius=14, pad_x=10, pad_y=8, height=300,
#         )
#         chart_card.pack(fill="both", expand=True, pady=(0, 10))
#         self._chart_wrap = tk.Frame(chart_card.body, bg=t["CARD"])
#         self._chart_wrap.pack(fill="both", expand=True)

#         tbl_card = RoundedCard(
#             parent, outer_bg=t["BG"], card_bg=t["CARD"],
#             border_color=t["BORDER"], radius=14, pad_x=12, pad_y=10, height=195,
#         )
#         tbl_card.pack(fill="x")
#         tk.Label(
#             tbl_card.body, text="Algorithm Benchmark Summary",
#             font=(self._ui_font, 10, "bold"), bg=t["CARD"], fg=t["TEXT"], anchor="w",
#         ).pack(fill="x", pady=(0, 6))
#         cols = ("algo", "makespan", "avg_tat", "avg_wt", "avg_rt", "util", "tp", "cs")
#         self._bench_tree = ttk.Treeview(tbl_card.body, columns=cols, show="headings", style="Sim.Treeview")
#         headings = [
#             ("algo", "Algorithm", 180), ("makespan", "Makespan", 82),
#             ("avg_tat", "Avg TAT", 82), ("avg_wt", "Avg Wait", 82),
#             ("avg_rt", "Avg Resp", 82), ("util", "CPU Util", 82),
#             ("tp", "Tasks/tick", 84), ("cs", "Ctx Sw", 72),
#         ]
#         for cid, htxt, wid in headings:
#             self._bench_tree.heading(cid, text=htxt)
#             self._bench_tree.column(cid, width=wid, anchor="w" if cid == "algo" else "center")
#         self._bench_tree.pack(fill="both", expand=True)

#     def _build_cpu_lab_view(self, parent: tk.Frame) -> None:
#         t = self._t
#         ctrl = RoundedCard(
#             parent, outer_bg=t["BG"], card_bg=t["CARD"],
#             border_color=t["BORDER"], radius=14, pad_x=14, pad_y=10, auto_height=True,
#         )
#         ctrl.pack(fill="x", pady=(0, 10))

#         row1 = tk.Frame(ctrl.body, bg=t["CARD"])
#         row1.pack(fill="x", pady=(0, 8))
#         tk.Label(
#             row1, text="Scheduler:", font=(self._ui_font, 10, "bold"),
#             bg=t["CARD"], fg=t["MUTED"],
#         ).pack(side="left", padx=(0, 8))
#         self._live_algo_btns.clear()
#         for algo in ALGO_ORDER:
#             active = (self._live_algo.get() == algo)
#             col = ALGO_COLORS[algo]
#             btn = RoundedButton(
#                 row1, text=ALGO_SHORT[algo],
#                 command=lambda a=algo: self._select_live_algo(a),
#                 font=(self._ui_font, 9, "bold"),
#                 outer_bg=t["CARD"],
#                 fill=col if active else t["SURFACE"],
#                 fg="#0B1320" if active else t["TEXT_SUB"],
#                 hover_fill=col if active else t["SURFACE_HOVER"],
#                 outline=col if active else t["BORDER"],
#                 radius=9, padx=11, pady=4,
#             )
#             btn.pack(side="left", padx=(0, 6))
#             self._live_algo_btns[algo] = btn

#         row2 = tk.Frame(ctrl.body, bg=t["CARD"])
#         row2.pack(fill="x")
#         RoundedButton(
#             row2, text="Reset", command=self._reset_playback,
#             font=(self._ui_font, 9, "bold"), outer_bg=t["CARD"],
#             fill=t["SURFACE"], fg=t["TEXT"], hover_fill=t["SURFACE_HOVER"],
#             outline=t["BORDER"], radius=9, padx=12, pady=5,
#         ).pack(side="left", padx=(0, 6))
#         RoundedButton(
#             row2, text="Play / Pause", command=self._toggle_playback,
#             font=(self._ui_font, 9, "bold"), outer_bg=t["CARD"],
#             fill=t["ACCENT"], fg=t["ACCENT_FG"], hover_fill=t["ACCENT_2"],
#             radius=9, padx=14, pady=5,
#         ).pack(side="left", padx=(0, 6))
#         RoundedButton(
#             row2, text="Step +1", command=self._step_playback,
#             font=(self._ui_font, 9, "bold"), outer_bg=t["CARD"],
#             fill=t["SURFACE"], fg=t["TEXT"], hover_fill=t["SURFACE_HOVER"],
#             outline=t["BORDER"], radius=9, padx=12, pady=5,
#         ).pack(side="left", padx=(0, 10))

#         tk.Label(row2, text="Speed:", font=(self._ui_font, 9), bg=t["CARD"], fg=t["MUTED"]).pack(side="left", padx=(4, 4))
#         spd = tk.OptionMenu(row2, self._play_speed_var, "0.5x", "1x", "2x", "4x")
#         spd.configure(
#             font=(self._mono_font, 9), bg=t["SURFACE"], fg=t["TEXT"],
#             highlightthickness=0, relief="flat", bd=0,
#         )
#         spd.pack(side="left", padx=(0, 10))

#         self._tick_lbl = tk.Label(
#             row2, text="Tick 0 / 0", font=(self._mono_font, 10, "bold"),
#             bg=t["CARD"], fg=t["ACCENT"],
#         )
#         self._tick_lbl.pack(side="right", padx=(8, 0))

#         self._tick_scale = tk.Scale(
#             row2, from_=0, to=0, orient="horizontal", showvalue=False,
#             bg=t["CARD"], fg=t["ACCENT"], troughcolor=t["SURFACE"],
#             highlightthickness=0, bd=0, command=self._on_scrub_tick,
#         )
#         self._tick_scale.pack(side="left", fill="x", expand=True, padx=6)

#         core_card = RoundedCard(
#             parent, outer_bg=t["BG"], card_bg=t["CARD"],
#             border_color=t["BORDER"], radius=14, pad_x=10, pad_y=10, height=350,
#         )
#         core_card.pack(fill="both", expand=True, pady=(0, 10))
#         self._cpu_canvas = tk.Canvas(core_card.body, bg=t["CARD"], bd=0, highlightthickness=0)
#         self._cpu_canvas.pack(fill="both", expand=True)
#         self._cpu_canvas.bind("<Configure>", lambda _e: self._redraw_cpu_canvas())

#         ptbl = RoundedCard(
#             parent, outer_bg=t["BG"], card_bg=t["CARD"],
#             border_color=t["BORDER"], radius=14, pad_x=12, pad_y=10, height=195,
#         )
#         ptbl.pack(fill="x")
#         cols = ("pid", "name", "arr", "prio", "cpu", "io", "ct", "tat", "wt", "rt")
#         self._proc_tree = ttk.Treeview(ptbl.body, columns=cols, show="headings", style="Sim.Treeview")
#         for cid, htxt, wid in [
#             ("pid", "PID", 48), ("name", "Task", 135), ("arr", "Arr", 48),
#             ("prio", "Pri", 48), ("cpu", "CPU", 52), ("io", "I/O", 52),
#             ("ct", "Finish", 60), ("tat", "TAT", 55), ("wt", "Wait", 55), ("rt", "Resp", 55),
#         ]:
#             self._proc_tree.heading(cid, text=htxt)
#             self._proc_tree.column(cid, width=wid, anchor="w" if cid == "name" else "center")
#         self._proc_tree.pack(fill="both", expand=True)

#     def _build_telemetry_view(self, parent: tk.Frame) -> None:
#         t = self._t
#         mix_card = RoundedCard(
#             parent, outer_bg=t["BG"], card_bg=t["CARD"],
#             border_color=t["BORDER"], radius=14, pad_x=12, pad_y=10, height=155,
#         )
#         mix_card.pack(fill="x", pady=(0, 10))
#         self._mix_wrap = tk.Frame(mix_card.body, bg=t["CARD"])
#         self._mix_wrap.pack(fill="both", expand=True)

#         tbl_card = RoundedCard(
#             parent, outer_bg=t["BG"], card_bg=t["CARD"],
#             border_color=t["BORDER"], radius=14, pad_x=12, pad_y=10,
#         )
#         tbl_card.pack(fill="both", expand=True)
#         tk.Label(
#             tbl_card.body, text="Linux Process & Burst Profile",
#             font=(self._ui_font, 10, "bold"), bg=t["CARD"], fg=t["TEXT"], anchor="w",
#         ).pack(fill="x", pady=(0, 6))
#         cols = ("pid", "name", "cpu_ms", "io_ms", "syscalls", "insns", "pipeline")
#         self._tele_tree = ttk.Treeview(tbl_card.body, columns=cols, show="headings", style="Sim.Treeview")
#         for cid, htxt, wid in [
#             ("pid", "PID", 50), ("name", "Process / Source", 150),
#             ("cpu_ms", "Real CPU (ms)", 105), ("io_ms", "Real I/O (ms)", 100),
#             ("syscalls", "Syscalls", 80), ("insns", "x86 Insns", 85),
#             ("pipeline", "Scaled CPU/I/O Bursts (ticks)", 250),
#         ]:
#             self._tele_tree.heading(cid, text=htxt)
#             self._tele_tree.column(cid, width=wid, anchor="w" if cid in ("name", "pipeline") else "center")
#         self._tele_tree.pack(fill="both", expand=True)

#     # ── Execution Pipelines ──────────────────────────────────────────
#     def _parse_int_field(self, var: tk.StringVar, name: str, min_val: int) -> Optional[int]:
#         try:
#             v = int(var.get().strip())
#         except ValueError:
#             messagebox.showerror("Input Error", f"{name} must be an integer.")
#             return None
#         if v < min_val:
#             messagebox.showerror("Input Error", f"{name} must be >= {min_val}.")
#             return None
#         return v

#     def _parse_tick_scale(self) -> Optional[float]:
#         raw = self._tick_scale_var.get()
#         if raw == "Auto":
#             return None
#         try:
#             return float(raw.split()[0])
#         except (ValueError, IndexError):
#             return None

#     def _run_c_pipeline(self) -> None:
#         if self._running_job:
#             return
#         self._save_c_editor_state()
#         quantum = self._parse_int_field(self._quantum_var, "RR Quantum", 1)
#         cs_cost = self._parse_int_field(self._cs_cost_var, "Context Switch Cost", 0)
#         if quantum is None or cs_cost is None:
#             return

#         submode = self._c_submode.get()
#         opt = self._opt_level.get()
#         tick_ms = self._parse_tick_scale()
#         single_code = self._single_c_code
#         multi_items = [
#             (str(it["name"]), int(it["arrival"]), int(it["priority"]), str(it["code"]))  # type: ignore[arg-type]
#             for it in self._multi_c_items
#         ]

#         self._running_job = True
#         if self._run_c_btn is not None:
#             self._run_c_btn.set_enabled(False)
#             self._run_c_btn.set_text("Compiling & Profiling...")
#         self._set_status("Compiling with gcc & profiling on Linux CPU...", self._t["AMBER"])

#         def _worker() -> None:
#             try:
#                 if submode == "single_c":
#                     report = profile_c_program(single_code, opt_level=opt, tick_scale_ms=tick_ms)
#                 else:
#                     report = profile_multi_c_programs(multi_items, opt_level=opt, tick_scale_ms=tick_ms)

#                 results: Dict[str, CpuSimResult] = {}
#                 for algo in ALGO_ORDER:
#                     self._ui_queue.put(lambda a=algo: self._set_status(f"Simulating {a}...", self._t["ACCENT"]))
#                     results[algo] = run_cpu_sim(algo, report.processes, quantum=quantum, cs_cost=cs_cost)

#                 self._ui_queue.put(lambda: self._on_c_success(report, results))
#             except CompileError as exc:
#                 self._ui_queue.put(lambda err=str(exc): self._on_compile_error(err))
#             except Exception:
#                 tb = traceback.format_exc()
#                 log.error("C Pipeline error:\n%s", tb)
#                 self._ui_queue.put(lambda msg=tb: self._on_runtime_error(msg))

#         threading.Thread(target=_worker, daemon=True).start()

#     def _restore_c_run_button(self) -> None:
#         self._running_job = False
#         if self._run_c_btn is not None and self._run_c_btn.winfo_exists():
#             self._run_c_btn.set_text("Compile, Profile & Simulate")
#             self._run_c_btn.set_enabled(True)

#     def _on_c_success(self, report: CProfileReport, results: Dict[str, CpuSimResult]) -> None:
#         self._restore_c_run_button()
#         self._profile_report = report
#         self._sim_results = results
#         self._live_tick = 0
#         if self._live_algo.get() not in results and results:
#             self._live_algo.set(next(iter(results.keys())))
#         self._set_status(
#             f"Compiled in {report.compile_ms:.0f} ms  •  Profiled {len(report.processes)} task(s)  •  All 5 algorithms simulated",
#             self._t["GREEN"],
#         )
#         self._refresh_single_proc_banner()
#         self._render_drawer_content()
#         self._refresh_kpi_cards()
#         self._refresh_right_views()

#     def _clone_single_to_workload(self) -> None:
#         """Clone a single-process C profile into 4 heterogeneous tasks for comparison."""
#         if not self._profile_report or not self._profile_report.processes:
#             return
#         quantum = self._parse_int_field(self._quantum_var, "RR Quantum", 1) or DEFAULT_QUANTUM
#         cs_cost = self._parse_int_field(self._cs_cost_var, "Context Switch Cost", 0) or 0
#         base = self._profile_report.processes[0]
#         base_cpu = max(base.total_cpu, 4)
#         base_io = max(base.total_io, 2)
#         cloned = [
#             BurstProcess(1, f"{base.name}-Heavy", 0, 3, [base_cpu * 2], base.real_cpu_ms * 2, 0.0, base.real_cpu_ms * 2, base.instruction_count, base.syscall_count, total_cpu=base_cpu * 2, total_io=0),
#             BurstProcess(2, f"{base.name}-Fast", 1, 1, [max(2, base_cpu // 2)], base.real_cpu_ms * 0.5, 0.0, base.real_cpu_ms * 0.5, base.instruction_count, base.syscall_count, total_cpu=max(2, base_cpu // 2), total_io=0),
#             BurstProcess(3, f"{base.name}-IO", 2, 0, [max(2, base_cpu // 3), base_io, max(2, base_cpu // 3)], base.real_cpu_ms * 0.7, base.real_io_ms, base.real_wall_ms, base.instruction_count, base.syscall_count, total_cpu=2 * max(2, base_cpu // 3), total_io=base_io),
#             BurstProcess(4, f"{base.name}-Med", 3, 2, [base_cpu], base.real_cpu_ms, 0.0, base.real_cpu_ms, base.instruction_count, base.syscall_count, total_cpu=base_cpu, total_io=0),
#         ]
#         self._profile_report.processes = cloned
#         self._profile_report.notes.append("Synthesized 4-task workload from single C process.")
#         results = {algo: run_cpu_sim(algo, cloned, quantum=quantum, cs_cost=cs_cost) for algo in ALGO_ORDER}
#         self._on_c_success(self._profile_report, results)

#     def _run_manual_pipeline(self) -> None:
#         if self._running_job:
#             return
#         self._save_manual_state()
#         quantum = self._parse_int_field(self._quantum_var, "RR Quantum", 1)
#         cs_cost = self._parse_int_field(self._cs_cost_var, "Context Switch Cost", 0)
#         if quantum is None or cs_cost is None:
#             return

#         procs: List[BurstProcess] = []
#         for idx, tup in enumerate(self._manual_data, 1):
#             try:
#                 pid_ = int(tup[0])
#                 arr = int(tup[1])
#                 cpu_b = int(tup[2])
#                 prio = int(tup[3] or "0")
#                 io_b = int(tup[4] or "0")
#             except ValueError:
#                 messagebox.showerror("Input Error", f"Row {idx}: all fields must be integers.")
#                 return
#             if cpu_b <= 0:
#                 messagebox.showerror("Input Error", f"Row {idx}: CPU burst must be > 0.")
#                 return
#             bursts = [cpu_b, io_b, max(1, cpu_b // 2)] if io_b > 0 else [cpu_b]
#             procs.append(
#                 BurstProcess(
#                     pid=pid_, name=f"Task-{pid_}", arrival=arr, priority=prio, bursts=bursts,
#                     total_cpu=sum(bursts[0::2]), total_io=sum(bursts[1::2]),
#                 )
#             )

#         algos = ALGO_ORDER if self._manual_mode.get() == "compare" else [self._manual_algo.get()]
#         self._running_job = True
#         if self._run_manual_btn is not None:
#             self._run_manual_btn.set_enabled(False)
#             self._run_manual_btn.set_text("Simulating...")

#         def _worker() -> None:
#             try:
#                 res = {a: run_cpu_sim(a, procs, quantum=quantum, cs_cost=cs_cost) for a in algos}
#                 self._ui_queue.put(lambda: self._on_manual_success(res))
#             except Exception:
#                 tb = traceback.format_exc()
#                 log.error("Manual sim error:\n%s", tb)
#                 self._ui_queue.put(lambda msg=tb: self._on_runtime_error(msg))

#         threading.Thread(target=_worker, daemon=True).start()

#     def _on_manual_success(self, results: Dict[str, CpuSimResult]) -> None:
#         self._running_job = False
#         if self._run_manual_btn is not None and self._run_manual_btn.winfo_exists():
#             self._run_manual_btn.set_text("Run CPU Simulation")
#             self._run_manual_btn.set_enabled(True)
#         self._profile_report = None
#         self._sim_results = results
#         self._live_tick = 0
#         if self._live_algo.get() not in results and results:
#             self._live_algo.set(next(iter(results.keys())))
#         self._set_status("CPU Simulation complete", self._t["GREEN"])
#         self._refresh_kpi_cards()
#         self._refresh_right_views()

#     def _on_compile_error(self, err: str) -> None:
#         self._restore_c_run_button()
#         self._set_status("GCC compilation failed — check error details", self._t["RED"])
#         messagebox.showerror("GCC Compilation Error", err[:1800])

#     def _on_runtime_error(self, tb: str) -> None:
#         self._restore_c_run_button()
#         if self._run_manual_btn is not None and self._run_manual_btn.winfo_exists():
#             self._run_manual_btn.set_text("Run CPU Simulation")
#             self._run_manual_btn.set_enabled(True)
#         self._set_status("Execution error — see debug log", self._t["RED"])
#         short = tb.strip().splitlines()[-1]
#         messagebox.showerror("Simulation Error", f"{short}\n\nLog: {LOG_FILE}")

#     # ── Refresh Views & Live CPU Playback ────────────────────────────
#     def _refresh_kpi_cards(self) -> None:
#         t = self._t
#         res = self._sim_results
#         if not res:
#             for val_lbl, sub_lbl in self._kpi_cards:
#                 val_lbl.configure(text="—", fg=t["TEXT"])
#                 sub_lbl.configure(text="Awaiting simulation")
#             return

#         names = list(res.keys())
#         best_wt = min(names, key=lambda n: res[n].avg_wt)
#         best_rt = min(names, key=lambda n: res[n].avg_rt)
#         best_util = max(names, key=lambda n: res[n].cpu_util)

#         self._kpi_cards[0][0].configure(text=ALGO_SHORT[best_wt], fg=ALGO_COLORS[best_wt])
#         self._kpi_cards[0][1].configure(text=f"Avg TAT {res[best_wt].avg_tat:.2f} • Lowest wait")
#         self._kpi_cards[1][0].configure(text=f"{res[best_wt].avg_wt:.2f} ticks", fg=t["ACCENT"])
#         worst_wt = max(res[n].avg_wt for n in names)
#         self._kpi_cards[1][1].configure(text=f"vs {worst_wt:.2f} worst ({ALGO_SHORT[best_wt]})")
#         self._kpi_cards[2][0].configure(text=f"{res[best_util].cpu_util:.1f}%", fg=t["INDIGO"])
#         self._kpi_cards[2][1].configure(text=f"{res[best_util].busy_ticks}/{res[best_util].makespan} busy ticks")
#         self._kpi_cards[3][0].configure(text=f"{res[best_rt].avg_rt:.2f} / {res[best_rt].context_switches} cs", fg=t["AMBER"])
#         self._kpi_cards[3][1].configure(text=f"Fastest response: {ALGO_SHORT[best_rt]}")

#     def _refresh_right_views(self) -> None:
#         t = self._t
#         res = self._sim_results

#         if self._right_tab == "compare":
#             if res:
#                 draw_gantt_chart(self._gantt_wrap, res, self._ui_font, self._mono_font, t)
#                 if len(res) > 1:
#                     draw_compare_chart(self._chart_wrap, res, self._ui_font, self._mono_font, t)
#                 else:
#                     only = next(iter(res.values()))
#                     draw_single_chart(self._chart_wrap, only, self._ui_font, self._mono_font, t)
#                 for row_id in self._bench_tree.get_children():
#                     self._bench_tree.delete(row_id)
#                 best_wt = min(res.keys(), key=lambda n: res[n].avg_wt)
#                 for name in res:
#                     r = res[name]
#                     tag = "  ★" if (len(res) > 1 and name == best_wt) else ""
#                     self._bench_tree.insert(
#                         "", "end",
#                         values=(
#                             f"{ALGO_FULL.get(name, name)}{tag}",
#                             r.makespan, f"{r.avg_tat:.2f}", f"{r.avg_wt:.2f}",
#                             f"{r.avg_rt:.2f}", f"{r.cpu_util:.1f}%",
#                             f"{r.throughput:.3f}", r.context_switches,
#                         ),
#                     )
#             else:
#                 draw_placeholder(self._gantt_wrap, self._ui_font, t, "Gantt timeline appears after simulation", height=130)
#                 draw_placeholder(self._chart_wrap, self._ui_font, t)
#                 for row_id in self._bench_tree.get_children():
#                     self._bench_tree.delete(row_id)

#         elif self._right_tab == "cpu_lab":
#             self._refresh_cpu_lab_view()

#         elif self._right_tab == "telemetry":
#             rep = self._profile_report
#             for row_id in self._tele_tree.get_children():
#                 self._tele_tree.delete(row_id)
#             if rep:
#                 draw_instruction_mix_chart(self._mix_wrap, rep.inst_mix, self._ui_font, self._mono_font, t)
#                 for p in rep.processes:
#                     pipe = " -> ".join(f"{'CPU' if i % 2 == 0 else 'I/O'}({b})" for i, b in enumerate(p.bursts))
#                     self._tele_tree.insert(
#                         "", "end",
#                         values=(
#                             f"P{p.pid}", p.name, f"{p.real_cpu_ms:.2f}",
#                             f"{p.real_io_ms:.2f}", p.syscall_count, p.instruction_count, pipe,
#                         ),
#                     )
#             else:
#                 draw_placeholder(
#                     self._mix_wrap, self._ui_font, t,
#                     "Compile and run a C program to inspect its x86-64 hardware profile",
#                 )

#     def _refresh_cpu_lab_view(self) -> None:
#         res = self._sim_results
#         cur_res = res.get(self._live_algo.get()) or (next(iter(res.values())) if res else None)
#         for row_id in self._proc_tree.get_children():
#             self._proc_tree.delete(row_id)
#         if cur_res and cur_res.ticks:
#             max_t = len(cur_res.ticks) - 1
#             self._live_tick = max(0, min(self._live_tick, max_t))
#             self._tick_scale.configure(from_=0, to=max_t)
#             self._tick_scale.set(self._live_tick)
#             self._tick_lbl.configure(text=f"Tick {self._live_tick} / {max_t}")
#             for p in cur_res.processes:
#                 self._proc_tree.insert(
#                     "", "end",
#                     values=(
#                         f"P{p.pid}", p.name, p.arrival, p.priority,
#                         p.total_cpu, p.total_io, p.completion,
#                         p.turnaround, p.waiting, p.response,
#                     ),
#                 )
#         else:
#             self._tick_scale.configure(from_=0, to=0)
#             self._tick_scale.set(0)
#             self._tick_lbl.configure(text="Tick 0 / 0")
#         self._redraw_cpu_canvas()

#     def _redraw_cpu_canvas(self) -> None:
#         if not hasattr(self, "_cpu_canvas") or not self._cpu_canvas.winfo_exists():
#             return
#         cur_res = self._sim_results.get(self._live_algo.get()) or (
#             next(iter(self._sim_results.values())) if self._sim_results else None
#         )
#         asm = self._profile_report.inst_mix.asm_lines if self._profile_report else None
#         draw_cpu_core_canvas(
#             self._cpu_canvas, cur_res, self._live_tick,
#             self._ui_font, self._mono_font, self._t, asm_lines=asm,
#         )

#     def _select_live_algo(self, algo: str) -> None:
#         if self._live_algo.get() == algo:
#             return
#         self._stop_playback()
#         self._live_algo.set(algo)
#         self._live_tick = 0
#         t = self._t
#         for key, btn in self._live_algo_btns.items():
#             active = (key == algo)
#             col = ALGO_COLORS[key]
#             btn.set_colors(
#                 fill=col if active else t["SURFACE"],
#                 fg="#0B1320" if active else t["TEXT_SUB"],
#                 hover_fill=col if active else t["SURFACE_HOVER"],
#                 outline=col if active else t["BORDER"],
#             )
#         self._refresh_cpu_lab_view()

#     def _sync_tick_label(self) -> None:
#         if not hasattr(self, "_tick_lbl") or not self._tick_lbl.winfo_exists():
#             return
#         cur_res = self._sim_results.get(self._live_algo.get())
#         max_t = (len(cur_res.ticks) - 1) if (cur_res and cur_res.ticks) else 0
#         self._tick_lbl.configure(text=f"Tick {self._live_tick} / {max_t}")

#     def _on_scrub_tick(self, val: str) -> None:
#         self._live_tick = int(float(val))
#         self._sync_tick_label()
#         self._redraw_cpu_canvas()

#     def _reset_playback(self) -> None:
#         self._stop_playback()
#         self._live_tick = 0
#         if hasattr(self, "_tick_scale") and self._tick_scale.winfo_exists():
#             self._tick_scale.set(0)
#         self._sync_tick_label()
#         self._redraw_cpu_canvas()

#     def _step_playback(self) -> None:
#         self._stop_playback()
#         cur_res = self._sim_results.get(self._live_algo.get())
#         if not cur_res or not cur_res.ticks:
#             return
#         if self._live_tick < len(cur_res.ticks) - 1:
#             self._live_tick += 1
#             self._tick_scale.set(self._live_tick)
#             self._sync_tick_label()
#             self._redraw_cpu_canvas()

#     def _toggle_playback(self) -> None:
#         if self._playing:
#             self._stop_playback()
#             return
#         cur_res = self._sim_results.get(self._live_algo.get())
#         if not cur_res or not cur_res.ticks:
#             return
#         if self._live_tick >= len(cur_res.ticks) - 1:
#             self._live_tick = 0
#         self._playing = True
#         self._advance_playback()

#     def _advance_playback(self) -> None:
#         if not self._playing or not hasattr(self, "_tick_scale") or not self._tick_scale.winfo_exists():
#             self._playing = False
#             return
#         cur_res = self._sim_results.get(self._live_algo.get())
#         if not cur_res or not cur_res.ticks:
#             self._playing = False
#             return
#         self._tick_scale.set(self._live_tick)
#         self._sync_tick_label()
#         self._redraw_cpu_canvas()
#         if self._live_tick >= len(cur_res.ticks) - 1:
#             self._playing = False
#             return
#         self._live_tick += 1
#         speed_map = {"0.5x": 650, "1x": 350, "2x": 160, "4x": 75}
#         delay = speed_map.get(self._play_speed_var.get(), 350)
#         self._play_job = self.after(delay, self._advance_playback)

#     def _stop_playback(self) -> None:
#         self._playing = False
#         if self._play_job is not None:
#             try:
#                 self.after_cancel(self._play_job)
#             except tk.TclError:
#                 pass
#             self._play_job = None

#     def _set_status(self, msg: str, color: Optional[str] = None) -> None:
#         self._status_var.set(msg)
#         if hasattr(self, "_status_lbl") and self._status_lbl.winfo_exists():
#             self._status_lbl.configure(fg=color or self._t["ACCENT"])
#         log.debug("STATUS: %s", msg)


"""Main desktop application window for the CPU Scheduling Simulator."""

import os
import queue
import re
import threading
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
import traceback
from typing import Dict, List, Optional, Tuple

from .backend import run_cpu_sim
from .c_profiler import CompileError, profile_c_program, profile_multi_c_programs
from .charts import (
    draw_compare_chart,
    draw_cpu_core_canvas,
    draw_gantt_chart,
    draw_instruction_mix_chart,
    draw_placeholder,
    draw_single_chart,
)
from .code_editor import CCodeEditor
from .config import (
    ALGO_COLORS,
    ALGO_FULL,
    ALGO_ORDER,
    ALGO_SHORT,
    C_EXE,
    DARK_THEME,
    DEFAULT_QUANTUM,
    LIGHT_THEME,
    LOG_FILE,
    MAX_PROC,
    log,
    resolve_fonts,
)
from .debug_console import DebugConsole
from .models import (
    C_PRESETS,
    MULTI_C_PRESETS,
    BurstProcess,
    CProfileReport,
    CpuSimResult,
)
from .widgets import RoundedButton, RoundedCard, draw_rounded_rect
from . import mono_theme

mono_theme.apply(DARK_THEME, LIGHT_THEME, ALGO_COLORS)


class SchedulerApp(tk.Tk):
    """Main desktop workstation for simulating real C programs & CPU scheduling."""

    def __init__(self) -> None:
        super().__init__()
        self.title("CPU Scheduling Simulator")

        sw = self.winfo_screenwidth()
        sh = self.winfo_screenheight()
        win_w = min(1560, max(1220, sw - 80))
        win_h = min(940, max(780, sh - 80))
        pos_x = max(0, (sw - win_w) // 2)
        pos_y = max(0, (sh - win_h) // 2)
        self.geometry(f"{win_w}x{win_h}+{pos_x}+{pos_y}")
        self.minsize(1160, 740)

        self._ui_font, self._mono_font = resolve_fonts(self)
        self._theme_name = "dark"
        self._t: Dict[str, str] = DARK_THEME

        # Persistent Workspace State
        self._workspace = tk.StringVar(value="c_studio")  # "c_studio" | "manual"
        self._c_submode = tk.StringVar(value="single_c")  # "single_c" | "multi_c"
        self._manual_mode = tk.StringVar(value="compare")  # "single" | "compare"
        self._manual_algo = tk.StringVar(value="FCFS")
        self._opt_level = tk.StringVar(value="-O0")
        self._tick_scale_var = tk.StringVar(value="Auto")
        self._quantum_var = tk.StringVar(value=str(DEFAULT_QUANTUM))
        self._cs_cost_var = tk.StringVar(value="1")

        self._preset_name = tk.StringVar(value="Convoy Effect (fork)")
        self._single_c_code = C_PRESETS["Convoy Effect (fork)"]
        self._multi_c_items: List[Dict[str, object]] = [
            {"name": n, "arrival": a, "priority": p, "code": c}
            for n, a, p, c in MULTI_C_PRESETS
        ]
        self._multi_selected_idx = 0
        self._loading_multi_meta = False

        self._manual_data: List[Tuple[str, str, str, str, str]] = [
            ("1", "0", "8", "3", "0"),
            ("2", "1", "4", "1", "2"),
            ("3", "2", "2", "0", "0"),
            ("4", "3", "5", "2", "3"),
            ("5", "4", "3", "4", "0"),
        ]
        self._manual_rows: List[List[tk.Entry]] = []

        # Simulation & Profiler Results
        self._profile_report: Optional[CProfileReport] = None
        self._sim_results: Dict[str, CpuSimResult] = {}
        self._right_tab = "compare"   # "compare" | "cpu_lab" | "telemetry"
        self._drawer_tab = "stdout"   # "stdout" | "bursts" | "asm"
        self._live_algo = tk.StringVar(value="SRTF")
        self._live_tick = 0
        self._playing = False
        self._play_job: Optional[str] = None
        self._play_speed_var = tk.StringVar(value="1x")
        self._running_job = False
        self._status_var = tk.StringVar(
            value="Ready — Choose a C program or manual workload, then click Run"
        )

        self._debug_win: Optional[DebugConsole] = None
        self._root_container: Optional[tk.Frame] = None
        self._ui_queue: queue.Queue = queue.Queue()

        # Widget registries for in-place state updates (no destructive rebuilds)
        self._ws_btns: Dict[str, RoundedButton] = {}
        self._c_submode_btns: Dict[str, RoundedButton] = {}
        self._preset_btns: Dict[str, RoundedButton] = {}
        self._multi_tab_btns: List[RoundedButton] = []
        self._drawer_btns: Dict[str, RoundedButton] = {}
        self._right_tab_btns: Dict[str, RoundedButton] = {}
        self._live_algo_btns: Dict[str, RoundedButton] = {}
        self._run_c_btn: Optional[RoundedButton] = None
        self._run_manual_btn: Optional[RoundedButton] = None

        log.debug("App started. C backend: %s (exists=%s)", C_EXE, os.path.isfile(C_EXE))
        self._build_all()
        self._poll_ui_queue()

    def _poll_ui_queue(self) -> None:
        self._drain_ui_queue()
        if self.winfo_exists():
            self.after(50, self._poll_ui_queue)

    def _drain_ui_queue(self) -> None:
        while True:
            try:
                cb = self._ui_queue.get_nowait()
            except queue.Empty:
                break
            cb()

    # ── State Persistence Helpers ─────────────────────────────────────
    def _save_c_editor_state(self) -> None:
        """Persist current C editor text into the active submode's backing store."""
        if not hasattr(self, "_c_editor") or not self._c_editor.winfo_exists():
            return
        code = self._c_editor.get_code()
        if self._c_submode.get() == "single_c":
            self._single_c_code = code
        elif 0 <= self._multi_selected_idx < len(self._multi_c_items):
            self._multi_c_items[self._multi_selected_idx]["code"] = code

    def _save_manual_state(self) -> None:
        """Persist manual table entries into `self._manual_data`."""
        if not self._manual_rows:
            return
        saved: List[Tuple[str, str, str, str, str]] = []
        for row in self._manual_rows:
            try:
                if not row[0].winfo_exists():
                    return
                vals = tuple(e.get().strip() for e in row)
            except tk.TclError:
                return
            if any(vals):
                saved.append(vals)  # type: ignore[arg-type]
        if saved:
            self._manual_data = saved

    def _save_active_state(self) -> None:
        """Persist state from whichever workspace is currently mounted."""
        if self._workspace.get() == "c_studio":
            self._save_c_editor_state()
        else:
            self._save_manual_state()

    # ── Top-level Build & Theme Toggle ────────────────────────────────
    def _build_all(self) -> None:
        self._stop_playback()
        if self._root_container is not None:
            self._root_container.destroy()

        self._ws_btns.clear()
        self._c_submode_btns.clear()
        self._preset_btns.clear()
        self._multi_tab_btns.clear()
        self._drawer_btns.clear()
        self._right_tab_btns.clear()
        self._live_algo_btns.clear()
        self._manual_rows = []
        self._run_c_btn = None
        self._run_manual_btn = None

        t = self._t
        self.configure(bg=t["BG"])
        self._configure_ttk_styles()

        root = tk.Frame(self, bg=t["BG"])
        root.pack(fill="both", expand=True)
        self._root_container = root

        self._build_header(root)
        self._build_body(root)
        self._refresh_kpi_cards()
        self._refresh_right_views()

    def _toggle_theme(self) -> None:
        self._save_active_state()
        self._theme_name = "light" if self._theme_name == "dark" else "dark"
        self._t = DARK_THEME if self._theme_name == "dark" else LIGHT_THEME
        self._build_all()

    def _configure_ttk_styles(self) -> None:
        t = self._t
        style = ttk.Style(self)
        try:
            style.theme_use("clam")
        except tk.TclError:
            pass
        style.configure(
            "Sim.Treeview",
            background=t["CARD"],
            foreground=t["TEXT"],
            fieldbackground=t["CARD"],
            borderwidth=0,
            rowheight=26,
            font=(self._mono_font, 10),
        )
        style.configure(
            "Sim.Treeview.Heading",
            background=t["SURFACE"],
            foreground=t["TEXT"],
            relief="flat",
            padding=(6, 4),
            font=(self._ui_font, 9, "bold"),
        )
        style.map(
            "Sim.Treeview",
            background=[("selected", t["SURFACE_HOVER"])],
            foreground=[("selected", t["TEXT"])],
        )

    # ── Command Header ───────────────────────────────────────────────
    def _build_header(self, parent: tk.Frame) -> None:
        t = self._t
        outer = tk.Frame(parent, bg=t["BG"])
        outer.pack(fill="x", padx=12, pady=(10, 0))

        bar = RoundedCard(
            outer,
            outer_bg=t["BG"],
            card_bg=t["CARD"],
            border_color=t["BORDER"],
            radius=14,
            pad_x=12,
            pad_y=8,
            auto_height=True,
        )
        bar.pack(fill="x")

        # Rounded CPU emblem
        logo = tk.Canvas(bar.body, width=38, height=38, bg=t["CARD"], bd=0, highlightthickness=0)
        logo.pack(side="left", padx=(0, 12))
        draw_rounded_rect(
            logo, 6, 6, 32, 32, radius=7,
            fill=t["ACCENT_SOFT"], outline=t["ACCENT"], width=1.8,
        )
        draw_rounded_rect(logo, 13, 13, 25, 25, radius=3, fill=t["ACCENT"], outline="")
        for offset in (13, 19, 25):
            logo.create_line(offset, 2, offset, 6, fill=t["ACCENT"], width=1.8)
            logo.create_line(offset, 32, offset, 36, fill=t["ACCENT"], width=1.8)
            logo.create_line(2, offset, 6, offset, fill=t["ACCENT"], width=1.8)
            logo.create_line(32, offset, 36, offset, fill=t["ACCENT"], width=1.8)

        title_box = tk.Frame(bar.body, bg=t["CARD"])
        title_box.pack(side="left")
        tk.Label(
            title_box,
            text="CPU Scheduling Simulator",
            font=(self._ui_font, 14, "bold"),
            bg=t["CARD"],
            fg=t["TEXT"],
        ).pack(anchor="w")
        tk.Label(
            title_box,
            text="Real C Profiling  •  Algorithm Comparison  •  Tick-by-Tick CPU Lab",
            font=(self._ui_font, 9),
            bg=t["CARD"],
            fg=t["MUTED"],
        ).pack(anchor="w")

        # Segmented Workspace Switcher
        nav_wrap = RoundedCard(
            bar.body,
            outer_bg=t["CARD"],
            card_bg=t["SURFACE"],
            border_color=t["BORDER"],
            radius=12,
            pad_x=4,
            pad_y=4,
            auto_height=True,
        )
        nav_wrap.pack(side="left", padx=(28, 12))
        for key, lbl in (("c_studio", "C Program Studio"), ("manual", "Manual Workload")):
            active = (self._workspace.get() == key)
            btn = RoundedButton(
                nav_wrap.body,
                text=lbl,
                command=lambda k=key: self._switch_workspace(k),
                font=(self._ui_font, 10, "bold"),
                outer_bg=t["SURFACE"],
                fill=t["ACCENT"] if active else t["SURFACE"],
                fg=t["ACCENT_FG"] if active else t["TEXT_SUB"],
                hover_fill=t["ACCENT_2"] if active else t["SURFACE_HOVER"],
                radius=9,
                padx=14,
                pady=6,
            )
            btn.pack(side="left", padx=2)
            self._ws_btns[key] = btn

        # Right Header Controls
        RoundedButton(
            bar.body,
            text="Debug Log",
            command=self._open_debug,
            font=(self._ui_font, 9, "bold"),
            outer_bg=t["CARD"],
            fill=t["SURFACE"],
            fg=t["ACCENT"],
            hover_fill=t["SURFACE_HOVER"],
            outline=t["BORDER"],
            radius=10,
            padx=12,
            pady=6,
        ).pack(side="right", padx=(8, 0))

        RoundedButton(
            bar.body,
            text="Light Theme" if t["name"] == "dark" else "Dark Theme",
            command=self._toggle_theme,
            font=(self._ui_font, 9, "bold"),
            outer_bg=t["CARD"],
            fill=t["SURFACE"],
            fg=t["TEXT_SUB"],
            hover_fill=t["SURFACE_HOVER"],
            outline=t["BORDER"],
            radius=10,
            padx=12,
            pady=6,
        ).pack(side="right", padx=6)

        # Quantum & Context Switch Cost settings
        cfg_box = tk.Frame(bar.body, bg=t["CARD"])
        cfg_box.pack(side="right", padx=(8, 14))
        for lbl, var in (("RR Quantum:", self._quantum_var), ("CS Cost:", self._cs_cost_var)):
            tk.Label(
                cfg_box, text=lbl, font=(self._ui_font, 9, "bold"),
                bg=t["CARD"], fg=t["MUTED"],
            ).pack(side="left", padx=(10, 5))
            ent_card = RoundedCard(
                cfg_box, outer_bg=t["CARD"], card_bg=t["SURFACE"],
                border_color=t["BORDER"], radius=8, pad_x=6, pad_y=3, auto_height=True,
            )
            ent_card.pack(side="left")
            tk.Entry(
                ent_card.body, textvariable=var, width=3,
                font=(self._mono_font, 10, "bold"),
                bg=t["SURFACE"], fg=t["ACCENT"],
                insertbackground=t["ACCENT"],
                relief="flat", bd=0, justify="center",
            ).pack()

    def _switch_workspace(self, ws: str) -> None:
        if self._workspace.get() == ws:
            return
        self._save_active_state()
        self._workspace.set(ws)
        t = self._t
        for key, btn in self._ws_btns.items():
            active = (key == ws)
            btn.set_colors(
                fill=t["ACCENT"] if active else t["SURFACE"],
                fg=t["ACCENT_FG"] if active else t["TEXT_SUB"],
                hover_fill=t["ACCENT_2"] if active else t["SURFACE_HOVER"],
            )
        self._mount_left_workspace()

    def _open_debug(self) -> None:
        if self._debug_win is None or not self._debug_win.winfo_exists():
            self._debug_win = DebugConsole(self, self._ui_font, self._mono_font, self._t)
        else:
            self._debug_win.lift()
            self._debug_win.focus_force()

    # ── Main Split Panes ─────────────────────────────────────────────
    def _build_body(self, parent: tk.Frame) -> None:
        t = self._t
        paned = tk.PanedWindow(
            parent,
            orient="horizontal",
            bg=t["BG"],
            sashwidth=6,
            sashrelief="flat",
            bd=0,
        )
        paned.pack(fill="both", expand=True, padx=12, pady=(8, 6))

        self._left_card = RoundedCard(
            paned,
            outer_bg=t["BG"],
            card_bg=t["CARD"],
            border_color=t["BORDER"],
            radius=14,
            pad_x=12,
            pad_y=10,
        )
        right_wrap = tk.Frame(paned, bg=t["BG"])

        paned.add(self._left_card, minsize=470, width=580)
        paned.add(right_wrap, minsize=560)

        self._mount_left_workspace()
        self._build_right_panel(right_wrap)

        # Bottom Rounded Status Bar
        s_outer = tk.Frame(parent, bg=t["BG"])
        s_outer.pack(fill="x", side="bottom", padx=12, pady=(0, 8))
        sbar = RoundedCard(
            s_outer,
            outer_bg=t["BG"],
            card_bg=t["CARD"],
            border_color=t["BORDER"],
            radius=12,
            pad_x=14,
            pad_y=6,
            auto_height=True,
        )
        sbar.pack(fill="x")
        self._status_lbl = tk.Label(
            sbar.body, textvariable=self._status_var,
            font=(self._ui_font, 10), bg=t["CARD"], fg=t["ACCENT"], anchor="w",
        )
        self._status_lbl.pack(fill="x")

    def _mount_left_workspace(self) -> None:
        """Populate the left rounded card without disturbing the header or right pane."""
        body = self._left_card.body
        for child in body.winfo_children():
            child.destroy()
        self._c_submode_btns.clear()
        self._preset_btns.clear()
        self._multi_tab_btns.clear()
        self._drawer_btns.clear()
        self._manual_rows = []
        self._run_c_btn = None
        self._run_manual_btn = None

        if self._workspace.get() == "c_studio":
            self._build_c_studio_left(body)
        else:
            self._build_manual_left(body)

    # ── LEFT PANE: C Program Studio ──────────────────────────────────
    def _build_c_studio_left(self, parent: tk.Frame) -> None:
        t = self._t
        top = tk.Frame(parent, bg=t["CARD"])
        top.pack(fill="x", pady=(0, 10))

        sub_pill = RoundedCard(
            top, outer_bg=t["CARD"], card_bg=t["SURFACE"],
            border_color=t["BORDER"], radius=11, pad_x=4, pad_y=4, auto_height=True,
        )
        sub_pill.pack(side="left")
        for key, lbl in (("single_c", "Single / Fork C"), ("multi_c", "Multi-C Suite")):
            active = (self._c_submode.get() == key)
            btn = RoundedButton(
                sub_pill.body, text=lbl,
                command=lambda k=key: self._switch_c_submode(k),
                font=(self._ui_font, 9, "bold"),
                outer_bg=t["SURFACE"],
                fill=t["INDIGO"] if active else t["SURFACE"],
                fg=t["CARD"] if active else t["TEXT_SUB"],
                hover_fill=t["INDIGO"] if active else t["SURFACE_HOVER"],
                radius=8, padx=12, pady=5,
            )
            btn.pack(side="left", padx=2)
            self._c_submode_btns[key] = btn

        RoundedButton(
            top, text="Save .c", command=self._save_c_file,
            font=(self._ui_font, 9), outer_bg=t["CARD"],
            fill=t["SURFACE"], fg=t["TEXT_SUB"], hover_fill=t["SURFACE_HOVER"],
            outline=t["BORDER"], radius=9, padx=10, pady=5,
        ).pack(side="right", padx=(6, 0))
        RoundedButton(
            top, text="Open .c", command=self._load_c_file,
            font=(self._ui_font, 9), outer_bg=t["CARD"],
            fill=t["SURFACE"], fg=t["TEXT_SUB"], hover_fill=t["SURFACE_HOVER"],
            outline=t["BORDER"], radius=9, padx=10, pady=5,
        ).pack(side="right")

        # Sub-toolbar host (presets for Single C, or file tabs + metadata for Multi-C)
        self._c_toolbar_host = tk.Frame(parent, bg=t["CARD"])
        self._c_toolbar_host.pack(fill="x", pady=(0, 10))
        self._populate_c_toolbar()

        # Syntax-Highlighted C Editor inside rounded container
        editor_card = RoundedCard(
            parent, outer_bg=t["CARD"], card_bg=t["EDITOR_BG"],
            border_color=t["BORDER"], radius=12, pad_x=4, pad_y=4,
        )
        editor_card.pack(fill="both", expand=True, pady=(0, 10))
        self._c_editor = CCodeEditor(editor_card.body, self._mono_font, theme=t, height=15)
        self._c_editor.pack(fill="both", expand=True)
        self._load_active_c_into_editor()

        # Compiler & Run Action Row
        act_card = RoundedCard(
            parent, outer_bg=t["CARD"], card_bg=t["SURFACE"],
            border_color=t["BORDER"], radius=12, pad_x=10, pad_y=8, auto_height=True,
        )
        act_card.pack(fill="x", pady=(0, 10))

        tk.Label(
            act_card.body, text="Opt:", font=(self._ui_font, 9, "bold"),
            bg=t["SURFACE"], fg=t["MUTED"],
        ).pack(side="left", padx=(0, 4))
        opt_menu = tk.OptionMenu(act_card.body, self._opt_level, "-O0", "-O1", "-O2")
        opt_menu.configure(
            font=(self._mono_font, 9, "bold"), bg=t["CARD"], fg=t["TEXT"],
            highlightthickness=0, relief="flat", activebackground=t["SURFACE_HOVER"],
            bd=0, padx=8, pady=3,
        )
        opt_menu.pack(side="left", padx=(0, 10))

        tk.Label(
            act_card.body, text="Tick:", font=(self._ui_font, 9, "bold"),
            bg=t["SURFACE"], fg=t["MUTED"],
        ).pack(side="left", padx=(0, 4))
        tick_menu = tk.OptionMenu(act_card.body, self._tick_scale_var, "Auto", "1 ms", "2 ms", "5 ms", "10 ms")
        tick_menu.configure(
            font=(self._mono_font, 9, "bold"), bg=t["CARD"], fg=t["TEXT"],
            highlightthickness=0, relief="flat", activebackground=t["SURFACE_HOVER"],
            bd=0, padx=8, pady=3,
        )
        tick_menu.pack(side="left", padx=(0, 10))

        self._run_c_btn = RoundedButton(
            act_card.body,
            text="Compile, Profile & Simulate",
            command=self._run_c_pipeline,
            font=(self._ui_font, 10, "bold"),
            outer_bg=t["SURFACE"],
            fill=t["ACCENT"],
            fg=t["ACCENT_FG"],
            hover_fill=t["ACCENT_2"],
            radius=10,
            padx=16,
            pady=7,
        )
        self._run_c_btn.pack(side="right", fill="x", expand=True)

        # Bottom Telemetry Drawer
        self._build_c_drawer(parent)
        self._refresh_single_proc_banner()

    def _load_active_c_into_editor(self) -> None:
        if not hasattr(self, "_c_editor") or not self._c_editor.winfo_exists():
            return
        if self._c_submode.get() == "single_c":
            self._c_editor.set_code(self._single_c_code)
        elif 0 <= self._multi_selected_idx < len(self._multi_c_items):
            code = str(self._multi_c_items[self._multi_selected_idx]["code"])
            self._c_editor.set_code(code)

    def _populate_c_toolbar(self) -> None:
        for child in self._c_toolbar_host.winfo_children():
            child.destroy()
        self._preset_btns.clear()
        self._multi_tab_btns.clear()

        t = self._t
        if self._c_submode.get() == "single_c":
            prow = tk.Frame(self._c_toolbar_host, bg=t["CARD"])
            prow.pack(fill="x")
            tk.Label(
                prow, text="Presets:", font=(self._ui_font, 9, "bold"),
                bg=t["CARD"], fg=t["MUTED"],
            ).pack(side="left", padx=(0, 8))
            for pname in C_PRESETS:
                short = pname.split(" (")[0]
                is_cur = (self._preset_name.get() == pname)
                btn = RoundedButton(
                    prow, text=short,
                    command=lambda p=pname: self._load_c_preset(p),
                    font=(self._ui_font, 9, "bold" if is_cur else "normal"),
                    outer_bg=t["CARD"],
                    fill=t["ACCENT_SOFT"] if is_cur else t["SURFACE"],
                    fg=t["ACCENT"] if is_cur else t["TEXT_SUB"],
                    hover_fill=t["SURFACE_HOVER"],
                    outline=t["ACCENT"] if is_cur else t["BORDER"],
                    radius=9, padx=9, pady=4,
                )
                btn.pack(side="left", padx=(0, 6))
                self._preset_btns[pname] = btn
        else:
            self._build_multi_c_bar(self._c_toolbar_host)

    def _refresh_single_proc_banner(self) -> None:
        if not hasattr(self, "_single_proc_host"):
            self._single_proc_host = tk.Frame(self._left_card.body, bg=self._t["CARD"])
        if not self._single_proc_host.winfo_exists():
            return
        for w in self._single_proc_host.winfo_children():
            w.destroy()

        if self._profile_report and len(self._profile_report.processes) == 1:
            t = self._t
            pack_kw: Dict[str, object] = {"fill": "x", "pady": (0, 10)}
            if hasattr(self, "_c_drawer") and self._c_drawer.winfo_exists():
                pack_kw["before"] = self._c_drawer
            self._single_proc_host.pack(**pack_kw)  # type: ignore[arg-type]
            banner = RoundedCard(
                self._single_proc_host, outer_bg=t["CARD"], card_bg=t["AMBER_BG"],
                border_color=t["AMBER"], radius=11, pad_x=10, pad_y=6, auto_height=True,
            )
            banner.pack(fill="x")
            tk.Label(
                banner.body,
                text="Single process detected. Clone into 4 mixed tasks to compare algorithms:",
                font=(self._ui_font, 9), bg=t["AMBER_BG"], fg=t["AMBER"], anchor="w",
            ).pack(side="left", padx=(0, 8))
            RoundedButton(
                banner.body, text="Clone 4x",
                command=self._clone_single_to_workload,
                font=(self._ui_font, 9, "bold"), outer_bg=t["AMBER_BG"],
                fill=t["AMBER"], fg=t["CARD"], hover_fill=t["AMBER"],
                radius=8, padx=10, pady=3,
            ).pack(side="right")
        else:
            self._single_proc_host.pack_forget()

    def _build_multi_c_bar(self, parent: tk.Frame) -> None:
        t = self._t
        wrap = RoundedCard(
            parent, outer_bg=t["CARD"], card_bg=t["SURFACE"],
            border_color=t["BORDER"], radius=12, pad_x=10, pad_y=8, auto_height=True,
        )
        wrap.pack(fill="x")

        # Top control row: file tabs wrapped cleanly + Add/Del buttons
        header_row = tk.Frame(wrap.body, bg=t["SURFACE"])
        header_row.pack(fill="x", pady=(0, 8))

        btns_ctrl = tk.Frame(header_row, bg=t["SURFACE"])
        btns_ctrl.pack(side="right", anchor="ne")
        RoundedButton(
            btns_ctrl, text="+ Add", command=self._add_multi_c,
            font=(self._ui_font, 9, "bold"), outer_bg=t["SURFACE"],
            fill=t["GREEN_BG"], fg=t["GREEN"], hover_fill=t["GREEN_BG"],
            outline=t["GREEN"], radius=8, padx=9, pady=4,
        ).pack(side="left", padx=(6, 0))
        if len(self._multi_c_items) > 1:
            RoundedButton(
                btns_ctrl, text="Remove", command=self._del_multi_c,
                font=(self._ui_font, 9, "bold"), outer_bg=t["SURFACE"],
                fill=t["RED_BG"], fg=t["RED"], hover_fill=t["RED_BG"],
                outline=t["RED"], radius=8, padx=9, pady=4,
            ).pack(side="left", padx=(6, 0))

        files_grid = tk.Frame(header_row, bg=t["SURFACE"])
        files_grid.pack(side="left", fill="x", expand=True)

        per_row = 3
        self._multi_tab_btns = []
        for i, item in enumerate(self._multi_c_items):
            sel = (i == self._multi_selected_idx)
            r, c = divmod(i, per_row)
            btn = RoundedButton(
                files_grid,
                text=str(item["name"]),
                command=lambda idx=i: self._select_multi_c(idx),
                font=(self._mono_font, 9, "bold" if sel else "normal"),
                outer_bg=t["SURFACE"],
                fill=t["ACCENT"] if sel else t["CARD"],
                fg=t["ACCENT_FG"] if sel else t["TEXT_SUB"],
                hover_fill=t["ACCENT_2"] if sel else t["SURFACE_HOVER"],
                outline="" if sel else t["BORDER"],
                radius=8,
                padx=10,
                pady=4,
            )
            btn.grid(row=r, column=c, padx=(0, 6), pady=(0, 4), sticky="w")
            self._multi_tab_btns.append(btn)

        # Selected task metadata (Name, Arrival, Priority)
        meta = tk.Frame(wrap.body, bg=t["SURFACE"])
        meta.pack(fill="x")
        cur = self._multi_c_items[self._multi_selected_idx]

        self._mc_name_var = tk.StringVar(value=str(cur["name"]))
        self._mc_arr_var = tk.StringVar(value=str(cur["arrival"]))
        self._mc_prio_var = tk.StringVar(value=str(cur["priority"]))

        for lbl, var, w in (
            ("File:", self._mc_name_var, 16),
            ("Arrival:", self._mc_arr_var, 4),
            ("Priority:", self._mc_prio_var, 4),
        ):
            tk.Label(
                meta, text=lbl, font=(self._ui_font, 9, "bold"),
                bg=t["SURFACE"], fg=t["MUTED"],
            ).pack(side="left", padx=(0, 4))
            ec = RoundedCard(
                meta, outer_bg=t["SURFACE"], card_bg=t["CARD"],
                border_color=t["BORDER"], radius=7, pad_x=6, pad_y=3, auto_height=True,
            )
            ec.pack(side="left", padx=(0, 12))
            tk.Entry(
                ec.body, textvariable=var, width=w, font=(self._mono_font, 9),
                bg=t["CARD"], fg=t["TEXT"], insertbackground=t["ACCENT"],
                relief="flat", bd=0,
            ).pack()
            var.trace_add("write", lambda *_a: self._sync_multi_meta())

    def _sync_multi_meta(self) -> None:
        if self._loading_multi_meta:
            return
        idx = self._multi_selected_idx
        if not (0 <= idx < len(self._multi_c_items)):
            return
        cur = self._multi_c_items[idx]
        new_name = self._mc_name_var.get().strip() or f"task_{idx + 1}.c"
        cur["name"] = new_name
        if idx < len(self._multi_tab_btns) and self._multi_tab_btns[idx].winfo_exists():
            self._multi_tab_btns[idx].set_text(new_name)
        try:
            cur["arrival"] = max(0, int(self._mc_arr_var.get().strip() or "0"))
        except ValueError:
            pass
        try:
            cur["priority"] = max(0, int(self._mc_prio_var.get().strip() or "0"))
        except ValueError:
            pass

    def _refresh_multi_meta_fields(self) -> None:
        cur = self._multi_c_items[self._multi_selected_idx]
        self._loading_multi_meta = True
        try:
            self._mc_name_var.set(str(cur["name"]))
            self._mc_arr_var.set(str(cur["arrival"]))
            self._mc_prio_var.set(str(cur["priority"]))
        finally:
            self._loading_multi_meta = False

    def _select_multi_c(self, idx: int) -> None:
        if idx == self._multi_selected_idx or not (0 <= idx < len(self._multi_c_items)):
            return
        # Save the previous file's code BEFORE updating _multi_selected_idx
        self._save_c_editor_state()
        self._multi_selected_idx = idx

        t = self._t
        for i, btn in enumerate(self._multi_tab_btns):
            sel = (i == idx)
            btn.set_colors(
                fill=t["ACCENT"] if sel else t["CARD"],
                fg=t["ACCENT_FG"] if sel else t["TEXT_SUB"],
                hover_fill=t["ACCENT_2"] if sel else t["SURFACE_HOVER"],
                outline="" if sel else t["BORDER"],
            )
        self._refresh_multi_meta_fields()
        self._load_active_c_into_editor()

    def _add_multi_c(self) -> None:
        if len(self._multi_c_items) >= MAX_PROC:
            messagebox.showwarning("Limit", f"Maximum {MAX_PROC} C programs supported.")
            return
        self._save_c_editor_state()
        n = len(self._multi_c_items) + 1
        self._multi_c_items.append({
            "name": f"task_{n}.c",
            "arrival": n - 1,
            "priority": n % 4,
            "code": (
                f"#include <stdio.h>\n"
                f"int main(void) {{\n"
                f"    volatile long s = 0;\n"
                f"    for (long i = 0; i < {n * 1500000}L; i++) s += i;\n"
                f'    printf("Task {n} sum=%ld\\n", s);\n'
                f"    return 0;\n"
                f"}}\n"
            ),
        })
        self._multi_selected_idx = len(self._multi_c_items) - 1
        self._populate_c_toolbar()
        self._load_active_c_into_editor()

    def _del_multi_c(self) -> None:
        if len(self._multi_c_items) <= 1:
            return
        self._multi_c_items.pop(self._multi_selected_idx)
        self._multi_selected_idx = max(0, min(self._multi_selected_idx, len(self._multi_c_items) - 1))
        self._populate_c_toolbar()
        self._load_active_c_into_editor()

    def _switch_c_submode(self, sub: str) -> None:
        if self._c_submode.get() == sub:
            return
        # Save active editor into the PREVIOUS submode before switching
        self._save_c_editor_state()
        self._c_submode.set(sub)

        t = self._t
        for key, btn in self._c_submode_btns.items():
            active = (key == sub)
            btn.set_colors(
                fill=t["INDIGO"] if active else t["SURFACE"],
                fg=t["CARD"] if active else t["TEXT_SUB"],
                hover_fill=t["INDIGO"] if active else t["SURFACE_HOVER"],
            )
        self._populate_c_toolbar()
        self._load_active_c_into_editor()

    def _load_c_preset(self, pname: str) -> None:
        self._preset_name.set(pname)
        self._single_c_code = C_PRESETS[pname]
        t = self._t
        for key, btn in self._preset_btns.items():
            is_cur = (key == pname)
            btn.set_colors(
                fill=t["ACCENT_SOFT"] if is_cur else t["SURFACE"],
                fg=t["ACCENT"] if is_cur else t["TEXT_SUB"],
                hover_fill=t["SURFACE_HOVER"],
                outline=t["ACCENT"] if is_cur else t["BORDER"],
            )
        self._load_active_c_into_editor()

    def _load_c_file(self) -> None:
        path = filedialog.askopenfilename(
            title="Open C Source File",
            filetypes=[("C Source", "*.c *.h"), ("All Files", "*.*")],
        )
        if not path:
            return
        with open(path, "r", encoding="utf-8", errors="replace") as handle:
            code = handle.read()
        if self._c_submode.get() == "single_c":
            self._single_c_code = code
        else:
            fname = os.path.basename(path)
            self._multi_c_items[self._multi_selected_idx]["name"] = fname
            self._multi_c_items[self._multi_selected_idx]["code"] = code
            self._refresh_multi_meta_fields()
            if self._multi_selected_idx < len(self._multi_tab_btns):
                self._multi_tab_btns[self._multi_selected_idx].set_text(fname)
        self._c_editor.set_code(code)
        self._set_status(f"Loaded {os.path.basename(path)}", self._t["ACCENT"])

    def _save_c_file(self) -> None:
        path = filedialog.asksaveasfilename(
            title="Save C Source File",
            defaultextension=".c",
            filetypes=[("C Source", "*.c"), ("All Files", "*.*")],
        )
        if not path:
            return
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(self._c_editor.get_code())
        self._set_status(f"Saved {os.path.basename(path)}", self._t["GREEN"])

    def _build_c_drawer(self, parent: tk.Frame) -> None:
        t = self._t
        drawer = RoundedCard(
            parent, outer_bg=t["CARD"], card_bg=t["SURFACE"],
            border_color=t["BORDER"], radius=12, pad_x=10, pad_y=6, auto_height=True,
        )
        drawer.pack(fill="x")
        self._c_drawer = drawer

        hdr = tk.Frame(drawer.body, bg=t["SURFACE"])
        hdr.pack(fill="x", pady=(0, 6))
        self._drawer_btns.clear()
        for key, lbl in (
            ("stdout", "Program Output & GCC"),
            ("bursts", "Extracted Bursts"),
            ("asm", "x86-64 Assembly"),
        ):
            active = (self._drawer_tab == key)
            btn = RoundedButton(
                hdr, text=lbl,
                command=lambda k=key: self._set_drawer_tab(k),
                font=(self._ui_font, 9, "bold"),
                outer_bg=t["SURFACE"],
                fill=t["CARD"] if active else t["SURFACE"],
                fg=t["ACCENT"] if active else t["MUTED"],
                hover_fill=t["CARD"] if active else t["SURFACE_HOVER"],
                outline=t["BORDER"] if active else "",
                radius=8, padx=10, pady=4,
            )
            btn.pack(side="left", padx=(0, 6))
            self._drawer_btns[key] = btn

        self._drawer_text = tk.Text(
            drawer.body, bg=t["EDITOR_BG"], fg=t["TEXT_SUB"],
            font=(self._mono_font, 9), relief="flat", bd=0, wrap="none", padx=10, pady=6, height=7
        )
        sb = tk.Scrollbar(drawer.body, command=self._drawer_text.yview)
        self._drawer_text.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        self._drawer_text.pack(fill="x")
        self._render_drawer_content()

    def _set_drawer_tab(self, tab: str) -> None:
        if self._drawer_tab == tab:
            return
        self._drawer_tab = tab
        t = self._t
        for key, btn in self._drawer_btns.items():
            active = (key == tab)
            btn.set_colors(
                fill=t["CARD"] if active else t["SURFACE"],
                fg=t["ACCENT"] if active else t["MUTED"],
                hover_fill=t["CARD"] if active else t["SURFACE_HOVER"],
                outline=t["BORDER"] if active else "",
            )
        self._render_drawer_content()

    def _render_drawer_content(self) -> None:
        if not hasattr(self, "_drawer_text") or not self._drawer_text.winfo_exists():
            return
        self._drawer_text.configure(state="normal")
        self._drawer_text.delete("1.0", "end")
        rep = self._profile_report
        if rep is None:
            self._drawer_text.insert(
                "1.0",
                "Click 'Compile, Profile & Simulate' to inspect real C execution,\n"
                "extracted CPU/I/O bursts, and disassembled x86-64 instructions.",
            )
        elif self._drawer_tab == "stdout":
            info = (
                f"GCC compile: {rep.compile_ms:.1f} ms  |  ELF size: {rep.binary_size:,} B  |  "
                f"Wall time: {rep.wall_ms:.1f} ms  |  Scale: 1 tick = {rep.tick_scale_ms:.2f} ms\n"
            )
            if rep.compiler_output:
                info += f"\nCompiler warnings:\n{rep.compiler_output}\n"
            info += f"\n--- Program Output ---\n{rep.stdout_text or '(no stdout)'}"
            if rep.stderr_text:
                info += f"\n--- Stderr ---\n{rep.stderr_text}"
            self._drawer_text.insert("1.0", info)
        elif self._drawer_tab == "bursts":
            lines = [f"Tick Scale: 1 tick = {rep.tick_scale_ms:.2f} ms   ({len(rep.processes)} processes)"]
            for p in rep.processes:
                seq = " -> ".join(
                    f"{'CPU' if i % 2 == 0 else 'I/O'}({b})" for i, b in enumerate(p.bursts)
                )
                lines.append(
                    f"P{p.pid:<2} {p.name:<15} arr={p.arrival:<2} pri={p.priority:<2} "
                    f"cpu={p.real_cpu_ms:6.2f}ms io={p.real_io_ms:5.2f}ms | {seq}"
                )
            self._drawer_text.insert("1.0", "\n".join(lines))
        else:
            asm = "\n".join(rep.inst_mix.asm_lines) if rep.inst_mix.asm_lines else "(No disassembly available)"
            self._drawer_text.insert("1.0", asm)
        self._drawer_text.configure(state="disabled")

    # ── LEFT PANE: Manual Process Workload ───────────────────────────
    def _build_manual_left(self, parent: tk.Frame) -> None:
        t = self._t
        top = tk.Frame(parent, bg=t["CARD"])
        top.pack(fill="x", pady=(0, 12))

        tk.Label(
            top, text="Simulation Mode:", font=(self._ui_font, 10, "bold"),
            bg=t["CARD"], fg=t["MUTED"],
        ).pack(side="left", padx=(0, 8))
        for key, lbl in (("compare", "Compare All 5"), ("single", "Single Algorithm")):
            active = (self._manual_mode.get() == key)
            RoundedButton(
                top, text=lbl,
                command=lambda k=key: self._set_manual_mode(k),
                font=(self._ui_font, 9, "bold"),
                outer_bg=t["CARD"],
                fill=t["ACCENT"] if active else t["SURFACE"],
                fg=t["ACCENT_FG"] if active else t["TEXT_SUB"],
                hover_fill=t["ACCENT_2"] if active else t["SURFACE_HOVER"],
                outline="" if active else t["BORDER"],
                radius=9, padx=12, pady=5,
            ).pack(side="left", padx=(0, 6))

        if self._manual_mode.get() == "single":
            arow = tk.Frame(parent, bg=t["CARD"])
            arow.pack(fill="x", pady=(0, 10))
            for algo in ALGO_ORDER:
                active = (self._manual_algo.get() == algo)
                col = ALGO_COLORS[algo]
                RoundedButton(
                    arow, text=ALGO_SHORT[algo],
                    command=lambda a=algo: self._set_manual_algo(a),
                    font=(self._ui_font, 9, "bold"),
                    outer_bg=t["CARD"],
                    fill=col if active else t["SURFACE"],
                    fg="#262624" if active else t["TEXT_SUB"],
                    hover_fill=col if active else t["SURFACE_HOVER"],
                    outline=col if active else t["BORDER"],
                    radius=9, padx=11, pady=5,
                ).pack(side="left", padx=(0, 6))

        rbar = tk.Frame(parent, bg=t["CARD"])
        rbar.pack(fill="x", pady=(2, 8))
        tk.Label(
            rbar, text=f"Process Workload (max {MAX_PROC})",
            font=(self._ui_font, 10, "bold"), bg=t["CARD"], fg=t["TEXT"],
        ).pack(side="left")
        RoundedButton(
            rbar, text="+ Add Row", command=self._add_manual_row,
            font=(self._ui_font, 9, "bold"), outer_bg=t["CARD"],
            fill=t["GREEN_BG"], fg=t["GREEN"], hover_fill=t["GREEN_BG"],
            outline=t["GREEN"], radius=8, padx=10, pady=4,
        ).pack(side="right", padx=(6, 0))
        RoundedButton(
            rbar, text="Remove", command=self._del_manual_row,
            font=(self._ui_font, 9, "bold"), outer_bg=t["CARD"],
            fill=t["RED_BG"], fg=t["RED"], hover_fill=t["RED_BG"],
            outline=t["RED"], radius=8, padx=10, pady=4,
        ).pack(side="right")

        hdr_card = RoundedCard(
            parent, outer_bg=t["CARD"], card_bg=t["SURFACE"],
            border_color=t["BORDER"], radius=10, pad_x=6, pad_y=4, auto_height=True,
        )
        hdr_card.pack(fill="x", pady=(0, 6))
        for col, lbl in enumerate(["#", "PID", "Arrival", "CPU", "Priority", "I/O Wait"]):
            tk.Label(
                hdr_card.body, text=lbl, font=(self._ui_font, 9, "bold"),
                bg=t["SURFACE"], fg=t["ACCENT"], width=8 if col > 0 else 4,
            ).grid(row=0, column=col, padx=3, pady=3)

        scroll_wrap = RoundedCard(
            parent, outer_bg=t["CARD"], card_bg=t["CARD"],
            border_color=t["BORDER"], radius=12, pad_x=6, pad_y=6,
        )
        scroll_wrap.pack(fill="x", pady=(0, 8))
        canvas = tk.Canvas(scroll_wrap.body, bg=t["CARD"], bd=0, highlightthickness=0, height=min(len(self._manual_data), 8) * 38)
        sb = tk.Scrollbar(scroll_wrap.body, orient="vertical", command=canvas.yview)
        canvas.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        canvas.pack(side="left", fill="both", expand=True)
        tbl = tk.Frame(canvas, bg=t["CARD"])
        win = canvas.create_window((0, 0), window=tbl, anchor="nw")
        tbl.bind("<Configure>", lambda _e: canvas.configure(scrollregion=canvas.bbox("all")))
        canvas.bind("<Configure>", lambda e: canvas.itemconfig(win, width=e.width))

        self._manual_rows = []
        vcmd = (self.register(lambda p: p == "" or (p.isascii() and p.isdigit())), "%P")
        for r_idx, tup in enumerate(self._manual_data):
            rbg = t["CARD"] if r_idx % 2 == 0 else t["SURFACE"]
            rf = tk.Frame(tbl, bg=rbg)
            rf.pack(fill="x", pady=1)
            tk.Label(
                rf, text=str(r_idx + 1), width=4,
                font=(self._mono_font, 10), bg=rbg, fg=t["MUTED"],
            ).grid(row=0, column=0, padx=3, pady=4)
            entries: List[tk.Entry] = []
            for c_idx in range(5):
                ent = tk.Entry(
                    rf, width=8, font=(self._mono_font, 10), bg=rbg, fg=t["TEXT"],
                    insertbackground=t["ACCENT"], relief="flat", bd=0, justify="center",
                    validate="key", validatecommand=vcmd,
                    highlightbackground=t["BORDER"], highlightthickness=1,
                )
                ent.insert(0, tup[c_idx] if c_idx < len(tup) else "0")
                ent.grid(row=0, column=c_idx + 1, padx=3, pady=4, ipady=3)
                ent.bind("<<Paste>>", lambda _e, r=r_idx, c=c_idx: self._paste_manual(r, c))
                entries.append(ent)
            self._manual_rows.append(entries)

        btns = tk.Frame(parent, bg=t["CARD"])
        btns.pack(fill="x")
        self._run_manual_btn = RoundedButton(
            btns, text="Run CPU Simulation", command=self._run_manual_pipeline,
            font=(self._ui_font, 10, "bold"), outer_bg=t["CARD"],
            fill=t["ACCENT"], fg=t["ACCENT_FG"], hover_fill=t["ACCENT_2"],
            radius=10, padx=18, pady=8,
        )
        self._run_manual_btn.pack(side="left", fill="x", expand=True, padx=(0, 8))
        RoundedButton(
            btns, text="Reset", command=self._clear_manual,
            font=(self._ui_font, 10, "bold"), outer_bg=t["CARD"],
            fill=t["RED_BG"], fg=t["RED"], hover_fill=t["RED_BG"],
            outline=t["RED"], radius=10, padx=16, pady=8,
        ).pack(side="left")

    def _set_manual_mode(self, mode: str) -> None:
        if self._manual_mode.get() == mode:
            return
        self._save_manual_state()
        self._manual_mode.set(mode)
        self._mount_left_workspace()

    def _set_manual_algo(self, algo: str) -> None:
        self._save_manual_state()
        self._manual_algo.set(algo)
        self._mount_left_workspace()

    def _add_manual_row(self) -> None:
        self._save_manual_state()
        if len(self._manual_data) >= MAX_PROC:
            return
        nxt = len(self._manual_data) + 1
        self._manual_data.append((str(nxt), str(nxt), "4", "1", "0"))
        self._mount_left_workspace()

    def _del_manual_row(self) -> None:
        self._save_manual_state()
        if len(self._manual_data) > 1:
            self._manual_data.pop()
            self._mount_left_workspace()

    def _clear_manual(self) -> None:
        self._manual_data = [("1", "0", "4", "0", "0")]
        self._sim_results = {}
        self._profile_report = None
        self._mount_left_workspace()
        self._refresh_kpi_cards()
        self._refresh_right_views()

    def _paste_manual(self, row: int, col: int) -> str:
        try:
            text = self.clipboard_get()
        except tk.TclError:
            return "break"
        lines = [ln for ln in text.replace("\r", "").split("\n") if ln.strip()]
        for d_row, line in enumerate(lines):
            tokens = [tok for tok in re.split(r"[\s,;]+", line.strip()) if tok.isdigit()]
            if not tokens:
                continue
            tr = row + d_row
            if tr >= len(self._manual_rows):
                break
            if len(lines) == 1 and len(tokens) == 1:
                self._manual_rows[tr][col].delete(0, "end")
                self._manual_rows[tr][col].insert(0, tokens[0])
            else:
                for dc, tok in enumerate(tokens[:5]):
                    self._manual_rows[tr][dc].delete(0, "end")
                    self._manual_rows[tr][dc].insert(0, tok)
        return "break"

    # ── RIGHT PANE: KPIs, Views & Live CPU Lab ───────────────────────
    def _build_right_panel(self, parent: tk.Frame) -> None:
        t = self._t
        # Top KPI Cards
        kpi_row = tk.Frame(parent, bg=t["BG"])
        kpi_row.pack(fill="x", pady=(0, 8))
        self._kpi_cards: List[Tuple[tk.Label, tk.Label]] = []
        for idx, (title, accent_key) in enumerate([
            ("Best Algorithm", "GREEN"),
            ("Lowest Avg Wait", "ACCENT"),
            ("CPU Utilization", "INDIGO"),
            ("Response / Ctx Sw", "AMBER"),
        ]):
            card = RoundedCard(
                kpi_row, outer_bg=t["BG"], card_bg=t["CARD"],
                border_color=t["BORDER"], radius=12, pad_x=12, pad_y=8, auto_height=True,
            )
            card.pack(side="left", fill="x", expand=True, padx=(0 if idx == 0 else 8, 0))

            top_line = tk.Frame(card.body, bg=t["CARD"])
            top_line.pack(fill="x", pady=(0, 4))
            dot = tk.Canvas(top_line, width=10, height=10, bg=t["CARD"], bd=0, highlightthickness=0)
            dot.pack(side="left", padx=(0, 6))
            dot.create_oval(1, 1, 9, 9, fill=t[accent_key], outline="")
            tk.Label(
                top_line, text=title, font=(self._ui_font, 9, "bold"),
                bg=t["CARD"], fg=t["MUTED"], anchor="w",
            ).pack(side="left")

            val_lbl = tk.Label(
                card.body, text="—", font=(self._ui_font, 15, "bold"),
                bg=t["CARD"], fg=t["TEXT"], anchor="w",
            )
            val_lbl.pack(fill="x")
            sub_lbl = tk.Label(
                card.body, text="Awaiting simulation", font=(self._ui_font, 9),
                bg=t["CARD"], fg=t["MUTED"], anchor="w",
            )
            sub_lbl.pack(fill="x", pady=(2, 0))
            self._kpi_cards.append((val_lbl, sub_lbl))

        # Result View Tabs
        tab_bar = tk.Frame(parent, bg=t["BG"])
        tab_bar.pack(fill="x", pady=(0, 10))
        self._right_tab_btns.clear()
        for key, lbl in (
            ("compare", "Comparison & Gantt"),
            ("cpu_lab", "Live CPU Core Lab"),
            ("telemetry", "Hardware Profile"),
        ):
            active = (self._right_tab == key)
            btn = RoundedButton(
                tab_bar, text=lbl,
                command=lambda k=key: self._set_right_tab(k),
                font=(self._ui_font, 10, "bold"),
                outer_bg=t["BG"],
                fill=t["CARD"] if active else t["SURFACE"],
                fg=t["ACCENT"] if active else t["MUTED"],
                hover_fill=t["CARD"] if active else t["SURFACE_HOVER"],
                outline=t["ACCENT"] if active else t["BORDER"],
                radius=10, padx=16, pady=7,
            )
            btn.pack(side="left", padx=(0, 8))
            self._right_tab_btns[key] = btn

        self._right_body = tk.Frame(parent, bg=t["BG"])
        self._right_body.pack(fill="both", expand=True)
        self._mount_right_tab_body()

    def _mount_right_tab_body(self) -> None:
        for child in self._right_body.winfo_children():
            child.destroy()
        self._live_algo_btns.clear()
        if self._right_tab == "compare":
            self._build_compare_view(self._right_body)
        elif self._right_tab == "cpu_lab":
            self._build_cpu_lab_view(self._right_body)
        else:
            self._build_telemetry_view(self._right_body)

    def _set_right_tab(self, tab: str) -> None:
        if self._right_tab == tab:
            return
        self._stop_playback()
        self._right_tab = tab
        t = self._t
        for key, btn in self._right_tab_btns.items():
            active = (key == tab)
            btn.set_colors(
                fill=t["CARD"] if active else t["SURFACE"],
                fg=t["ACCENT"] if active else t["MUTED"],
                hover_fill=t["CARD"] if active else t["SURFACE_HOVER"],
                outline=t["ACCENT"] if active else t["BORDER"],
            )
        self._mount_right_tab_body()
        self._refresh_right_views()

    def _build_compare_view(self, parent: tk.Frame) -> None:
        t = self._t
        gantt_card = RoundedCard(
            parent, outer_bg=t["BG"], card_bg=t["CARD"],
            border_color=t["BORDER"], radius=14, pad_x=12, pad_y=10, auto_height=True,
        )
        gantt_card.pack(fill="x", pady=(0, 10))
        tk.Label(
            gantt_card.body, text="CPU Execution Gantt Timeline",
            font=(self._ui_font, 10, "bold"), bg=t["CARD"], fg=t["TEXT"], anchor="w",
        ).pack(fill="x", pady=(0, 6))
        self._gantt_wrap = tk.Frame(gantt_card.body, bg=t["CARD"])
        self._gantt_wrap.pack(fill="x")

        chart_card = RoundedCard(
            parent, outer_bg=t["BG"], card_bg=t["CARD"],
            border_color=t["BORDER"], radius=14, pad_x=10, pad_y=8, height=300,
        )
        chart_card.pack(fill="both", expand=True, pady=(0, 10))
        self._chart_wrap = tk.Frame(chart_card.body, bg=t["CARD"])
        self._chart_wrap.pack(fill="both", expand=True)

        tbl_card = RoundedCard(
            parent, outer_bg=t["BG"], card_bg=t["CARD"],
            border_color=t["BORDER"], radius=14, pad_x=12, pad_y=10, height=195,
        )
        tbl_card.pack(fill="x")
        tk.Label(
            tbl_card.body, text="Algorithm Benchmark Summary",
            font=(self._ui_font, 10, "bold"), bg=t["CARD"], fg=t["TEXT"], anchor="w",
        ).pack(fill="x", pady=(0, 6))
        cols = ("algo", "makespan", "avg_tat", "avg_wt", "avg_rt", "util", "tp", "cs")
        self._bench_tree = ttk.Treeview(tbl_card.body, columns=cols, show="headings", style="Sim.Treeview")
        headings = [
            ("algo", "Algorithm", 180), ("makespan", "Makespan", 82),
            ("avg_tat", "Avg TAT", 82), ("avg_wt", "Avg Wait", 82),
            ("avg_rt", "Avg Resp", 82), ("util", "CPU Util", 82),
            ("tp", "Tasks/tick", 84), ("cs", "Ctx Sw", 72),
        ]
        for cid, htxt, wid in headings:
            self._bench_tree.heading(cid, text=htxt)
            self._bench_tree.column(cid, width=wid, anchor="w" if cid == "algo" else "center")
        self._bench_tree.pack(fill="both", expand=True)

    def _build_cpu_lab_view(self, parent: tk.Frame) -> None:
        t = self._t
        ctrl = RoundedCard(
            parent, outer_bg=t["BG"], card_bg=t["CARD"],
            border_color=t["BORDER"], radius=14, pad_x=14, pad_y=10, auto_height=True,
        )
        ctrl.pack(fill="x", pady=(0, 10))

        row1 = tk.Frame(ctrl.body, bg=t["CARD"])
        row1.pack(fill="x", pady=(0, 8))
        tk.Label(
            row1, text="Scheduler:", font=(self._ui_font, 10, "bold"),
            bg=t["CARD"], fg=t["MUTED"],
        ).pack(side="left", padx=(0, 8))
        self._live_algo_btns.clear()
        for algo in ALGO_ORDER:
            active = (self._live_algo.get() == algo)
            col = ALGO_COLORS[algo]
            btn = RoundedButton(
                row1, text=ALGO_SHORT[algo],
                command=lambda a=algo: self._select_live_algo(a),
                font=(self._ui_font, 9, "bold"),
                outer_bg=t["CARD"],
                fill=col if active else t["SURFACE"],
                fg="#262624" if active else t["TEXT_SUB"],
                hover_fill=col if active else t["SURFACE_HOVER"],
                outline=col if active else t["BORDER"],
                radius=9, padx=11, pady=4,
            )
            btn.pack(side="left", padx=(0, 6))
            self._live_algo_btns[algo] = btn

        row2 = tk.Frame(ctrl.body, bg=t["CARD"])
        row2.pack(fill="x")
        RoundedButton(
            row2, text="Reset", command=self._reset_playback,
            font=(self._ui_font, 9, "bold"), outer_bg=t["CARD"],
            fill=t["SURFACE"], fg=t["TEXT"], hover_fill=t["SURFACE_HOVER"],
            outline=t["BORDER"], radius=9, padx=12, pady=5,
        ).pack(side="left", padx=(0, 6))
        RoundedButton(
            row2, text="Play / Pause", command=self._toggle_playback,
            font=(self._ui_font, 9, "bold"), outer_bg=t["CARD"],
            fill=t["ACCENT"], fg=t["ACCENT_FG"], hover_fill=t["ACCENT_2"],
            radius=9, padx=14, pady=5,
        ).pack(side="left", padx=(0, 6))
        RoundedButton(
            row2, text="Step +1", command=self._step_playback,
            font=(self._ui_font, 9, "bold"), outer_bg=t["CARD"],
            fill=t["SURFACE"], fg=t["TEXT"], hover_fill=t["SURFACE_HOVER"],
            outline=t["BORDER"], radius=9, padx=12, pady=5,
        ).pack(side="left", padx=(0, 10))

        tk.Label(row2, text="Speed:", font=(self._ui_font, 9), bg=t["CARD"], fg=t["MUTED"]).pack(side="left", padx=(4, 4))
        spd = tk.OptionMenu(row2, self._play_speed_var, "0.5x", "1x", "2x", "4x")
        spd.configure(
            font=(self._mono_font, 9), bg=t["SURFACE"], fg=t["TEXT"],
            highlightthickness=0, relief="flat", bd=0,
        )
        spd.pack(side="left", padx=(0, 10))

        self._tick_lbl = tk.Label(
            row2, text="Tick 0 / 0", font=(self._mono_font, 10, "bold"),
            bg=t["CARD"], fg=t["ACCENT"],
        )
        self._tick_lbl.pack(side="right", padx=(8, 0))

        self._tick_scale = tk.Scale(
            row2, from_=0, to=0, orient="horizontal", showvalue=False,
            bg=t["CARD"], fg=t["ACCENT"], troughcolor=t["SURFACE"],
            highlightthickness=0, bd=0, command=self._on_scrub_tick,
        )
        self._tick_scale.pack(side="left", fill="x", expand=True, padx=6)

        core_card = RoundedCard(
            parent, outer_bg=t["BG"], card_bg=t["CARD"],
            border_color=t["BORDER"], radius=14, pad_x=10, pad_y=10, height=350,
        )
        core_card.pack(fill="both", expand=True, pady=(0, 10))
        self._cpu_canvas = tk.Canvas(core_card.body, bg=t["CARD"], bd=0, highlightthickness=0)
        self._cpu_canvas.pack(fill="both", expand=True)
        self._cpu_canvas.bind("<Configure>", lambda _e: self._redraw_cpu_canvas())

        ptbl = RoundedCard(
            parent, outer_bg=t["BG"], card_bg=t["CARD"],
            border_color=t["BORDER"], radius=14, pad_x=12, pad_y=10, height=195,
        )
        ptbl.pack(fill="x")
        cols = ("pid", "name", "arr", "prio", "cpu", "io", "ct", "tat", "wt", "rt")
        self._proc_tree = ttk.Treeview(ptbl.body, columns=cols, show="headings", style="Sim.Treeview")
        for cid, htxt, wid in [
            ("pid", "PID", 48), ("name", "Task", 135), ("arr", "Arr", 48),
            ("prio", "Pri", 48), ("cpu", "CPU", 52), ("io", "I/O", 52),
            ("ct", "Finish", 60), ("tat", "TAT", 55), ("wt", "Wait", 55), ("rt", "Resp", 55),
        ]:
            self._proc_tree.heading(cid, text=htxt)
            self._proc_tree.column(cid, width=wid, anchor="w" if cid == "name" else "center")
        self._proc_tree.pack(fill="both", expand=True)

    def _build_telemetry_view(self, parent: tk.Frame) -> None:
        t = self._t
        mix_card = RoundedCard(
            parent, outer_bg=t["BG"], card_bg=t["CARD"],
            border_color=t["BORDER"], radius=14, pad_x=12, pad_y=10, height=155,
        )
        mix_card.pack(fill="x", pady=(0, 10))
        self._mix_wrap = tk.Frame(mix_card.body, bg=t["CARD"])
        self._mix_wrap.pack(fill="both", expand=True)

        tbl_card = RoundedCard(
            parent, outer_bg=t["BG"], card_bg=t["CARD"],
            border_color=t["BORDER"], radius=14, pad_x=12, pad_y=10,
        )
        tbl_card.pack(fill="both", expand=True)
        tk.Label(
            tbl_card.body, text="Linux Process & Burst Profile",
            font=(self._ui_font, 10, "bold"), bg=t["CARD"], fg=t["TEXT"], anchor="w",
        ).pack(fill="x", pady=(0, 6))
        cols = ("pid", "name", "cpu_ms", "io_ms", "syscalls", "insns", "pipeline")
        self._tele_tree = ttk.Treeview(tbl_card.body, columns=cols, show="headings", style="Sim.Treeview")
        for cid, htxt, wid in [
            ("pid", "PID", 50), ("name", "Process / Source", 150),
            ("cpu_ms", "Real CPU (ms)", 105), ("io_ms", "Real I/O (ms)", 100),
            ("syscalls", "Syscalls", 80), ("insns", "x86 Insns", 85),
            ("pipeline", "Scaled CPU/I/O Bursts (ticks)", 250),
        ]:
            self._tele_tree.heading(cid, text=htxt)
            self._tele_tree.column(cid, width=wid, anchor="w" if cid in ("name", "pipeline") else "center")
        self._tele_tree.pack(fill="both", expand=True)

    # ── Execution Pipelines ──────────────────────────────────────────
    def _parse_int_field(self, var: tk.StringVar, name: str, min_val: int) -> Optional[int]:
        try:
            v = int(var.get().strip())
        except ValueError:
            messagebox.showerror("Input Error", f"{name} must be an integer.")
            return None
        if v < min_val:
            messagebox.showerror("Input Error", f"{name} must be >= {min_val}.")
            return None
        return v

    def _parse_tick_scale(self) -> Optional[float]:
        raw = self._tick_scale_var.get()
        if raw == "Auto":
            return None
        try:
            return float(raw.split()[0])
        except (ValueError, IndexError):
            return None

    def _run_c_pipeline(self) -> None:
        if self._running_job:
            return
        self._save_c_editor_state()
        quantum = self._parse_int_field(self._quantum_var, "RR Quantum", 1)
        cs_cost = self._parse_int_field(self._cs_cost_var, "Context Switch Cost", 0)
        if quantum is None or cs_cost is None:
            return

        submode = self._c_submode.get()
        opt = self._opt_level.get()
        tick_ms = self._parse_tick_scale()
        single_code = self._single_c_code
        multi_items = [
            (str(it["name"]), int(it["arrival"]), int(it["priority"]), str(it["code"]))  # type: ignore[arg-type]
            for it in self._multi_c_items
        ]

        self._running_job = True
        if self._run_c_btn is not None:
            self._run_c_btn.set_enabled(False)
            self._run_c_btn.set_text("Compiling & Profiling...")
        self._set_status("Compiling with gcc & profiling on Linux CPU...", self._t["AMBER"])

        def _worker() -> None:
            try:
                if submode == "single_c":
                    report = profile_c_program(single_code, opt_level=opt, tick_scale_ms=tick_ms)
                else:
                    report = profile_multi_c_programs(multi_items, opt_level=opt, tick_scale_ms=tick_ms)

                results: Dict[str, CpuSimResult] = {}
                for algo in ALGO_ORDER:
                    self._ui_queue.put(lambda a=algo: self._set_status(f"Simulating {a}...", self._t["ACCENT"]))
                    results[algo] = run_cpu_sim(algo, report.processes, quantum=quantum, cs_cost=cs_cost)

                self._ui_queue.put(lambda: self._on_c_success(report, results))
            except CompileError as exc:
                self._ui_queue.put(lambda err=str(exc): self._on_compile_error(err))
            except Exception:
                tb = traceback.format_exc()
                log.error("C Pipeline error:\n%s", tb)
                self._ui_queue.put(lambda msg=tb: self._on_runtime_error(msg))

        threading.Thread(target=_worker, daemon=True).start()

    def _restore_c_run_button(self) -> None:
        self._running_job = False
        if self._run_c_btn is not None and self._run_c_btn.winfo_exists():
            self._run_c_btn.set_text("Compile, Profile & Simulate")
            self._run_c_btn.set_enabled(True)

    def _on_c_success(self, report: CProfileReport, results: Dict[str, CpuSimResult]) -> None:
        self._restore_c_run_button()
        self._profile_report = report
        self._sim_results = results
        self._live_tick = 0
        if self._live_algo.get() not in results and results:
            self._live_algo.set(next(iter(results.keys())))
        self._set_status(
            f"Compiled in {report.compile_ms:.0f} ms  •  Profiled {len(report.processes)} task(s)  •  All 5 algorithms simulated",
            self._t["GREEN"],
        )
        self._refresh_single_proc_banner()
        self._render_drawer_content()
        self._refresh_kpi_cards()
        self._refresh_right_views()

    def _clone_single_to_workload(self) -> None:
        """Clone a single-process C profile into 4 heterogeneous tasks for comparison."""
        if not self._profile_report or not self._profile_report.processes:
            return
        quantum = self._parse_int_field(self._quantum_var, "RR Quantum", 1) or DEFAULT_QUANTUM
        cs_cost = self._parse_int_field(self._cs_cost_var, "Context Switch Cost", 0) or 0
        base = self._profile_report.processes[0]
        base_cpu = max(base.total_cpu, 4)
        base_io = max(base.total_io, 2)
        cloned = [
            BurstProcess(1, f"{base.name}-Heavy", 0, 3, [base_cpu * 2], base.real_cpu_ms * 2, 0.0, base.real_cpu_ms * 2, base.instruction_count, base.syscall_count, total_cpu=base_cpu * 2, total_io=0),
            BurstProcess(2, f"{base.name}-Fast", 1, 1, [max(2, base_cpu // 2)], base.real_cpu_ms * 0.5, 0.0, base.real_cpu_ms * 0.5, base.instruction_count, base.syscall_count, total_cpu=max(2, base_cpu // 2), total_io=0),
            BurstProcess(3, f"{base.name}-IO", 2, 0, [max(2, base_cpu // 3), base_io, max(2, base_cpu // 3)], base.real_cpu_ms * 0.7, base.real_io_ms, base.real_wall_ms, base.instruction_count, base.syscall_count, total_cpu=2 * max(2, base_cpu // 3), total_io=base_io),
            BurstProcess(4, f"{base.name}-Med", 3, 2, [base_cpu], base.real_cpu_ms, 0.0, base.real_cpu_ms, base.instruction_count, base.syscall_count, total_cpu=base_cpu, total_io=0),
        ]
        self._profile_report.processes = cloned
        self._profile_report.notes.append("Synthesized 4-task workload from single C process.")
        results = {algo: run_cpu_sim(algo, cloned, quantum=quantum, cs_cost=cs_cost) for algo in ALGO_ORDER}
        self._on_c_success(self._profile_report, results)

    def _run_manual_pipeline(self) -> None:
        if self._running_job:
            return
        self._save_manual_state()
        quantum = self._parse_int_field(self._quantum_var, "RR Quantum", 1)
        cs_cost = self._parse_int_field(self._cs_cost_var, "Context Switch Cost", 0)
        if quantum is None or cs_cost is None:
            return

        procs: List[BurstProcess] = []
        for idx, tup in enumerate(self._manual_data, 1):
            try:
                pid_ = int(tup[0])
                arr = int(tup[1])
                cpu_b = int(tup[2])
                prio = int(tup[3] or "0")
                io_b = int(tup[4] or "0")
            except ValueError:
                messagebox.showerror("Input Error", f"Row {idx}: all fields must be integers.")
                return
            if cpu_b <= 0:
                messagebox.showerror("Input Error", f"Row {idx}: CPU burst must be > 0.")
                return
            bursts = [cpu_b, io_b, max(1, cpu_b // 2)] if io_b > 0 else [cpu_b]
            procs.append(
                BurstProcess(
                    pid=pid_, name=f"Task-{pid_}", arrival=arr, priority=prio, bursts=bursts,
                    total_cpu=sum(bursts[0::2]), total_io=sum(bursts[1::2]),
                )
            )

        algos = ALGO_ORDER if self._manual_mode.get() == "compare" else [self._manual_algo.get()]
        self._running_job = True
        if self._run_manual_btn is not None:
            self._run_manual_btn.set_enabled(False)
            self._run_manual_btn.set_text("Simulating...")

        def _worker() -> None:
            try:
                res = {a: run_cpu_sim(a, procs, quantum=quantum, cs_cost=cs_cost) for a in algos}
                self._ui_queue.put(lambda: self._on_manual_success(res))
            except Exception:
                tb = traceback.format_exc()
                log.error("Manual sim error:\n%s", tb)
                self._ui_queue.put(lambda msg=tb: self._on_runtime_error(msg))

        threading.Thread(target=_worker, daemon=True).start()

    def _on_manual_success(self, results: Dict[str, CpuSimResult]) -> None:
        self._running_job = False
        if self._run_manual_btn is not None and self._run_manual_btn.winfo_exists():
            self._run_manual_btn.set_text("Run CPU Simulation")
            self._run_manual_btn.set_enabled(True)
        self._profile_report = None
        self._sim_results = results
        self._live_tick = 0
        if self._live_algo.get() not in results and results:
            self._live_algo.set(next(iter(results.keys())))
        self._set_status("CPU Simulation complete", self._t["GREEN"])
        self._refresh_kpi_cards()
        self._refresh_right_views()

    def _on_compile_error(self, err: str) -> None:
        self._restore_c_run_button()
        self._set_status("GCC compilation failed — check error details", self._t["RED"])
        messagebox.showerror("GCC Compilation Error", err[:1800])

    def _on_runtime_error(self, tb: str) -> None:
        self._restore_c_run_button()
        if self._run_manual_btn is not None and self._run_manual_btn.winfo_exists():
            self._run_manual_btn.set_text("Run CPU Simulation")
            self._run_manual_btn.set_enabled(True)
        self._set_status("Execution error — see debug log", self._t["RED"])
        short = tb.strip().splitlines()[-1]
        messagebox.showerror("Simulation Error", f"{short}\n\nLog: {LOG_FILE}")

    # ── Refresh Views & Live CPU Playback ────────────────────────────
    def _refresh_kpi_cards(self) -> None:
        t = self._t
        res = self._sim_results
        if not res:
            for val_lbl, sub_lbl in self._kpi_cards:
                val_lbl.configure(text="—", fg=t["TEXT"])
                sub_lbl.configure(text="Awaiting simulation")
            return

        names = list(res.keys())
        best_wt = min(names, key=lambda n: res[n].avg_wt)
        best_rt = min(names, key=lambda n: res[n].avg_rt)
        best_util = max(names, key=lambda n: res[n].cpu_util)

        self._kpi_cards[0][0].configure(text=ALGO_SHORT[best_wt], fg=ALGO_COLORS[best_wt])
        self._kpi_cards[0][1].configure(text=f"Avg TAT {res[best_wt].avg_tat:.2f} • Lowest wait")
        self._kpi_cards[1][0].configure(text=f"{res[best_wt].avg_wt:.2f} ticks", fg=t["ACCENT"])
        worst_wt = max(res[n].avg_wt for n in names)
        self._kpi_cards[1][1].configure(text=f"vs {worst_wt:.2f} worst ({ALGO_SHORT[best_wt]})")
        self._kpi_cards[2][0].configure(text=f"{res[best_util].cpu_util:.1f}%", fg=t["INDIGO"])
        self._kpi_cards[2][1].configure(text=f"{res[best_util].busy_ticks}/{res[best_util].makespan} busy ticks")
        self._kpi_cards[3][0].configure(text=f"{res[best_rt].avg_rt:.2f} / {res[best_rt].context_switches} cs", fg=t["AMBER"])
        self._kpi_cards[3][1].configure(text=f"Fastest response: {ALGO_SHORT[best_rt]}")

    def _refresh_right_views(self) -> None:
        t = self._t
        res = self._sim_results

        if self._right_tab == "compare":
            if res:
                draw_gantt_chart(self._gantt_wrap, res, self._ui_font, self._mono_font, t)
                if len(res) > 1:
                    draw_compare_chart(self._chart_wrap, res, self._ui_font, self._mono_font, t)
                else:
                    only = next(iter(res.values()))
                    draw_single_chart(self._chart_wrap, only, self._ui_font, self._mono_font, t)
                for row_id in self._bench_tree.get_children():
                    self._bench_tree.delete(row_id)
                best_wt = min(res.keys(), key=lambda n: res[n].avg_wt)
                for name in res:
                    r = res[name]
                    tag = "  ★" if (len(res) > 1 and name == best_wt) else ""
                    self._bench_tree.insert(
                        "", "end",
                        values=(
                            f"{ALGO_FULL.get(name, name)}{tag}",
                            r.makespan, f"{r.avg_tat:.2f}", f"{r.avg_wt:.2f}",
                            f"{r.avg_rt:.2f}", f"{r.cpu_util:.1f}%",
                            f"{r.throughput:.3f}", r.context_switches,
                        ),
                    )
            else:
                draw_placeholder(self._gantt_wrap, self._ui_font, t, "Gantt timeline appears after simulation", height=130)
                draw_placeholder(self._chart_wrap, self._ui_font, t)
                for row_id in self._bench_tree.get_children():
                    self._bench_tree.delete(row_id)

        elif self._right_tab == "cpu_lab":
            self._refresh_cpu_lab_view()

        elif self._right_tab == "telemetry":
            rep = self._profile_report
            for row_id in self._tele_tree.get_children():
                self._tele_tree.delete(row_id)
            if rep:
                draw_instruction_mix_chart(self._mix_wrap, rep.inst_mix, self._ui_font, self._mono_font, t)
                for p in rep.processes:
                    pipe = " -> ".join(f"{'CPU' if i % 2 == 0 else 'I/O'}({b})" for i, b in enumerate(p.bursts))
                    self._tele_tree.insert(
                        "", "end",
                        values=(
                            f"P{p.pid}", p.name, f"{p.real_cpu_ms:.2f}",
                            f"{p.real_io_ms:.2f}", p.syscall_count, p.instruction_count, pipe,
                        ),
                    )
            else:
                draw_placeholder(
                    self._mix_wrap, self._ui_font, t,
                    "Compile and run a C program to inspect its x86-64 hardware profile",
                )

    def _refresh_cpu_lab_view(self) -> None:
        res = self._sim_results
        cur_res = res.get(self._live_algo.get()) or (next(iter(res.values())) if res else None)
        for row_id in self._proc_tree.get_children():
            self._proc_tree.delete(row_id)
        if cur_res and cur_res.ticks:
            max_t = len(cur_res.ticks) - 1
            self._live_tick = max(0, min(self._live_tick, max_t))
            self._tick_scale.configure(from_=0, to=max_t)
            self._tick_scale.set(self._live_tick)
            self._tick_lbl.configure(text=f"Tick {self._live_tick} / {max_t}")
            for p in cur_res.processes:
                self._proc_tree.insert(
                    "", "end",
                    values=(
                        f"P{p.pid}", p.name, p.arrival, p.priority,
                        p.total_cpu, p.total_io, p.completion,
                        p.turnaround, p.waiting, p.response,
                    ),
                )
        else:
            self._tick_scale.configure(from_=0, to=0)
            self._tick_scale.set(0)
            self._tick_lbl.configure(text="Tick 0 / 0")
        self._redraw_cpu_canvas()

    def _redraw_cpu_canvas(self) -> None:
        if not hasattr(self, "_cpu_canvas") or not self._cpu_canvas.winfo_exists():
            return
        cur_res = self._sim_results.get(self._live_algo.get()) or (
            next(iter(self._sim_results.values())) if self._sim_results else None
        )
        asm = self._profile_report.inst_mix.asm_lines if self._profile_report else None
        draw_cpu_core_canvas(
            self._cpu_canvas, cur_res, self._live_tick,
            self._ui_font, self._mono_font, self._t, asm_lines=asm,
        )

    def _select_live_algo(self, algo: str) -> None:
        if self._live_algo.get() == algo:
            return
        self._stop_playback()
        self._live_algo.set(algo)
        self._live_tick = 0
        t = self._t
        for key, btn in self._live_algo_btns.items():
            active = (key == algo)
            col = ALGO_COLORS[key]
            btn.set_colors(
                fill=col if active else t["SURFACE"],
                fg="#262624" if active else t["TEXT_SUB"],
                hover_fill=col if active else t["SURFACE_HOVER"],
                outline=col if active else t["BORDER"],
            )
        self._refresh_cpu_lab_view()

    def _sync_tick_label(self) -> None:
        if not hasattr(self, "_tick_lbl") or not self._tick_lbl.winfo_exists():
            return
        cur_res = self._sim_results.get(self._live_algo.get())
        max_t = (len(cur_res.ticks) - 1) if (cur_res and cur_res.ticks) else 0
        self._tick_lbl.configure(text=f"Tick {self._live_tick} / {max_t}")

    def _on_scrub_tick(self, val: str) -> None:
        self._live_tick = int(float(val))
        self._sync_tick_label()
        self._redraw_cpu_canvas()

    def _reset_playback(self) -> None:
        self._stop_playback()
        self._live_tick = 0
        if hasattr(self, "_tick_scale") and self._tick_scale.winfo_exists():
            self._tick_scale.set(0)
        self._sync_tick_label()
        self._redraw_cpu_canvas()

    def _step_playback(self) -> None:
        self._stop_playback()
        cur_res = self._sim_results.get(self._live_algo.get())
        if not cur_res or not cur_res.ticks:
            return
        if self._live_tick < len(cur_res.ticks) - 1:
            self._live_tick += 1
            self._tick_scale.set(self._live_tick)
            self._sync_tick_label()
            self._redraw_cpu_canvas()

    def _toggle_playback(self) -> None:
        if self._playing:
            self._stop_playback()
            return
        cur_res = self._sim_results.get(self._live_algo.get())
        if not cur_res or not cur_res.ticks:
            return
        if self._live_tick >= len(cur_res.ticks) - 1:
            self._live_tick = 0
        self._playing = True
        self._advance_playback()

    def _advance_playback(self) -> None:
        if not self._playing or not hasattr(self, "_tick_scale") or not self._tick_scale.winfo_exists():
            self._playing = False
            return
        cur_res = self._sim_results.get(self._live_algo.get())
        if not cur_res or not cur_res.ticks:
            self._playing = False
            return
        self._tick_scale.set(self._live_tick)
        self._sync_tick_label()
        self._redraw_cpu_canvas()
        if self._live_tick >= len(cur_res.ticks) - 1:
            self._playing = False
            return
        self._live_tick += 1
        speed_map = {"0.5x": 650, "1x": 350, "2x": 160, "4x": 75}
        delay = speed_map.get(self._play_speed_var.get(), 350)
        self._play_job = self.after(delay, self._advance_playback)

    def _stop_playback(self) -> None:
        self._playing = False
        if self._play_job is not None:
            try:
                self.after_cancel(self._play_job)
            except tk.TclError:
                pass
            self._play_job = None

    def _set_status(self, msg: str, color: Optional[str] = None) -> None:
        self._status_var.set(msg)
        if hasattr(self, "_status_lbl") and self._status_lbl.winfo_exists():
            self._status_lbl.configure(fg=color or self._t["ACCENT"])
        log.debug("STATUS: %s", msg)