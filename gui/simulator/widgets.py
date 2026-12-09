"""Reusable rounded Tkinter Canvas widgets for a clean, modern interface."""

import tkinter as tk
from tkinter import font as tkfont
from typing import Callable, Optional, Tuple


def draw_rounded_rect(
    canvas: tk.Canvas,
    x1: float,
    y1: float,
    x2: float,
    y2: float,
    radius: float = 12.0,
    **kwargs,
) -> int:
    """Draw a smooth rounded rectangle on a Tkinter Canvas."""
    w = x2 - x1
    h = y2 - y1
    if w <= 2 or h <= 2 or radius <= 1:
        return canvas.create_rectangle(x1, y1, x2, y2, **kwargs)

    r = max(1.0, min(float(radius), w / 2.0, h / 2.0))
    pts = [
        x1 + r, y1,
        x1 + r, y1,
        x2 - r, y1,
        x2 - r, y1,
        x2, y1,
        x2, y1 + r,
        x2, y1 + r,
        x2, y2 - r,
        x2, y2 - r,
        x2, y2,
        x2 - r, y2,
        x2 - r, y2,
        x1 + r, y2,
        x1 + r, y2,
        x1, y2,
        x1, y2 - r,
        x1, y2 - r,
        x1, y1 + r,
        x1, y1 + r,
        x1, y1,
    ]
    return canvas.create_polygon(pts, smooth=True, splinesteps=24, **kwargs)


# class RoundedCard(tk.Canvas):
    """Elevated container card with smooth rounded corners and interior padding."""

    # def __init__(
    #     self,
    #     master: tk.Misc,
    #     outer_bg: str,
    #     card_bg: str,
    #     border_color: str,
    #     radius: int = 14,
    #     pad_x: int = 12,
    #     pad_y: int = 10,
    #     border_width: float = 1.0,
    #     auto_height: bool = False,
    #     height: Optional[int] = None,
    # ) -> None:
    #     init_kwargs = {"bg": outer_bg, "bd": 0, "highlightthickness": 0}
    #     if height is not None:
    #         init_kwargs["height"] = height
    #     super().__init__(master, **init_kwargs)

    #     self._outer_bg = outer_bg
    #     self._card_bg = card_bg
    #     self._border_color = border_color
    #     self._radius = radius
    #     self._pad_x = pad_x
    #     self._pad_y = pad_y
    #     self._border_width = border_width
    #     self._auto_height = auto_height

    #     self.body = tk.Frame(self, bg=card_bg)
    #     self._win_id = self.create_window(pad_x, pad_y, window=self.body, anchor="nw")

    #     self.bind("<Configure>", self._on_canvas_configure)
    #     if auto_height:
    #         self.body.bind("<Configure>", self._on_body_configure)

    # def _on_body_configure(self, _event: tk.Event) -> None:
    #     if not self._auto_height:
    #         return
    #     req_h = self.body.winfo_reqheight() + 2 * self._pad_y
    #     if req_h > 4 and abs(self.winfo_height() - req_h) > 1:
    #         self.configure(height=req_h)

    # def _on_canvas_configure(self, event: tk.Event) -> None:
    #     w, h = event.width, event.height
    #     if w < 8 or h < 8:
    #         return
    #     self.delete("card_bg")
    #     draw_rounded_rect(
    #         self,
    #         1, 1, w - 2, h - 2,
    #         radius=self._radius,
    #         fill=self._card_bg,
    #         outline=self._border_color,
    #         width=self._border_width,
    #         tags="card_bg",
    #     )
    #     self.tag_lower("card_bg")
    #     self.itemconfigure(
    #         self._win_id,
    #         width=max(1, w - 2 * self._pad_x),
    #         height=max(1, h - 2 * self._pad_y),
    #     )


    def __init__(
        self,
        master: tk.Misc,
        outer_bg: str,
        card_bg: str,
        border_color: str,
        radius: int = 14,
        pad_x: int = 12,
        pad_y: int = 10,
        border_width: float = 1.0,
        auto_height: bool = False,
        height: Optional[int] = None,
    ) -> None:
        init_kwargs = {"bg": outer_bg, "bd": 0, "highlightthickness": 0}
        if height is not None:
            init_kwargs["height"] = height
        elif auto_height:
            init_kwargs["height"] = 1   # don't request Tk's default ~267px
        super().__init__(master, **init_kwargs)

        self._outer_bg = outer_bg
        self._card_bg = card_bg
        self._border_color = border_color
        self._radius = radius
        self._pad_x = pad_x
        self._pad_y = pad_y
        self._border_width = border_width
        self._auto_height = auto_height and height is None

        self.body = tk.Frame(self, bg=card_bg)
        self._win_id = self.create_window(pad_x, pad_y, window=self.body, anchor="nw")

        self.bind("<Configure>", self._on_canvas_configure)
        if self._auto_height:
            self.body.bind("<Configure>", self._on_body_configure)

    def _on_body_configure(self, _event: tk.Event) -> None:
        # Body keeps its natural size, so this fires whenever content changes.
        req_h = self.body.winfo_reqheight() + 2 * self._pad_y
        if req_h > 4 and int(float(self.cget("height"))) != req_h:
            self.configure(height=req_h)

    def _on_canvas_configure(self, event: tk.Event) -> None:
        w, h = event.width, event.height
        if w < 8 or h < 8:
            return
        self.delete("card_bg")
        draw_rounded_rect(
            self,
            1, 1, w - 2, h - 2,
            radius=self._radius,
            fill=self._card_bg,
            outline=self._border_color,
            width=self._border_width,
            tags="card_bg",
        )
        self.tag_lower("card_bg")
        if self._auto_height:
            # width only: height comes from the content
            self.itemconfigure(self._win_id, width=max(1, w - 2 * self._pad_x))
        else:
            self.itemconfigure(
                self._win_id,
                width=max(1, w - 2 * self._pad_x),
                height=max(1, h - 2 * self._pad_y),
            )

    def set_colors(self, outer_bg: str, card_bg: str, border_color: str) -> None:
        self._outer_bg = outer_bg
        self._card_bg = card_bg
        self._border_color = border_color
        self.configure(bg=outer_bg)
        self.body.configure(bg=card_bg)
        w, h = self.winfo_width(), self.winfo_height()
        if w >= 8 and h >= 8:
            self.delete("card_bg")
            draw_rounded_rect(
                self,
                1, 1, w - 2, h - 2,
                radius=self._radius,
                fill=self._card_bg,
                outline=self._border_color,
                width=self._border_width,
                tags="card_bg",
            )
            self.tag_lower("card_bg")

class RoundedCard(tk.Frame):
    """Rounded container. Sizes to its content by default; pass height= to fix it."""

    def __init__(
        self,
        master: tk.Misc,
        outer_bg: str,
        card_bg: str,
        border_color: str,
        radius: int = 14,
        pad_x: int = 12,
        pad_y: int = 10,
        border_width: float = 1.0,
        auto_height: bool = False,      # kept for compatibility; natural sizing is now the default
        height: Optional[int] = None,
    ) -> None:
        super().__init__(master, bg=outer_bg, bd=0, highlightthickness=0)

        self._outer_bg = outer_bg
        self._card_bg = card_bg
        self._border_color = border_color
        self._radius = radius
        self._border_width = border_width

        # Background shape: placed, so it never affects the card's requested size.
        self._bg_canvas = tk.Canvas(
            self, bg=outer_bg, bd=0, highlightthickness=0, width=1, height=1
        )
        self._bg_canvas.place(x=0, y=0, relwidth=1, relheight=1)
        self._bg_canvas.bind("<Configure>", self._redraw)

        # Created after the canvas, so it stacks on top of it.
        self.body = tk.Frame(self, bg=card_bg)
        self.body.pack(fill="both", expand=True, padx=pad_x, pady=pad_y)

        if height is not None:
            self.configure(height=height)
            self.pack_propagate(False)

    def _redraw(self, event: Optional[tk.Event] = None) -> None:
        w = event.width if event else self._bg_canvas.winfo_width()
        h = event.height if event else self._bg_canvas.winfo_height()
        if w < 8 or h < 8:
            return
        c = self._bg_canvas
        c.delete("card_bg")
        draw_rounded_rect(
            c, 1, 1, w - 2, h - 2,
            radius=self._radius,
            fill=self._card_bg,
            outline=self._border_color,
            width=self._border_width,
            tags="card_bg",
        )

    def set_colors(self, outer_bg: str, card_bg: str, border_color: str) -> None:
        self._outer_bg = outer_bg
        self._card_bg = card_bg
        self._border_color = border_color
        self.configure(bg=outer_bg)
        self._bg_canvas.configure(bg=outer_bg)
        self.body.configure(bg=card_bg)
        self._redraw()

class RoundedButton(tk.Canvas):
    """Smooth rounded pill/button with hover state and in-place style updates."""

    def __init__(
        self,
        master: tk.Misc,
        text: str,
        command: Optional[Callable[[], None]],
        font: Tuple,
        outer_bg: str,
        fill: str,
        fg: str,
        hover_fill: Optional[str] = None,
        outline: str = "",
        radius: int = 10,
        padx: int = 14,
        pady: int = 7,
        min_width: int = 0,
    ) -> None:
        self._font_spec = font
        self._text = text
        self._command = command
        self._outer_bg = outer_bg
        self._fill = fill
        self._fg = fg
        self._hover_fill = hover_fill or fill
        self._outline = outline
        self._radius = radius
        self._padx = padx
        self._pady = pady
        self._min_width = min_width
        self._hovered = False
        self._enabled = True

        fnt = tkfont.Font(font=font)
        tw = fnt.measure(text)
        th = fnt.metrics("linespace")
        w = max(min_width, tw + 2 * padx)
        h = th + 2 * pady

        super().__init__(
            master,
            width=w,
            height=h,
            bg=outer_bg,
            bd=0,
            highlightthickness=0,
            cursor="hand2",
        )
        self._draw(w, h)

        self.bind("<Enter>", self._on_enter)
        self.bind("<Leave>", self._on_leave)
        self.bind("<Button-1>", self._on_press)
        self.bind("<ButtonRelease-1>", self._on_release)
        self.bind("<Configure>", self._on_configure)

    def _on_configure(self, event: tk.Event) -> None:
        self._draw(event.width, event.height)

    def _draw(self, w: Optional[int] = None, h: Optional[int] = None) -> None:
        cw = w if w is not None else max(self.winfo_width(), int(self["width"]))
        ch = h if h is not None else max(self.winfo_height(), int(self["height"]))
        if cw < 6 or ch < 6:
            return
        self.delete("all")
        bg_col = self._hover_fill if (self._hovered and self._enabled) else self._fill
        outline_col = self._outline if self._outline else bg_col
        draw_rounded_rect(
            self,
            1, 1, cw - 2, ch - 2,
            radius=self._radius,
            fill=bg_col,
            outline=outline_col,
            width=1,
        )
        self.create_text(
            cw / 2.0, ch / 2.0,
            text=self._text,
            fill=self._fg,
            font=self._font_spec,
        )

    def _on_enter(self, _e: tk.Event) -> None:
        self._hovered = True
        self._draw()

    def _on_leave(self, _e: tk.Event) -> None:
        self._hovered = False
        self._draw()

    def _on_press(self, _e: tk.Event) -> None:
        pass

    def _on_release(self, event: tk.Event) -> None:
        if not self._enabled or self._command is None:
            return
        if 0 <= event.x <= self.winfo_width() and 0 <= event.y <= self.winfo_height():
            self._command()

    def set_text(self, text: str) -> None:
        if text == self._text:
            return
        self._text = text
        fnt = tkfont.Font(font=self._font_spec)
        w = max(self._min_width, fnt.measure(text) + 2 * self._padx)
        h = fnt.metrics("linespace") + 2 * self._pady
        self.configure(width=w, height=h)
        self._draw(w, h)

    def set_colors(
        self,
        fill: str,
        fg: str,
        hover_fill: Optional[str] = None,
        outline: str = "",
        outer_bg: Optional[str] = None,
    ) -> None:
        self._fill = fill
        self._fg = fg
        self._hover_fill = hover_fill or fill
        self._outline = outline
        if outer_bg is not None:
            self._outer_bg = outer_bg
            self.configure(bg=outer_bg)
        self._draw()

    def set_enabled(self, enabled: bool) -> None:
        self._enabled = enabled
        self.configure(cursor="hand2" if enabled else "arrow")
        self._draw()
