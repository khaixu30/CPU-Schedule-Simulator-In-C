"""Rounded, theme-aware Tkinter Canvas charts and CPU Core Visualizer."""

import math
import tkinter as tk
from typing import Callable, Dict, List, Optional, Sequence, Tuple

from .config import ALGO_COLORS, ALGO_SHORT, DARK_THEME, GANTT_PALETTE
from .models import CpuSimResult, InstructionMix
from .widgets import draw_rounded_rect


def _clear_children(parent: tk.Widget) -> None:
    for widget in parent.winfo_children():
        widget.destroy()


def _nice_ceil(value: float) -> float:
    """Round a positive value up to a clean axis upper bound."""
    if value <= 0:
        return 1.0
    mag = 10.0 ** math.floor(math.log10(value))
    norm = value / mag
    for step in (1.0, 1.5, 2.0, 2.5, 3.0, 4.0, 5.0, 6.0, 8.0, 10.0):
        if norm <= step:
            return step * mag
    return 10.0 * mag


def _format_tick(val: float, is_float: bool) -> str:
    if not is_float or abs(val - round(val)) < 1e-6:
        return str(int(round(val)))
    return f"{val:.1f}".rstrip("0").rstrip(".")


def _create_responsive_canvas(
    parent: tk.Widget,
    bg_color: str,
    renderer: Callable[[tk.Canvas, int, int], None],
    height: Optional[int] = None,
) -> tk.Canvas:
    """Mount a responsive tk.Canvas inside `parent` and redraw on resize."""
    _clear_children(parent)
    kwargs = {"bg": bg_color, "bd": 0, "highlightthickness": 0}
    if height is not None:
        kwargs["height"] = height
    canvas = tk.Canvas(parent, **kwargs)
    canvas.pack(fill="both", expand=True)

    last_size = [0, 0]

    def _draw_now(w: int, h: int) -> None:
        if w < 40 or h < 40:
            return
        last_size[0], last_size[1] = w, h
        canvas.delete("all")
        renderer(canvas, w, h)

    def _on_resize(event: tk.Event) -> None:
        _draw_now(event.width, event.height)

    def _initial_draw() -> None:
        if not canvas.winfo_exists():
            return
        w, h = canvas.winfo_width(), canvas.winfo_height()
        if w >= 40 and h >= 40 and (w != last_size[0] or h != last_size[1]):
            _draw_now(w, h)

    canvas.bind("<Configure>", _on_resize)
    canvas.after_idle(_initial_draw)
    return canvas


def draw_placeholder(
    parent: tk.Widget,
    ui_font: str,
    theme: Optional[Dict[str, str]] = None,
    message: str = "Run a C program or manual workload to view charts",
    height: Optional[int] = None,
) -> None:
    """Render a calm empty-state placeholder inside the chart container."""
    t = theme or DARK_THEME

    def _render(canvas: tk.Canvas, w: int, h: int) -> None:
        cx, cy = w / 2.0, h / 2.0
        draw_rounded_rect(
            canvas, cx - 28, cy - 42, cx + 28, cy + 6,
            radius=12, fill=t["SURFACE"], outline=t["BORDER_BRIGHT"], width=1.5,
        )
        canvas.create_text(
            cx, cy - 18, text="CPU",
            fill=t["ACCENT"], font=(ui_font, 10, "bold"),
        )
        canvas.create_text(
            cx, cy + 28, text=message,
            fill=t["MUTED"], font=(ui_font, 10),
        )

    _create_responsive_canvas(parent, t["CARD"], _render, height=height)


def draw_single_chart(
    parent: tk.Widget,
    sim_res: CpuSimResult,
    ui_font: str,
    mono_font: str,
    theme: Optional[Dict[str, str]] = None,
) -> None:
    """Render grouped Turnaround, Waiting, and Response bars for one algorithm."""
    t = theme or DARK_THEME
    sorted_r = sorted(sim_res.processes, key=lambda r: r.pid)
    n = len(sorted_r)
    algo = sim_res.algo
    accent = ALGO_COLORS.get(algo, t["ACCENT"])

    def _render(canvas: tk.Canvas, w: int, h: int) -> None:
        pad_l, pad_r, pad_t, pad_b = 58, 28, 52, 74
        plot_w = max(w - pad_l - pad_r, 80)
        plot_h = max(h - pad_t - pad_b, 80)
        x0, y0 = pad_l, pad_t + plot_h

        canvas.create_text(
            pad_l, 20, text=f"Per-Process Metrics — {ALGO_SHORT.get(algo, algo)}", anchor="w",
            fill=t["TEXT"], font=(ui_font, 11, "bold"),
        )

        # Legend
        leg_items = [
            ("Response", t["GREEN"]),
            ("Waiting", t["INDIGO"]),
            ("Turnaround", accent),
        ]
        lx = w - pad_r
        for lbl, col in leg_items:
            canvas.create_text(lx, 20, text=lbl, anchor="e", fill=t["TEXT_SUB"], font=(ui_font, 9))
            lx -= len(lbl) * 6.8 + 14
            draw_rounded_rect(canvas, lx - 12, 14, lx, 26, radius=4, fill=col, outline="")
            lx -= 24

        max_val = max(
            [max(r.turnaround, r.waiting, r.response) for r in sorted_r] + [1]
        )
        y_max = _nice_ceil(float(max_val))
        ticks = 4
        for step in range(ticks + 1):
            frac = step / ticks
            gy = y0 - frac * plot_h
            val = y_max * frac
            canvas.create_line(x0, gy, x0 + plot_w, gy, fill=t["GRID"], width=1)
            canvas.create_text(
                x0 - 10, gy, text=_format_tick(val, False),
                anchor="e", fill=t["MUTED"], font=(mono_font, 9),
            )

        canvas.create_line(x0, pad_t, x0, y0, fill=t["BORDER_BRIGHT"], width=1.5)
        canvas.create_line(x0, y0, x0 + plot_w, y0, fill=t["BORDER_BRIGHT"], width=1.5)

        if n > 0:
            slot_w = plot_w / n
            bar_w = min(max(slot_w * 0.22, 8), 30)
            gap = max(bar_w * 0.18, 3)
            group_w = 3 * bar_w + 2 * gap

            for idx, proc in enumerate(sorted_r):
                cx = x0 + (idx + 0.5) * slot_w
                gx = cx - group_w / 2.0
                vals = [
                    (proc.turnaround, accent),
                    (proc.waiting, t["INDIGO"]),
                    (proc.response, t["GREEN"]),
                ]
                for j, (v, col) in enumerate(vals):
                    bh = (max(v, 0) / y_max) * plot_h
                    bx1 = gx + j * (bar_w + gap)
                    bx2 = bx1 + bar_w
                    if bh > 2:
                        draw_rounded_rect(
                            canvas, bx1, y0 - bh, bx2, y0,
                            radius=min(5, bar_w / 2.5, bh / 2.0),
                            fill=col, outline="",
                        )
                    if bar_w >= 12:
                        canvas.create_text(
                            (bx1 + bx2) / 2.0, y0 - bh - 4,
                            text=str(v), anchor="s",
                            fill=t["TEXT_SUB"], font=(mono_font, 8.5),
                        )

                canvas.create_text(
                    cx, y0 + 12, text=f"P{proc.pid}",
                    anchor="n", fill=t["TEXT"], font=(ui_font, 9.5, "bold"),
                )

        summary = (
            f"Avg Turnaround: {sim_res.avg_tat:.2f}   •   "
            f"Avg Wait: {sim_res.avg_wt:.2f}   •   "
            f"Avg Response: {sim_res.avg_rt:.2f}   •   "
            f"CPU Util: {sim_res.cpu_util:.1f}%"
        )
        pill_w = min(max(len(summary) * 7.2 + 36, 420), w - 36)
        px1 = (w - pill_w) / 2.0
        py1 = h - 36
        draw_rounded_rect(
            canvas, px1, py1, px1 + pill_w, py1 + 28,
            radius=14, fill=t["SURFACE"], outline=t["BORDER_BRIGHT"], width=1,
        )
        canvas.create_text(
            w / 2.0, py1 + 14, text=summary,
            fill=t["TEXT"], font=(ui_font, 9),
        )

    _create_responsive_canvas(parent, t["CARD"], _render)


def draw_compare_chart(
    parent: tk.Widget,
    results_by_algo: Dict[str, CpuSimResult],
    ui_font: str,
    mono_font: str,
    theme: Optional[Dict[str, str]] = None,
) -> None:
    """Render a spacious, rounded 4-panel multi-algorithm comparison chart."""
    t = theme or DARK_THEME
    names = list(results_by_algo.keys())
    if not names:
        return

    tats = [results_by_algo[n].avg_tat for n in names]
    wts = [results_by_algo[n].avg_wt for n in names]
    rts = [results_by_algo[n].avg_rt for n in names]
    utils = [results_by_algo[n].cpu_util for n in names]

    best_wt_name = min(names, key=lambda n: results_by_algo[n].avg_wt)
    best_rt_name = min(names, key=lambda n: results_by_algo[n].avg_rt)

    panels: Sequence[Tuple[str, List[float], bool, bool, str]] = [
        ("Avg Turnaround", tats, True, True, ""),
        ("Avg Waiting", wts, True, True, ""),
        ("Avg Response", rts, True, True, ""),
        ("CPU Utilization", utils, False, False, "%"),
    ]
    labels = [ALGO_SHORT.get(name, name) for name in names]
    colors = [ALGO_COLORS.get(name, t["ACCENT"]) for name in names]
    n_bars = len(names)

    def _render(canvas: tk.Canvas, w: int, h: int) -> None:
        banner = (
            f"Lowest Avg Wait: {ALGO_SHORT.get(best_wt_name, best_wt_name)} "
            f"({results_by_algo[best_wt_name].avg_wt:.2f})     •     "
            f"Fastest Response: {ALGO_SHORT.get(best_rt_name, best_rt_name)} "
            f"({results_by_algo[best_rt_name].avg_rt:.2f})"
        )
        bw = min(max(len(banner) * 7.2 + 40, 380), w - 32)
        draw_rounded_rect(
            canvas, (w - bw) / 2.0, 6, (w + bw) / 2.0, 32,
            radius=13, fill=t["GREEN_BG"], outline=t["GREEN"], width=1,
        )
        canvas.create_text(
            w / 2.0, 19, text=banner,
            fill=t["GREEN"], font=(ui_font, 9.5, "bold"),
        )

        outer_pad = 14
        gap_x = 14
        n_panels = len(panels)
        panel_w = max((w - 2 * outer_pad - (n_panels - 1) * gap_x) / n_panels, 110)
        pad_t, pad_b = 70, 38
        plot_h = max(h - pad_t - pad_b, 70)
        y0 = pad_t + plot_h

        for idx, (title, vals, is_float, lower_better, suffix) in enumerate(panels):
            px = outer_pad + idx * (panel_w + gap_x)
            inner_l = 40
            plot_w = max(panel_w - inner_l - 12, 50)
            x0 = px + inner_l

            draw_rounded_rect(
                canvas, px, 42, px + panel_w, h - 8,
                radius=12, fill=t["SURFACE"], outline=t["BORDER"], width=1,
            )
            canvas.create_text(
                px + panel_w / 2.0, 56,
                text=title, fill=t["TEXT"], font=(ui_font, 10, "bold"),
            )

            best_val = min(vals) if lower_better else max(vals)
            y_max = 100.0 if suffix == "%" else _nice_ceil(max(vals + [0.1]))
            ticks = 4
            for step in range(ticks + 1):
                frac = step / ticks
                gy = y0 - frac * plot_h
                canvas.create_line(x0, gy, x0 + plot_w, gy, fill=t["GRID"], width=1)
                canvas.create_text(
                    x0 - 6, gy,
                    text=_format_tick(y_max * frac, is_float),
                    anchor="e", fill=t["MUTED"], font=(mono_font, 8.5),
                )

            canvas.create_line(x0, pad_t, x0, y0, fill=t["BORDER_BRIGHT"], width=1.2)
            canvas.create_line(x0, y0, x0 + plot_w, y0, fill=t["BORDER_BRIGHT"], width=1.2)

            slot_w = plot_w / n_bars
            bar_w = min(max(slot_w * 0.58, 10), 36)
            for b_idx, (lbl, val, col) in enumerate(zip(labels, vals, colors)):
                cx = x0 + (b_idx + 0.5) * slot_w
                bh = (max(val, 0.0) / y_max) * plot_h
                is_winner = abs(val - best_val) < 1e-6
                outline_c = t["GREEN"] if is_winner else ""
                if bh > 2:
                    draw_rounded_rect(
                        canvas, cx - bar_w / 2.0, y0 - bh, cx + bar_w / 2.0, y0,
                        radius=min(6, bar_w / 2.5, bh / 2.0),
                        fill=col, outline=outline_c, width=2 if is_winner else 0,
                    )
                val_txt = f"{val:.0f}%" if suffix == "%" else f"{val:.1f}"
                canvas.create_text(
                    cx, y0 - bh - 4, text=val_txt,
                    anchor="s", fill=t["GREEN"] if is_winner else t["TEXT_SUB"],
                    font=(mono_font, 8.5, "bold" if is_winner else "normal"),
                )
                short_lbl = "PRI" if lbl == "Priority" else lbl
                canvas.create_text(
                    cx, y0 + 9, text=short_lbl,
                    anchor="n", fill=t["TEXT"], font=(ui_font, 8.5, "bold"),
                )

    _create_responsive_canvas(parent, t["CARD"], _render)


def draw_gantt_chart(
    parent: tk.Widget,
    results_by_algo: Dict[str, CpuSimResult],
    ui_font: str,
    mono_font: str,
    theme: Optional[Dict[str, str]] = None,
    highlight_tick: Optional[int] = None,
) -> None:
    """Draw a rounded multi-row Gantt chart showing CPU runs, Context Switches, and Idle."""
    t = theme or DARK_THEME
    _clear_children(parent)
    names = list(results_by_algo.keys())
    if not names:
        return

    n_rows = len(names)
    row_h = 42 if n_rows == 1 else 34
    pad_t, axis_h = 36, 30
    height = pad_t + n_rows * row_h + axis_h

    pids = sorted({p.pid for r in results_by_algo.values() for p in r.processes})
    pid_color = {pid: GANTT_PALETTE[i % len(GANTT_PALETTE)] for i, pid in enumerate(pids)}
    total = max((r.makespan for r in results_by_algo.values()), default=1) or 1

    canvas = tk.Canvas(parent, bg=t["CARD"], bd=0, highlightthickness=0, height=height)
    canvas.pack(fill="x")

    hit_boxes: List[Tuple[float, float, float, float, str]] = []
    tooltip_id: Optional[int] = None
    tooltip_bg: Optional[int] = None

    def _on_motion(event: tk.Event) -> None:
        nonlocal tooltip_id, tooltip_bg
        if tooltip_id is not None:
            canvas.delete(tooltip_id)
            tooltip_id = None
        if tooltip_bg is not None:
            canvas.delete(tooltip_bg)
            tooltip_bg = None

        for x1, y1, x2, y2, msg in hit_boxes:
            if x1 <= event.x <= x2 and y1 <= event.y <= y2:
                tw = len(msg) * 7.2 + 20
                tx = min(max(event.x + 12, 60), max(canvas.winfo_width() - tw - 12, 60))
                ty = max(event.y - 26, 6)
                tooltip_bg = draw_rounded_rect(
                    canvas, tx, ty, tx + tw, ty + 24,
                    radius=8, fill=t["BG"], outline=t["ACCENT"], width=1.2,
                )
                tooltip_id = canvas.create_text(
                    tx + 10, ty + 12, text=msg, anchor="w",
                    fill=t["TEXT"], font=(ui_font, 9),
                )
                break

    def _draw_for_width(w: int) -> None:
        if w < 140:
            return
        canvas.delete("all")
        hit_boxes.clear()

        # Top legend strip
        lx = 14
        for pid in pids[:8]:
            col = pid_color[pid]
            draw_rounded_rect(canvas, lx, 8, lx + 12, 20, radius=4, fill=col, outline="")
            lx += 17
            lbl = f"P{pid}"
            canvas.create_text(
                lx, 14, text=lbl, anchor="w",
                fill=t["TEXT_SUB"], font=(ui_font, 9, "bold"),
            )
            lx += len(lbl) * 7.5 + 14

        draw_rounded_rect(canvas, lx, 8, lx + 12, 20, radius=4, fill=t["CS_FILL"], outline="")
        canvas.create_text(lx + 17, 14, text="Ctx Switch", anchor="w", fill=t["AMBER"], font=(ui_font, 9, "bold"))
        lx += 94
        draw_rounded_rect(canvas, lx, 8, lx + 12, 20, radius=4, fill=t["IDLE_FILL"], outline=t["BORDER"])
        canvas.create_text(lx + 17, 14, text="Idle", anchor="w", fill=t["MUTED"], font=(ui_font, 9))

        pad_l, pad_r = 84, 22
        plot_w = max(w - pad_l - pad_r, 80)
        scale = plot_w / total
        bottom = pad_t + n_rows * row_h

        max_ticks = max(int(plot_w // 42), 1)
        step = max(1, math.ceil(total / max_ticks))
        tick_times = list(range(0, total + 1, step))
        if total not in tick_times and (total - tick_times[-1]) * scale >= 28:
            tick_times.append(total)

        for tk_t in tick_times:
            x = pad_l + tk_t * scale
            canvas.create_line(x, pad_t, x, bottom, fill=t["GRID"], width=1)
            canvas.create_text(
                x, bottom + 7, text=str(tk_t),
                anchor="n", fill=t["MUTED"], font=(mono_font, 9),
            )
        canvas.create_line(pad_l, bottom, pad_l + plot_w, bottom, fill=t["BORDER_BRIGHT"], width=1.5)

        for r, name in enumerate(names):
            sim_res = results_by_algo[name]
            y1 = pad_t + r * row_h + 5
            y2 = pad_t + (r + 1) * row_h - 5
            canvas.create_text(
                12, (y1 + y2) / 2.0, text=ALGO_SHORT.get(name, name), anchor="w",
                fill=ALGO_COLORS.get(name, t["TEXT"]), font=(ui_font, 9.5, "bold"),
            )

            for pid, start, end, kind in sim_res.timeline:
                x1 = pad_l + start * scale
                x2 = pad_l + end * scale
                dur = end - start
                seg_w = x2 - x1
                rad = min(6.0, max(1.0, seg_w / 3.0), (y2 - y1) / 3.0)

                if kind == "IDLE":
                    draw_rounded_rect(
                        canvas, x1 + 0.5, y1, x2 - 0.5, y2, radius=rad,
                        fill=t["IDLE_FILL"], outline=t["BORDER"], width=1,
                    )
                    if seg_w >= 32:
                        canvas.create_text(
                            (x1 + x2) / 2.0, (y1 + y2) / 2.0, text="Idle",
                            fill=t["MUTED"], font=(ui_font, 8.5),
                        )
                    hit_boxes.append((x1, y1, x2, y2, f"CPU Idle [{start} -> {end}] ({dur} ticks)"))
                elif kind == "CS":
                    draw_rounded_rect(
                        canvas, x1 + 0.5, y1, x2 - 0.5, y2, radius=rad,
                        fill=t["CS_FILL"], outline=t["CARD"], width=1,
                    )
                    if seg_w >= 22:
                        canvas.create_text(
                            (x1 + x2) / 2.0, (y1 + y2) / 2.0, text="CS",
                            fill="#0F172A", font=(mono_font, 8, "bold"),
                        )
                    hit_boxes.append((x1, y1, x2, y2, f"Context Switch -> P{pid} [{start} -> {end}] ({dur} ticks)"))
                else:
                    col = pid_color.get(pid, t["ACCENT"])
                    draw_rounded_rect(
                        canvas, x1 + 0.5, y1, x2 - 0.5, y2, radius=rad,
                        fill=col, outline=t["CARD"], width=1,
                    )
                    if seg_w >= 24:
                        canvas.create_text(
                            (x1 + x2) / 2.0, (y1 + y2) / 2.0, text=f"P{pid}",
                            fill="#0B1320" if t["name"] == "dark" else "#FFFFFF",
                            font=(mono_font, 9, "bold"),
                        )
                    hit_boxes.append((x1, y1, x2, y2, f"P{pid} Running [{start} -> {end}] ({dur} ticks)"))

        if highlight_tick is not None and 0 <= highlight_tick <= total:
            hx = pad_l + highlight_tick * scale
            canvas.create_line(hx, pad_t - 4, hx, bottom + 2, fill=t["RED"], width=2)

    def _on_cfg(event: tk.Event) -> None:
        _draw_for_width(event.width)

    canvas.bind("<Configure>", _on_cfg)
    canvas.bind("<Motion>", _on_motion)
    canvas.after_idle(lambda: canvas.winfo_exists() and _draw_for_width(canvas.winfo_width()))


def draw_instruction_mix_chart(
    parent: tk.Widget,
    inst_mix: InstructionMix,
    ui_font: str,
    mono_font: str,
    theme: Optional[Dict[str, str]] = None,
) -> None:
    """Render horizontal stacked bar of x86-64 machine instructions from objdump."""
    t = theme or DARK_THEME
    total = inst_mix.total

    def _render(canvas: tk.Canvas, w: int, h: int) -> None:
        if total <= 0:
            canvas.create_text(
                w / 2.0, h / 2.0, text="No user disassembly available",
                fill=t["MUTED"], font=(ui_font, 10),
            )
            return

        cats = [
            ("ALU / Logic", inst_mix.alu, t["ACCENT"]),
            ("Memory / Move", inst_mix.memory, t["INDIGO"]),
            ("Branch / Jump", inst_mix.branch, t["AMBER"]),
            ("Call / Return", inst_mix.call_sys, t["GREEN"]),
            ("Other", inst_mix.other, t["MUTED"]),
        ]

        canvas.create_text(
            16, 18, text=f"x86-64 Instruction Mix ({total:,} instructions)",
            anchor="w", fill=t["TEXT"], font=(ui_font, 10.5, "bold"),
        )

        bar_x1, bar_x2 = 16, w - 16
        bar_y1, bar_y2 = 40, 68
        bar_w = max(bar_x2 - bar_x1, 40)

        cx = float(bar_x1)
        for _label, cnt, col in cats:
            if cnt <= 0:
                continue
            seg_w = (cnt / total) * bar_w
            draw_rounded_rect(
                canvas, cx + 1, bar_y1, cx + seg_w - 1, bar_y2,
                radius=min(6.0, seg_w / 3.0),
                fill=col, outline=t["CARD"], width=1,
            )
            pct = (cnt / total) * 100.0
            if seg_w >= 48:
                canvas.create_text(
                    cx + seg_w / 2.0, (bar_y1 + bar_y2) / 2.0,
                    text=f"{pct:.0f}%", fill="#0B1320" if col != t["MUTED"] else "white",
                    font=(mono_font, 9, "bold"),
                )
            cx += seg_w

        lx = 16.0
        ly = 92.0
        for label, cnt, col in cats:
            pct = (cnt / total) * 100.0
            txt = f"{label}: {cnt} ({pct:.1f}%)"
            draw_rounded_rect(canvas, lx, ly - 6, lx + 12, ly + 6, radius=3, fill=col, outline="")
            canvas.create_text(lx + 18, ly, text=txt, anchor="w", fill=t["TEXT_SUB"], font=(ui_font, 9))
            lx += len(txt) * 6.8 + 34
            if lx > w - 180:
                lx = 16.0
                ly += 22

    _create_responsive_canvas(parent, t["CARD"], _render)


def draw_cpu_core_canvas(
    canvas: tk.Canvas,
    sim_res: Optional[CpuSimResult],
    tick_idx: int,
    ui_font: str,
    mono_font: str,
    theme: Dict[str, str],
    asm_lines: Optional[List[str]] = None,
) -> None:
    """Render an animated CPU Core + Ready/Blocked/Completed pipeline on `canvas`."""
    canvas.delete("all")
    w = canvas.winfo_width()
    h = canvas.winfo_height()
    if w < 140 or h < 140:
        return

    t = theme
    if sim_res is None or not sim_res.ticks:
        canvas.create_text(
            w / 2.0, h / 2.0,
            text="Run a simulation to step through the CPU core and OS queues tick by tick",
            fill=t["MUTED"], font=(ui_font, 10.5),
        )
        return

    idx = max(0, min(tick_idx, len(sim_res.ticks) - 1))
    tk_rec = sim_res.ticks[idx]
    proc_map = {p.pid: p for p in sim_res.processes}
    pids = sorted(proc_map.keys())
    pid_color = {pid: GANTT_PALETTE[i % len(GANTT_PALETTE)] for i, pid in enumerate(pids)}

    done_pids = [p.pid for p in sim_res.processes if p.completion <= tk_rec.tick]
    busy_so_far = sum(1 for s in sim_res.ticks[: idx + 1] if s.state == "RUN")
    cs_so_far = sum(
        1 for j in range(idx + 1)
        if sim_res.ticks[j].state == "CS" and (j == 0 or sim_res.ticks[j - 1].state != "CS")
    )
    util_so_far = (busy_so_far / (idx + 1)) * 100.0

    pad = 16
    col_w = (w - 4 * pad) / 3.0
    top_y = 14
    main_h = max(h - 96, 190)

    # ── LEFT COLUMN: READY QUEUE ─────────────────────────────────────
    rx1, rx2 = pad, pad + col_w
    draw_rounded_rect(
        canvas, rx1, top_y, rx2, top_y + main_h,
        radius=12, fill=t["SURFACE"], outline=t["BORDER_BRIGHT"], width=1.2,
    )
    canvas.create_text(
        rx1 + 14, top_y + 18, text=f"Ready Queue ({len(tk_rec.ready_pids)})",
        anchor="w", fill=t["BLUE"], font=(ui_font, 10, "bold"),
    )
    canvas.create_line(rx1 + 12, top_y + 34, rx2 - 12, top_y + 34, fill=t["BORDER"])

    qy = top_y + 44
    for pos, rpid in enumerate(tk_rec.ready_pids):
        if qy + 34 > top_y + main_h - 10:
            canvas.create_text(
                rx1 + 14, qy + 10, text=f"+ {len(tk_rec.ready_pids) - pos} more waiting...",
                anchor="w", fill=t["MUTED"], font=(ui_font, 9),
            )
            break
        pcol = pid_color.get(rpid, t["ACCENT"])
        pname = proc_map[rpid].name if rpid in proc_map else f"P{rpid}"
        prio = proc_map[rpid].priority if rpid in proc_map else 0
        draw_rounded_rect(
            canvas, rx1 + 12, qy, rx2 - 12, qy + 30,
            radius=8, fill=t["CARD"], outline=pcol, width=1.5,
        )
        draw_rounded_rect(
            canvas, rx1 + 16, qy + 6, rx1 + 22, qy + 24,
            radius=3, fill=pcol, outline="",
        )
        canvas.create_text(
            rx1 + 30, qy + 15, text=f"P{rpid}  {pname[:14]}",
            anchor="w", fill=t["TEXT"], font=(ui_font, 9, "bold"),
        )
        canvas.create_text(
            rx2 - 18, qy + 15, text=f"Pri {prio}",
            anchor="e", fill=t["MUTED"], font=(mono_font, 8.5),
        )
        qy += 36

    if not tk_rec.ready_pids:
        canvas.create_text(
            (rx1 + rx2) / 2.0, top_y + main_h * 0.55,
            text="Queue Empty", fill=t["MUTED"], font=(ui_font, 9.5),
        )

    # ── CENTER COLUMN: CPU CORE ──────────────────────────────────────
    cx1, cx2 = rx2 + pad, rx2 + pad + col_w
    state = tk_rec.state
    if state == "RUN":
        core_glow = pid_color.get(tk_rec.running_pid, t["ACCENT"])
        state_lbl = "Executing"
    elif state == "CS":
        core_glow = t["AMBER"]
        state_lbl = "Context Switch"
    else:
        core_glow = t["MUTED"]
        state_lbl = "Idle"

    draw_rounded_rect(
        canvas, cx1, top_y, cx2, top_y + main_h,
        radius=14, fill=t["CARD"], outline=core_glow, width=2.2,
    )
    canvas.create_text(
        (cx1 + cx2) / 2.0, top_y + 18,
        text=f"CPU Core — {ALGO_SHORT.get(sim_res.algo, sim_res.algo)}",
        fill=core_glow, font=(ui_font, 10.5, "bold"),
    )

    bx1, bx2 = cx1 + 16, cx2 - 16
    by1, by2 = top_y + 38, top_y + 102
    draw_rounded_rect(
        canvas, bx1, by1, bx2, by2,
        radius=10, fill=t["SURFACE"], outline=core_glow, width=1.4,
    )
    if state == "RUN":
        pname = proc_map[tk_rec.running_pid].name if tk_rec.running_pid in proc_map else ""
        canvas.create_text(
            (bx1 + bx2) / 2.0, by1 + 21,
            text=f"P{tk_rec.running_pid}  •  {pname[:16]}",
            fill=core_glow, font=(ui_font, 11.5, "bold"),
        )
        canvas.create_text(
            (bx1 + bx2) / 2.0, by1 + 45,
            text=f"State: {state_lbl}",
            fill=t["GREEN"], font=(ui_font, 9, "bold"),
        )
    elif state == "CS":
        canvas.create_text(
            (bx1 + bx2) / 2.0, by1 + 21,
            text=f"Switching to P{tk_rec.running_pid}",
            fill=t["AMBER"], font=(ui_font, 11, "bold"),
        )
        canvas.create_text(
            (bx1 + bx2) / 2.0, by1 + 45,
            text="Saving & restoring process state",
            fill=t["TEXT_SUB"], font=(ui_font, 9),
        )
    else:
        canvas.create_text(
            (bx1 + bx2) / 2.0, by1 + 32,
            text="CPU Idle — Waiting for task",
            fill=t["MUTED"], font=(ui_font, 10, "bold"),
        )

    clean_insns = [
        ln.strip() for ln in (asm_lines or [])
        if ln.strip() and not ln.strip().startswith("<") and not ln.strip().startswith("===")
    ]
    if state == "RUN" and clean_insns:
        ir_text = clean_insns[(tk_rec.tick * 3 + tk_rec.running_pid) % len(clean_insns)][:22]
    elif state == "CS":
        ir_text = "save / restore registers"
    else:
        ir_text = "wait for interrupt"

    rows = [
        ("Current Tick", f"{tk_rec.tick} of {sim_res.makespan}"),
        ("CPU Utilization", f"{util_so_far:.1f}%"),
        ("Context Switches", str(cs_so_far)),
        ("Instruction", ir_text),
    ]
    reg_y = by2 + 22
    for rname, rval in rows:
        if reg_y + 20 > top_y + main_h - 8:
            break
        canvas.create_text(cx1 + 18, reg_y, text=rname, anchor="w", fill=t["MUTED"], font=(ui_font, 9))
        canvas.create_text(cx2 - 18, reg_y, text=rval, anchor="e", fill=t["TEXT"], font=(mono_font, 9))
        reg_y += 24

    # Flow arrows
    canvas.create_line(rx2 + 2, top_y + main_h * 0.45, cx1 - 2, top_y + main_h * 0.45, fill=t["ACCENT"], width=2, arrow=tk.LAST)
    canvas.create_line(cx2 + 2, top_y + main_h * 0.28, cx2 + pad - 2, top_y + main_h * 0.28, fill=t["INDIGO"], width=2, arrow=tk.LAST)
    canvas.create_line(cx2 + 2, top_y + main_h * 0.72, cx2 + pad - 2, top_y + main_h * 0.72, fill=t["GREEN"], width=2, arrow=tk.LAST)

    # ── RIGHT COLUMN: I/O BLOCKED (top) + COMPLETED (bottom) ─────────
    ix1, ix2 = cx2 + pad, cx2 + pad + col_w
    io_h = (main_h - 12) * 0.50
    draw_rounded_rect(
        canvas, ix1, top_y, ix2, top_y + io_h,
        radius=12, fill=t["SURFACE"], outline=t["INDIGO"], width=1.2,
    )
    canvas.create_text(
        ix1 + 14, top_y + 18, text=f"Waiting on I/O ({len(tk_rec.blocked_pids)})",
        anchor="w", fill=t["INDIGO"], font=(ui_font, 10, "bold"),
    )
    by = top_y + 38
    for bpid in tk_rec.blocked_pids[:3]:
        pcol = pid_color.get(bpid, t["INDIGO"])
        pname = proc_map[bpid].name if bpid in proc_map else f"P{bpid}"
        draw_rounded_rect(
            canvas, ix1 + 12, by, ix2 - 12, by + 24,
            radius=7, fill=t["IO_FILL"], outline=pcol, width=1,
        )
        canvas.create_text(
            ix1 + 20, by + 12, text=f"P{bpid}  {pname[:14]} (I/O)",
            anchor="w", fill=t["TEXT"], font=(ui_font, 8.5),
        )
        by += 28
    if not tk_rec.blocked_pids:
        canvas.create_text(
            (ix1 + ix2) / 2.0, top_y + io_h * 0.60,
            text="No tasks waiting on I/O", fill=t["MUTED"], font=(ui_font, 9),
        )

    dy1 = top_y + io_h + 12
    dy2 = top_y + main_h
    draw_rounded_rect(
        canvas, ix1, dy1, ix2, dy2,
        radius=12, fill=t["SURFACE"], outline=t["GREEN"], width=1.2,
    )
    canvas.create_text(
        ix1 + 14, dy1 + 18, text=f"Completed ({len(done_pids)}/{len(sim_res.processes)})",
        anchor="w", fill=t["GREEN"], font=(ui_font, 10, "bold"),
    )
    dx = ix1 + 14
    dy = dy1 + 38
    for dpid in done_pids:
        if dx + 52 > ix2 - 10:
            dx = ix1 + 14
            dy += 28
        if dy + 22 > dy2 - 6:
            break
        pcol = pid_color.get(dpid, t["GREEN"])
        draw_rounded_rect(
            canvas, dx, dy, dx + 46, dy + 22,
            radius=7, fill=t["GREEN_BG"], outline=pcol, width=1,
        )
        canvas.create_text(dx + 23, dy + 11, text=f"P{dpid}", fill=t["GREEN"], font=(mono_font, 8.5, "bold"))
        dx += 52

    # ── BOTTOM TIMELINE WITH PLAYHEAD ────────────────────────────────
    strip_y1 = top_y + main_h + 24
    strip_y2 = strip_y1 + 28
    strip_x1, strip_x2 = pad, w - pad
    strip_w = max(strip_x2 - strip_x1, 60)
    total_t = max(sim_res.makespan, 1)
    scale = strip_w / total_t

    canvas.create_text(
        strip_x1, strip_y1 - 10,
        text="Execution Playhead", anchor="w", fill=t["MUTED"], font=(ui_font, 8.5, "bold"),
    )
    for seg_pid, s, e, kind in sim_res.timeline:
        sx1 = strip_x1 + s * scale
        sx2 = strip_x1 + e * scale
        if kind == "IDLE":
            scol = t["IDLE_FILL"]
        elif kind == "CS":
            scol = t["CS_FILL"]
        else:
            scol = pid_color.get(seg_pid, t["ACCENT"])
        draw_rounded_rect(
            canvas, sx1 + 0.5, strip_y1, sx2 - 0.5, strip_y2,
            radius=min(5.0, max(1.0, (sx2 - sx1) / 3.0)),
            fill=scol, outline=t["CARD"], width=1,
        )
        if kind == "RUN" and sx2 - sx1 >= 22:
            canvas.create_text(
                (sx1 + sx2) / 2.0, (strip_y1 + strip_y2) / 2.0,
                text=f"P{seg_pid}", fill="#0B1320", font=(mono_font, 8, "bold"),
            )

    hx = strip_x1 + (idx + 0.5) * scale
    canvas.create_line(hx, strip_y1 - 6, hx, strip_y2 + 6, fill=t["RED"], width=2.5)
    canvas.create_polygon(hx - 5, strip_y1 - 8, hx + 5, strip_y1 - 8, hx, strip_y1 - 2, fill=t["RED"])
