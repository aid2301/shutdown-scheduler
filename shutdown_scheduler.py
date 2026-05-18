"""
定时关机工具 - 现代白色风格，DPI 自适应
"""

import tkinter as tk
from tkinter import messagebox
import subprocess
import ctypes
import ctypes.wintypes as wintypes
import threading
import math
from datetime import datetime, timedelta
import struct
import os

# ── Windows API ────────────────────────────────────────────────────────
GW_OWNER = 4
GWL_STYLE = -16
GWL_EXSTYLE = -20
WS_EX_TOOLWINDOW = 0x00000080
WS_EX_NOACTIVATE = 0x08000000
WM_CLOSE = 0x0010

user32 = ctypes.windll.user32
user32.EnumWindows.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
user32.EnumWindows.restype = ctypes.c_bool
user32.IsWindowVisible.argtypes = [wintypes.HWND]
user32.IsWindowVisible.restype = wintypes.BOOL
user32.GetWindowTextW.argtypes = [wintypes.HWND, ctypes.c_wchar_p, ctypes.c_int]
user32.GetWindowTextW.restype = ctypes.c_int
user32.GetWindowTextLengthW.argtypes = [wintypes.HWND]
user32.GetWindowTextLengthW.restype = ctypes.c_int
user32.GetWindowLongW.argtypes = [wintypes.HWND, ctypes.c_int]
user32.GetWindowLongW.restype = ctypes.c_long
user32.GetWindow.argtypes = [wintypes.HWND, ctypes.c_uint]
user32.GetWindow.restype = wintypes.HWND
user32.PostMessageW.argtypes = [wintypes.HWND, ctypes.c_uint, wintypes.WPARAM, wintypes.LPARAM]
user32.PostMessageW.restype = wintypes.BOOL

# ── DPI 缩放 ───────────────────────────────────────────────────────────
SCALE = 1.0


def S(v):
    """将像素值按 DPI 缩放比例缩放。"""
    return max(1, int(v * SCALE))


def F(name, size, weight="normal"):
    """生成按 DPI 缩放的字体元组。"""
    return (name, max(1, int(size * SCALE)), weight)


# ── Theme ──────────────────────────────────────────────────────────────
C = {
    "bg":       "#F7F8FA",
    "card":     "#FFFFFF",
    "border":   "#E8ECF0",
    "input_bg": "#F3F5F7",
    "input_bd": "#D8DEE4",
    "input_fx": "#3B82F6",
    "text":     "#1A1D21",
    "text2":    "#5E6673",
    "text3":    "#9CA3B0",
    "blue":     "#3B82F6",
    "blue_h":   "#2563EB",
    "blue_lt":  "#EFF6FF",
    "red":      "#EF4444",
    "red_h":    "#DC2626",
    "red_lt":   "#FEF2F2",
    "orange":   "#F59E0B",
    "green":    "#10B981",
    "green_lt": "#ECFDF5",
    "white":    "#FFFFFF",
}


# ── 窗口检测 ───────────────────────────────────────────────────────────
def is_real_window(hwnd):
    if not user32.IsWindowVisible(hwnd):
        return False
    exstyle = user32.GetWindowLongW(hwnd, GWL_EXSTYLE)
    if exstyle & WS_EX_TOOLWINDOW or exstyle & WS_EX_NOACTIVATE:
        return False
    if user32.GetWindowTextLengthW(hwnd) == 0:
        return False
    if user32.GetWindow(hwnd, GW_OWNER):
        return False
    return True


def close_foreground_apps():
    @ctypes.WINFUNCTYPE(ctypes.c_bool, wintypes.HWND, ctypes.c_void_p)
    def callback(hwnd, _):
        if is_real_window(hwnd):
            length = user32.GetWindowTextLengthW(hwnd)
            buf = ctypes.create_unicode_buffer(length + 1)
            user32.GetWindowTextW(hwnd, buf, length + 1)
            title = buf.value
            if title and title not in ("Program Manager", "Task Switching"):
                try:
                    user32.PostMessageW(hwnd, WM_CLOSE, 0, 0)
                except Exception:
                    pass
        return True
    user32.EnumWindows(callback, 0)


# ── 生成图标 ───────────────────────────────────────────────────────────
def generate_icon():
    """生成一个电源按钮风格的 ICO 文件，返回 bytes。"""
    sizes = [16, 32, 48, 64]
    images = []

    for size in sizes:
        pixels = []
        cx, cy = size / 2, size / 2
        r_outer = size * 0.38
        r_inner = size * 0.28
        line_w = max(1, size // 12)

        for y in range(size):
            row = []
            for x in range(size):
                dx, dy = x - cx + 0.5, y - cy + 0.5
                dist = (dx * dx + dy * dy) ** 0.5

                angle = math.atan2(-dy, dx)
                arc_start = math.radians(60)
                arc_end = math.radians(300)
                on_arc = (dist >= r_inner and dist <= r_outer and
                          (angle >= arc_start or angle <= arc_end))

                on_line = (abs(dx) <= line_w and dy < -r_inner * 0.3 and
                           dy > -r_outer - line_w * 2)

                if on_arc or on_line:
                    row.extend([59, 130, 246, 255])
                else:
                    row.extend([0, 0, 0, 0])
            pixels.append(bytes(row))

        raw = b"".join(pixels)
        bmp_header = struct.pack('<IiiHHIIiiII',
                                 40, size, size * 2, 1, 32, 0,
                                 len(raw), 0, 0, 0, 0)
        images.append((size, bmp_header + raw))

    ico_header = struct.pack('<HHH', 0, 1, len(images))
    entries = []
    data_offset = 6 + 16 * len(images)
    for size, data in images:
        w = 0 if size >= 256 else size
        h = 0 if size >= 256 else size
        entries.append(struct.pack('<BBBBHHII', w, h, 0, 0, 1, 32,
                                   len(data), data_offset))
        data_offset += len(data)

    return ico_header + b"".join(entries) + b"".join(d for _, d in images)


# ── 圆角矩形绘制 ───────────────────────────────────────────────────────
def rounded_rect(canvas, x1, y1, x2, y2, r=12, fill="#FFFFFF", outline="#E8ECF0"):
    points = [
        x1 + r, y1, x2 - r, y1,
        x2, y1, x2, y1 + r,
        x2, y2 - r, x2, y2,
        x2 - r, y2, x1 + r, y2,
        x1, y2, x1, y2 - r,
        x1, y1 + r, x1, y1,
    ]
    return canvas.create_polygon(points, smooth=True, fill=fill, outline=outline, width=1)


# ── 自定义按钮 ─────────────────────────────────────────────────────────
class Button(tk.Canvas):
    def __init__(self, parent, text, command, bg=C["blue"], bg_hover=C["blue_h"],
                 fg="white", width=200, height=42, radius=10, **kw):
        self.btn_w = S(width)
        self.btn_h = S(height)
        super().__init__(parent, width=self.btn_w, height=self.btn_h,
                         bg=parent["bg"], highlightthickness=0, **kw)
        self.command = command
        self.bg_color = bg
        self.bg_hover = bg_hover
        self.fg_color = fg
        self.radius = S(radius)
        self.label = text
        self.enabled = True
        self._draw(bg)
        self.bind("<Enter>", self._on_enter)
        self.bind("<Leave>", self._on_leave)
        self.bind("<Button-1>", self._on_click)

    def _draw(self, color):
        self.delete("all")
        w, h, r = self.btn_w, self.btn_h, self.radius
        self.create_rectangle(S(2), S(4), w + S(2), h + S(4), fill="#E0E3E8", outline="")
        rounded_rect(self, 0, 0, w, h, r, fill=color, outline=color)
        self.create_text(w // 2, h // 2, text=self.label,
                         fill=self.fg_color, font=F("Microsoft YaHei UI", 11, "bold"))

    def _on_enter(self, _):
        if self.enabled:
            self._draw(self.bg_hover)

    def _on_leave(self, _):
        if self.enabled:
            self._draw(self.bg_color)

    def _on_click(self, _):
        if self.enabled and self.command:
            self.command()

    def set_enabled(self, enabled):
        self.enabled = enabled
        self._draw(self.bg_color if enabled else C["border"])


# ── 主应用 ─────────────────────────────────────────────────────────────
class App:
    def __init__(self, root):
        self.root = root
        self.root.title("定时关机")
        self.root.resizable(False, False)
        self.root.configure(bg=C["bg"])

        # 图标
        try:
            icon_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "关机.ico")
            self.root.iconbitmap(icon_path)
        except Exception:
            pass

        self.shutdown_time = None
        self.timer_running = False
        self.apps_closed = False

        self._build()

    # ── 构建 UI ────────────────────────────────────────────────────────
    def _build(self):
        main = tk.Frame(self.root, bg=C["bg"])
        main.pack(fill="both", expand=True, padx=S(24), pady=S(20))

        # ── 顶部标题 ───────────────────────────────────────────────────
        header = tk.Frame(main, bg=C["bg"])
        header.pack(fill="x", pady=(0, S(20)))

        # 电源图标
        icon_size = S(40)
        icon_cv = tk.Canvas(header, width=icon_size, height=icon_size,
                            bg=C["bg"], highlightthickness=0)
        icon_cv.pack(side="left", padx=(0, S(12)))
        cx = cy = icon_size / 2
        r_out = icon_size * 0.42
        r_in = icon_size * 0.30
        lw = max(2, S(2.5))
        icon_cv.create_oval(cx - r_out, cy - r_out, cx + r_out, cy + r_out,
                            fill=C["blue_lt"], outline=C["blue"], width=lw)
        icon_cv.create_line(cx, cy - r_in * 0.6, cx, cy - r_out - S(2),
                            fill=C["blue"], width=lw, capstyle=tk.ROUND)
        arc_pts = []
        for deg in range(60, 301, 5):
            rad = math.radians(deg)
            arc_pts.append(cx + r_in * math.cos(rad))
            arc_pts.append(cy - r_in * math.sin(rad))
        icon_cv.create_line(arc_pts, fill=C["blue"], width=lw, capstyle=tk.ROUND, smooth=True)

        # 标题文字
        title_frame = tk.Frame(header, bg=C["bg"])
        title_frame.pack(side="left")
        tk.Label(title_frame, text="定时关机", font=F("Microsoft YaHei UI", 16, "bold"),
                 bg=C["bg"], fg=C["text"]).pack(anchor="w")
        tk.Label(title_frame, text="自动关闭前台应用 · 定时关机", font=F("Microsoft YaHei UI", 9),
                 bg=C["bg"], fg=C["text3"]).pack(anchor="w")

        # ── 模式选择 ───────────────────────────────────────────────────
        self._label(main, "选择模式")
        mode_card = self._card(main)
        self.mode_var = tk.StringVar(value="timer")
        self.mode_widgets = {}

        self.mode_widgets["timer"] = self._radio(
            mode_card, "⏱  倒计时模式", "timer", row=0)
        self.mode_widgets["time"] = self._radio(
            mode_card, "🕐  指定时间", "time", row=1)

        # ── 参数设置 ───────────────────────────────────────────────────
        self._label(main, "参数设置")
        settings_card = self._card(main)

        # 倒计时面板
        self.timer_panel = tk.Frame(settings_card, bg=C["card"])
        self.timer_panel.pack(fill="x", padx=S(18), pady=(S(14), 0))

        r1 = tk.Frame(self.timer_panel, bg=C["card"])
        r1.pack(fill="x", pady=(0, S(10)))
        tk.Label(r1, text="分钟后关机", font=F("Microsoft YaHei UI", 10),
                 bg=C["card"], fg=C["text2"]).pack(side="right")
        self.minutes_var = tk.StringVar(value="30")
        self._entry(r1, self.minutes_var, width=6).pack(side="right", padx=(0, S(8)))
        tk.Label(r1, text="在", font=F("Microsoft YaHei UI", 10),
                 bg=C["card"], fg=C["text2"]).pack(side="right")

        # 指定时间面板
        self.time_panel = tk.Frame(settings_card, bg=C["card"])

        r2 = tk.Frame(self.time_panel, bg=C["card"])
        r2.pack(fill="x", pady=(0, S(10)))
        tk.Label(r2, text="关机", font=F("Microsoft YaHei UI", 10),
                 bg=C["card"], fg=C["text2"]).pack(side="right")
        now = datetime.now() + timedelta(hours=1)
        self.hour_var = tk.StringVar(value=now.strftime("%H"))
        self.min_var = tk.StringVar(value=now.strftime("%M"))
        self._entry(r2, self.min_var, width=4).pack(side="right")
        tk.Label(r2, text=":", font=F("Consolas", 12),
                 bg=C["card"], fg=C["text"]).pack(side="right")
        self._entry(r2, self.hour_var, width=4).pack(side="right")
        tk.Label(r2, text="在", font=F("Microsoft YaHei UI", 10),
                 bg=C["card"], fg=C["text2"]).pack(side="right", padx=(0, S(4)))

        # 提前关闭应用
        tk.Frame(settings_card, bg=C["border"], height=S(1)).pack(
            fill="x", padx=S(18), pady=(S(4), S(10)))

        r3 = tk.Frame(settings_card, bg=C["card"])
        r3.pack(fill="x", padx=S(18), pady=(0, S(14)))
        tk.Label(r3, text="分钟前提前关闭前台应用", font=F("Microsoft YaHei UI", 10),
                 bg=C["card"], fg=C["text2"]).pack(side="right")
        self.warn_var = tk.StringVar(value="2")
        self._entry(r3, self.warn_var, width=4).pack(side="right", padx=(0, S(8)))
        tk.Label(r3, text="关机前", font=F("Microsoft YaHei UI", 10),
                 bg=C["card"], fg=C["text2"]).pack(side="right")

        # ── 倒计时显示 ─────────────────────────────────────────────────
        self._label(main, "状态")
        status_card = self._card(main)

        self.status_label = tk.Label(
            status_card, text="未设置 — 点击下方按钮开始",
            font=F("Microsoft YaHei UI", 9), bg=C["card"], fg=C["text3"]
        )
        self.status_label.pack(pady=(S(14), S(4)))

        self.countdown_label = tk.Label(
            status_card, text="00:00:00", font=F("Consolas", 34, "bold"),
            bg=C["card"], fg=C["text3"]
        )
        self.countdown_label.pack(pady=(0, S(4)))

        self.detail_label = tk.Label(
            status_card, text="",
            font=F("Microsoft YaHei UI", 9), bg=C["card"], fg=C["text3"]
        )
        self.detail_label.pack(pady=(0, S(14)))

        # ── 按钮 ───────────────────────────────────────────────────────
        btn_frame = tk.Frame(main, bg=C["bg"])
        btn_frame.pack(fill="x", pady=(S(18), 0))

        bw, bh = int(190 * SCALE), int(44 * SCALE)
        self.start_btn = Button(
            btn_frame, "开始定时", self._start,
            bg=C["blue"], bg_hover=C["blue_h"], width=190, height=44
        )
        self.start_btn.pack(side="left", padx=(0, S(12)))

        self.cancel_btn = Button(
            btn_frame, "取消关机", self._cancel,
            bg=C["red"], bg_hover=C["red_h"], width=190, height=44
        )
        self.cancel_btn.pack(side="left")
        self.cancel_btn.set_enabled(False)

        # ── 底部时钟 ───────────────────────────────────────────────────
        footer = tk.Frame(main, bg=C["bg"])
        footer.pack(fill="x", pady=(S(14), 0))
        self.clock_label = tk.Label(
            footer, text=datetime.now().strftime("%H:%M:%S"),
            font=F("Consolas", 9), bg=C["bg"], fg=C["text3"]
        )
        self.clock_label.pack(side="right")
        self._tick_clock()

    # ── UI 工具 ────────────────────────────────────────────────────────
    def _label(self, parent, text):
        tk.Label(parent, text=text, font=F("Microsoft YaHei UI", 8, "bold"),
                 bg=C["bg"], fg=C["text3"], anchor="w").pack(
            fill="x", pady=(S(14), S(4)))

    def _card(self, parent):
        f = tk.Frame(parent, bg=C["card"], highlightbackground=C["border"],
                     highlightthickness=1)
        f.pack(fill="x")
        return f

    def _entry(self, parent, var, width=6):
        e = tk.Entry(parent, textvariable=var, font=F("Consolas", 11),
                     bg=C["input_bg"], fg=C["text"], insertbackground=C["text"],
                     relief="flat", bd=0, highlightthickness=1.5,
                     highlightcolor=C["input_fx"], highlightbackground=C["input_bd"],
                     width=width, justify="center")
        return e

    def _radio(self, parent, text, value, row):
        frame = tk.Frame(parent, bg=C["card"])
        frame.grid(row=row, column=0, sticky="w",
                   padx=S(18), pady=(S(10) if row == 0 else 0, S(10)))

        is_sel = self.mode_var.get() == value
        cs = S(20)  # canvas size
        outer = tk.Canvas(frame, width=cs, height=cs, bg=C["card"], highlightthickness=0)
        outer.pack(side="left", padx=(0, S(8)))
        outer.create_oval(S(2), S(2), cs - S(2), cs - S(2),
                          outline=C["blue"] if is_sel else C["input_bd"], width=2)
        if is_sel:
            outer.create_oval(S(6), S(6), cs - S(6), cs - S(6),
                              fill=C["blue"], outline="")

        lbl = tk.Label(frame, text=text, font=F("Microsoft YaHei UI", 10),
                       bg=C["card"], fg=C["text"], cursor="hand2")
        lbl.pack(side="left")

        def on_click(e=None):
            self.mode_var.set(value)
            self._refresh_radios()

        for w in [frame, outer, lbl]:
            w.bind("<Button-1>", on_click)

        return {"outer": outer, "value": value}

    def _refresh_radios(self):
        cs = S(20)
        for val, w in self.mode_widgets.items():
            w["outer"].delete("all")
            is_sel = self.mode_var.get() == val
            w["outer"].create_oval(S(2), S(2), cs - S(2), cs - S(2),
                                   outline=C["blue"] if is_sel else C["input_bd"], width=2)
            if is_sel:
                w["outer"].create_oval(S(6), S(6), cs - S(6), cs - S(6),
                                       fill=C["blue"], outline="")

        if self.mode_var.get() == "timer":
            self.time_panel.pack_forget()
            self.timer_panel.pack(fill="x", padx=S(18), pady=(S(14), 0))
        else:
            self.timer_panel.pack_forget()
            self.time_panel.pack(fill="x", padx=S(18), pady=(S(14), 0))

    # ── 逻辑 ───────────────────────────────────────────────────────────
    def _tick_clock(self):
        self.clock_label.configure(text=datetime.now().strftime("%H:%M:%S"))
        self.root.after(1000, self._tick_clock)

    def _validate(self):
        mode = self.mode_var.get()
        if mode == "timer":
            try:
                v = int(self.minutes_var.get())
                if v <= 0 or v > 1440:
                    raise ValueError
            except ValueError:
                messagebox.showerror("输入错误", "请输入有效分钟数（1-1440）")
                return False
        else:
            try:
                h, m = int(self.hour_var.get()), int(self.min_var.get())
                if not (0 <= h <= 23 and 0 <= m <= 59):
                    raise ValueError
            except ValueError:
                messagebox.showerror("输入错误", "请输入有效时间（00:00 - 23:59）")
                return False
        try:
            v = int(self.warn_var.get())
            if v < 0 or v > 60:
                raise ValueError
        except ValueError:
            messagebox.showerror("输入错误", "提前关闭时间请输入 0-60 分钟")
            return False
        return True

    def _start(self):
        if not self._validate():
            return

        now = datetime.now()
        mode = self.mode_var.get()

        if mode == "timer":
            mins = int(self.minutes_var.get())
            self.shutdown_time = now + timedelta(minutes=mins)
        else:
            self.shutdown_time = now.replace(
                hour=int(self.hour_var.get()),
                minute=int(self.min_var.get()), second=0, microsecond=0)
            if self.shutdown_time <= now:
                self.shutdown_time += timedelta(days=1)

        remaining = int((self.shutdown_time - now).total_seconds())
        self.warn_seconds = int(self.warn_var.get()) * 60
        self.apps_closed = False

        subprocess.run(["shutdown", "/s", "/t", str(remaining)],
                       capture_output=True, shell=True)

        self.timer_running = True
        self.start_btn.set_enabled(False)
        self.cancel_btn.set_enabled(True)

        target = self.shutdown_time.strftime("%H:%M:%S")
        self.status_label.configure(text=f"已设置 · 将在 {target} 关机", fg=C["blue"])
        self.detail_label.configure(text=f"剩余约 {remaining // 60} 分钟", fg=C["text2"])
        self._tick_countdown()

    def _tick_countdown(self):
        if not self.timer_running:
            return

        remaining = int((self.shutdown_time - datetime.now()).total_seconds())

        if remaining <= 0:
            self.countdown_label.configure(text="00:00:00", fg=C["red"])
            self.status_label.configure(text="正在关机…", fg=C["red"])
            return

        if remaining <= self.warn_seconds and not self.apps_closed:
            self.apps_closed = True
            self.status_label.configure(text="正在关闭前台应用…", fg=C["orange"])
            threading.Thread(target=close_foreground_apps, daemon=True).start()

        h, rem = divmod(remaining, 3600)
        m, s = divmod(rem, 60)
        self.countdown_label.configure(text=f"{h:02d}:{m:02d}:{s:02d}")

        if remaining <= 60:
            self.countdown_label.configure(fg=C["red"])
            self.status_label.configure(fg=C["red"])
        elif remaining <= 300:
            self.countdown_label.configure(fg=C["orange"])
        else:
            self.countdown_label.configure(fg=C["blue"])

        self.detail_label.configure(
            text=f"约 {remaining // 60} 分 {remaining % 60} 秒后关机", fg=C["text2"])

        self.root.after(500, self._tick_countdown)

    def _cancel(self):
        self.timer_running = False
        subprocess.run(["shutdown", "/a"], capture_output=True, shell=True)

        self.shutdown_time = None
        self.apps_closed = False

        self.start_btn.set_enabled(True)
        self.cancel_btn.set_enabled(False)

        self.status_label.configure(text="已取消", fg=C["text3"])
        self.countdown_label.configure(text="00:00:00", fg=C["text3"])
        self.detail_label.configure(text="")


def main():
    global SCALE

    # 隐藏控制台
    try:
        ctypes.windll.user32.ShowWindow(
            ctypes.windll.kernel32.GetConsoleWindow(), 0)
    except Exception:
        pass

    # DPI 感知
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        try:
            ctypes.windll.user32.SetProcessDPIAware()
        except Exception:
            pass

    # 获取缩放比例
    try:
        dc = ctypes.windll.user32.GetDC(0)
        dpi = ctypes.windll.gdi32.GetDeviceCaps(dc, 88)
        ctypes.windll.user32.ReleaseDC(0, dc)
        SCALE = dpi / 96.0
    except Exception:
        SCALE = 1.0

    root = tk.Tk()
    root.geometry(f"{int(440 * SCALE)}x{int(620 * SCALE)}")
    try:
        root.tk.call('tk', 'scaling', SCALE)
    except Exception:
        pass

    App(root)
    root.mainloop()


if __name__ == "__main__":
    main()
