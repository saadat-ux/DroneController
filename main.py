import math
import os
import struct
import time
import wave
import datetime
from collections import deque
from kivy.app import App
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.widget import Widget
from kivy.uix.behaviors import ButtonBehavior
from kivy.uix.button import Button
from kivy.uix.label import Label
from kivy.uix.slider import Slider
from kivy.uix.progressbar import ProgressBar
from kivy.uix.popup import Popup
from kivy.uix.scrollview import ScrollView
from kivy.uix.textinput import TextInput
from kivy.uix.checkbox import CheckBox
from kivy.core.audio import SoundLoader
from kivy.network.urlrequest import UrlRequest
from kivy.clock import Clock
from kivy.core.window import Window
from kivy.graphics import Color, Ellipse, Line, RoundedRectangle
from kivy.properties import NumericProperty, BooleanProperty, ListProperty
from kivy.metrics import dp

try:
    from plyer import accelerometer
except Exception:
    accelerometer = None

# ---- پالت رنگی روز و شب ----
DAY = {
    "bg": (0.95, 0.96, 0.98, 1),
    "panel": (1, 1, 1, 1),
    "accent": (0.05, 0.45, 0.85, 1),
    "text": (0.1, 0.12, 0.16, 1),
    "dim": (0.4, 0.45, 0.52, 1),
    "joy": (0.9, 0.92, 0.95, 1),
    "ring": (0.7, 0.75, 0.82, 1),
    "grid": (0.75, 0.78, 0.84, 1),
    "off": (0.7, 0.7, 0.74, 1),
}
NIGHT = {
    "bg": (0.04, 0.05, 0.08, 1),
    "panel": (0.09, 0.11, 0.17, 1),
    "accent": (0.2, 0.8, 1, 1),
    "text": (0.92, 0.95, 1, 1),
    "dim": (0.5, 0.6, 0.7, 1),
    "joy": (0.07, 0.09, 0.13, 1),
    "ring": (0.22, 0.28, 0.36, 1),
    "grid": (0.2, 0.35, 0.5, 1),
    "off": (0.3, 0.3, 0.35, 1),
}
P = dict(NIGHT)            # پالت فعال
THEMED = []                # (ویجت، صفت، کلید رنگ) برای به‌روزرسانی
PANELS = []
JOYSTICKS = []

GREEN = (0.15, 0.9, 0.5, 1)
ORANGE = (1, 0.6, 0.15, 1)
RED = (0.95, 0.25, 0.25, 1)

Window.clearcolor = P["bg"]


def reg(w, attr, key):
    THEMED.append((w, attr, key))
    setattr(w, attr, P[key])
    return w


def clamp(v):
    return max(0, min(100, int(v)))


def make_tone_file(path, f_start, f_end, seconds=0.35, rate=44100):
    """یک چیرپ نرم (تون از f_start به f_end) می‌سازه"""
    n = int(rate * seconds)
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        frames = bytearray()
        phase = 0.0
        for i in range(n):
            t = i / n
            freq = f_start + (f_end - f_start) * t
            phase += 2 * math.pi * freq / rate
            attack = min(1.0, i / (0.015 * rate))
            release = min(1.0, (n - i) / (0.10 * rate))
            env = attack * release
            s = math.sin(phase) + 0.25 * math.sin(2 * phase)
            v = int(0.45 * env * s / 1.25 * 32767)
            frames += struct.pack("<h", v)
        w.writeframes(bytes(frames))


class Panel(BoxLayout):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        with self.canvas.before:
            self.col = Color(*P["panel"])
            self.bg = RoundedRectangle(pos=self.pos, size=self.size, radius=[dp(18)])
        self.bind(pos=self._upd, size=self._upd)
        PANELS.append(self)

    def refresh(self):
        self.col.rgba = P["panel"]

    def _upd(self, *_):
        self.bg.pos = self.pos
        self.bg.size = self.size


class Dot(Widget):
    color = ListProperty([1, 0.3, 0.3, 1])

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.bind(pos=self.draw, size=self.draw, color=self.draw)

    def draw(self, *_):
        self.canvas.clear()
        with self.canvas:
            Color(*self.color)
            d = min(self.width, self.height) * 0.6
            Ellipse(pos=(self.center_x - d / 2, self.center_y - d / 2), size=(d, d))


class MenuDots(ButtonBehavior, Widget):
    """سه‌نقطه‌ی عمودی منو، مثل اندروید"""

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.bind(pos=self.draw, size=self.draw, state=self.draw)

    def draw(self, *_):
        self.canvas.clear()
        cx, cy = self.center
        d = dp(5)
        k = 0.6 if self.state == "down" else 1
        t = P["text"]
        with self.canvas:
            Color(t[0] * k, t[1] * k, t[2] * k, 1)
            for dy in (-dp(9), 0, dp(9)):
                Ellipse(pos=(cx - d / 2, cy + dy - d / 2), size=(d, d))


class CircleBtn(ButtonBehavior, Label):
    """دکمه‌ی گرد یا بیضی با سایه، به سبک Material"""

    def __init__(self, bgc=RED, oval=False, **kwargs):
        super().__init__(**kwargs)
        self.bgc = bgc
        self.oval = oval
        with self.canvas.before:
            Color(0, 0, 0, 0.35)
            self.shadow = Ellipse()
            self.col = Color(*bgc)
            self.circle = Ellipse()
        self.bind(pos=self._upd, size=self._upd, state=self._upd)
        self._upd()

    def _upd(self, *_):
        k_s = 0.92
        if self.oval:
            w = self.width * k_s
            h = self.height * k_s
        else:
            w = h = min(self.width, self.height) * k_s
        cx, cy = self.center_x, self.center_y
        self.shadow.size = (w + dp(4), h + dp(4))
        self.shadow.pos = (cx - w / 2 - dp(2), cy - h / 2 - dp(4))
        self.circle.size = (w, h)
        self.circle.pos = (cx - w / 2, cy - h / 2)
        k = 0.78 if self.state == "down" else 1
        self.col.rgba = (self.bgc[0] * k, self.bgc[1] * k, self.bgc[2] * k, 1)


class Joystick(Widget):
    nx = NumericProperty(0)
    ny = NumericProperty(0)
    spring = BooleanProperty(True)
    enabled = BooleanProperty(False)

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.active = False
        self.bind(pos=self.draw, size=self.draw, nx=self.draw,
                  ny=self.draw, enabled=self.draw)
        JOYSTICKS.append(self)

    def _radius(self):
        return min(self.width, self.height) / 2 * 0.9

    def draw(self, *_):
        self.canvas.clear()
        cx, cy = self.center
        R = self._radius()
        kr = R * 0.3
        with self.canvas:
            Color(*P["joy"])
            Ellipse(pos=(cx - R, cy - R), size=(2 * R, 2 * R))
            Color(*P["grid"][:3], 0.6 if self.active else 0.3)
            Line(circle=(cx, cy, R + dp(4)), width=dp(2))
            Color(*P["ring"])
            Line(circle=(cx, cy, R), width=dp(2))
            Line(points=[cx - R, cy, cx + R, cy], width=1)
            Line(points=[cx, cy - R, cx, cy + R], width=1)
            if not self.enabled:
                Color(*P["off"])
            elif self.active:
                Color(*GREEN)
            else:
                Color(*P["accent"])
            kx = cx + self.nx * (R - kr)
            ky = cy + self.ny * (R - kr)
            Ellipse(pos=(kx - kr, ky - kr), size=(2 * kr, 2 * kr))

    def _move_to(self, touch):
        cx, cy = self.center
        R = self._radius()
        dx = (touch.x - cx) / R
        dy = (touch.y - cy) / R
        d = math.hypot(dx, dy)
        if d > 1:
            dx, dy = dx / d, dy / d
        self.nx = dx
        self.ny = dy

    def on_touch_down(self, touch):
        if self.enabled and self.collide_point(*touch.pos):
            touch.grab(self)
            self.active = True
            self._move_to(touch)
            return True
        return super().on_touch_down(touch)

    def on_touch_move(self, touch):
        if touch.grab_current is self:
            self._move_to(touch)
            return True
        return super().on_touch_move(touch)

    def on_touch_up(self, touch):
        if touch.grab_current is self:
            touch.ungrab(self)
            self.active = False
            if self.spring:
                self.nx = 0
                self.ny = 0
            return True
        return super().on_touch_up(touch)


class DroneApp(App):
    def build(self):
        self.cfg = {
            "ip": "192.168.4.1",
            "steer": 40,
            "max_thr": 100,
            "trim1": 0,
            "trim2": 0,
            "invert": False,
            "tilt": False,
            "tilt_deg": 25,
            "theme": "auto",          # auto / day / night
        }
        self._busy = False
        self.armed = False
        self.tilt_nx = 0.0
        self.tilt_zero = 0.0
        self.tilt_ok = False

        self.link_hist = deque(maxlen=20)
        self.ping_ms = 0.0
        self.req_t0 = 0.0

        if accelerometer is not None:
            try:
                accelerometer.enable()
                self.tilt_ok = True
            except Exception:
                self.tilt_ok = False

        self.snd_active = self._load_sound("active_v1.wav", 880.0, 1320.0)
        self.snd_stop = self._load_sound("stop_v1.wav", 1100.0, 440.0)

        # ---- ساخت ویجت‌ها (یک بار) ----
        self.header = BoxLayout(spacing=dp(8))
        title = reg(Label(text="DRONE CONTROL", bold=True, font_size=dp(20),
                          size_hint=(1, 1)), "color", "accent")
        self.dot = Dot(size_hint=(None, 1), width=dp(24), color=RED)
        self.menu = MenuDots(size_hint=(None, 1), width=dp(40))
        self.menu.bind(on_press=self.open_settings)
        self.header.add_widget(title)
        self.header.add_widget(self.dot)
        self.header.add_widget(self.menu)

        self.bars = Panel(orientation="horizontal", padding=dp(12), spacing=dp(12))
        self.thr_lbl = reg(Label(text="THR 0%", font_size=dp(17)), "color", "text")
        self.lbl1 = reg(Label(text="M1 0%", font_size=dp(17)), "color", "text")
        self.lbl2 = reg(Label(text="M2 0%", font_size=dp(17)), "color", "text")
        self.bar1 = ProgressBar(max=100, value=0)
        self.bar2 = ProgressBar(max=100, value=0)
        for lbl, bar in ((self.lbl1, self.bar1), (self.lbl2, self.bar2)):
            col = BoxLayout(orientation="vertical", spacing=dp(4))
            col.add_widget(lbl)
            col.add_widget(bar)
            self.bars.add_widget(col)
        thr_col = BoxLayout(orientation="vertical", size_hint=(0.6, 1))
        thr_col.add_widget(self.thr_lbl)
        self.bars.add_widget(thr_col)

        self.sticks = Panel(orientation="horizontal", padding=dp(10), spacing=dp(14))
        left_box = BoxLayout(orientation="vertical", spacing=dp(6))
        self.left = Joystick(spring=False, ny=-1)
        left_box.add_widget(reg(Label(text="THROTTLE", font_size=dp(14),
                                      size_hint=(1, 0.1)), "color", "dim"))
        left_box.add_widget(self.left)

        right_box = BoxLayout(orientation="vertical", spacing=dp(6))
        self.steer_lbl = reg(Label(text="STEER", font_size=dp(14),
                                   size_hint=(1, 0.1)), "color", "dim")
        self.right = Joystick(spring=True)
        right_box.add_widget(self.steer_lbl)
        right_box.add_widget(self.right)

        self.sticks.add_widget(left_box)
        self.sticks.add_widget(right_box)

        self.state_lbl = Label(text="DISARMED", bold=True, font_size=dp(18),
                               color=P["dim"], size_hint=(1, 0.08))

        self.btns = BoxLayout(orientation="horizontal", spacing=dp(20),
                              padding=[dp(20), dp(6)])
        self.arm_btn = CircleBtn(text="ARM", bold=True, font_size=dp(20),
                                 bgc=GREEN, color=(0.05, 0.05, 0.08, 1))
        self.arm_btn.bind(on_press=self.arm)
        self.stop_btn = CircleBtn(text="STOP", bold=True, font_size=dp(20),
                                  bgc=RED, color=(1, 1, 1, 1))
        self.stop_btn.bind(on_press=self.stop_all)
        self.btns.add_widget(self.arm_btn)
        self.btns.add_widget(self.stop_btn)

        self.root = BoxLayout(orientation="vertical", padding=dp(12), spacing=dp(10))

        self.apply_theme(self.cfg["theme"])
        self._apply_mode()
        self.apply_layout()
        Window.bind(size=self.on_resize)
        Clock.schedule_interval(self.tick, 0.15)
        Clock.schedule_interval(self.check_auto_theme, 60)
        return self.root

    # ---- روز / شب ----
    def _is_night(self):
        h = datetime.datetime.now().hour
        return h >= 19 or h < 6

    def apply_theme(self, mode):
        night = mode == "night" or (mode == "auto" and self._is_night())
        P.clear()
        P.update(NIGHT if night else DAY)
        Window.clearcolor = P["bg"]
        for w, attr, key in THEMED:
            setattr(w, attr, P[key])
        for pnl in PANELS:
            pnl.refresh()
        for j in JOYSTICKS:
            j.draw()
        self.menu.draw()
        self.state_lbl.color = P["dim"] if not self.armed else self.state_lbl.color

    def check_auto_theme(self, *_):
        if self.cfg["theme"] == "auto":
            self.apply_theme("auto")

    # ---- چیدمان ریسپانسیو ----
    def on_resize(self, *_):
        Clock.unschedule(self.apply_layout)
        Clock.schedule_once(self.apply_layout, 0.05)

    def apply_layout(self, *_):
        for w in (self.header, self.bars, self.sticks, self.state_lbl, self.btns):
            if w.parent:
                w.parent.remove_widget(w)
        self.root.clear_widgets()

        landscape = Window.width >= Window.height
        if landscape:
            self.root.orientation = "vertical"
            self.root.padding = [dp(10), dp(6)]
            self.root.spacing = dp(4)

            top = BoxLayout(orientation="vertical", size_hint=(1, 0.27), spacing=dp(4))
            self.header.size_hint = (1, 0.38)
            self.bars.size_hint = (1, 0.62)
            top.add_widget(self.header)
            top.add_widget(self.bars)

            self.sticks.size_hint = (1, 0.47)

            bottom = BoxLayout(orientation="horizontal", size_hint=(1, 0.26),
                               spacing=dp(14))
            self.state_lbl.size_hint = (0.28, 1)
            self.btns.orientation = "horizontal"
            self.btns.size_hint = (0.72, 1)
            self.btns.padding = [dp(10), dp(4)]
            self.btns.spacing = dp(40)
            self.arm_btn.oval = True
            self.stop_btn.oval = True
            bottom.add_widget(self.state_lbl)
            bottom.add_widget(self.btns)

            self.root.add_widget(top)
            self.root.add_widget(self.sticks)
            self.root.add_widget(bottom)
        else:
            self.root.orientation = "vertical"
            self.root.padding = dp(12)
            self.root.spacing = dp(10)
            self.header.size_hint = (1, 0.08)
            self.bars.size_hint = (1, 0.14)
            self.sticks.size_hint = (1, 0.56)
            self.state_lbl.size_hint = (1, 0.06)
            self.btns.size_hint = (1, 0.18)
            self.btns.orientation = "horizontal"
            self.btns.padding = [dp(20), dp(6)]
            self.btns.spacing = dp(20)
            self.arm_btn.oval = False
            self.stop_btn.oval = False
            for w in (self.header, self.bars, self.sticks, self.state_lbl, self.btns):
                self.root.add_widget(w)

        self.arm_btn._upd()
        self.stop_btn._upd()

    def on_stop(self):
        if accelerometer is not None and self.tilt_ok:
            try:
                accelerometer.disable()
            except Exception:
                pass

    # ---- حالت کنترل ----
    def _apply_mode(self):
        tilt = self.cfg["tilt"] and self.tilt_ok
        self.steer_lbl.text = "TILT" if tilt else "STEER"
        self.left.enabled = self.armed
        self.right.enabled = self.armed and not tilt
        self.right.spring = True

    def read_raw_tilt(self):
        if not self.tilt_ok:
            return None
        try:
            vals = accelerometer.acceleration
        except Exception:
            return None
        if not vals:
            return None
        ax, ay, az = (list(vals) + [None, None, None])[:3]
        return ay if Window.width >= Window.height else ax

    def update_tilt(self):
        raw = self.read_raw_tilt()
        if raw is None:
            return
        g = (raw - self.tilt_zero) / 9.81
        max_s = math.sin(math.radians(self.cfg["tilt_deg"]))
        target = max(-1.0, min(1.0, g / max_s))
        if abs(target) < 0.05:
            target = 0.0
        self.tilt_nx = 0.7 * self.tilt_nx + 0.3 * target

    def steer_value(self):
        if self.cfg["tilt"] and self.tilt_ok:
            return self.tilt_nx
        return self.right.nx

    # ---- بوق ----
    def _load_sound(self, name, f1, f2):
        try:
            os.makedirs(self.user_data_dir, exist_ok=True)
            path = os.path.join(self.user_data_dir, name)
            if not os.path.exists(path):
                make_tone_file(path, f1, f2)
            return SoundLoader.load(path)
        except Exception:
            return None

    def _play(self, snd):
        if snd:
            snd.stop()
            snd.play()

    # ---- ARM / STOP ----
    def arm(self, *_):
        if self.armed:
            return
        if self.left.ny > -0.9:
            self.state_lbl.text = "گاز رو پایین بذار"
            self.state_lbl.color = ORANGE
            return
        self.armed = True
        if self.cfg["tilt"] and self.tilt_ok:
            self.tilt_zero = self.read_raw_tilt() or 0.0
            self.tilt_nx = 0.0
        self._apply_mode()
        self.state_lbl.text = "ACTIVE"
        self.state_lbl.color = GREEN
        self.arm_btn.bgc = (0.1, 0.5, 0.3, 1)
        self.arm_btn._upd()
        self._play(self.snd_active)

    def stop_all(self, *_):
        self.armed = False
        self.left.ny = -1
        self.right.nx = 0
        self.right.ny = 0
        self.tilt_nx = 0.0
        self.bar1.value = 0
        self.bar2.value = 0
        self.lbl1.text = "M1 0%"
        self.lbl2.text = "M2 0%"
        self.thr_lbl.text = "THR 0%"
        self._apply_mode()
        self.state_lbl.text = "STOP"
        self.state_lbl.color = RED
        self.arm_btn.bgc = GREEN
        self.arm_btn._upd()
        self._play(self.snd_stop)
        self.req_t0 = time.time()
        UrlRequest(f"http://{self.cfg['ip']}/STOP", timeout=1,
                   on_success=self._ok, on_failure=self._fail, on_error=self._fail)

    # ---- محاسبه و ارسال ----
    def compute(self):
        if not self.armed:
            return 0, 0, 0
        thr = (self.left.ny + 1) / 2 * self.cfg["max_thr"]
        diff = self.steer_value() * self.cfg["steer"]
        if self.cfg["invert"]:
            diff = -diff
        if thr < 1:
            return 0, 0, 0
        m1 = clamp(thr + diff + self.cfg["trim1"])
        m2 = clamp(thr - diff + self.cfg["trim2"])
        return int(thr), m1, m2

    def tick(self, *_):
        raw = self.read_raw_tilt()
        if self.cfg["tilt"] and self.tilt_ok and self.armed:
            self.update_tilt()
            self.right.nx = self.tilt_nx

        thr, m1, m2 = self.compute()

        q = int(sum(self.link_hist) * 100 / len(self.link_hist)) if self.link_hist else 0
        self.thr_lbl.text = f"THR {thr}%\nLINK {q}%  {self.ping_ms:.0f}ms"

        self.lbl1.text = f"M1 {m1}%"
        self.lbl2.text = f"M2 {m2}%"
        self.bar1.value = m1
        self.bar2.value = m2

        if self.armed:
            steer = self.steer_value()
            raw_txt = "-" if raw is None else f"{raw:.2f}"
            self.state_lbl.text = (f"THR {thr} | STEER {steer:+.2f} | "
                                   f"ACC {raw_txt} | M1 {m1} M2 {m2}")

        if self._busy:
            return
        self._busy = True
        self.req_t0 = time.time()
        UrlRequest(f"http://{self.cfg['ip']}/CTRL?a={m1}&b={m2}", timeout=1,
                   on_success=self._ok, on_failure=self._fail, on_error=self._fail)

    def _ok(self, *_):
        self._busy = False
        self.dot.color = GREEN
        self.link_hist.append(1)
        self.ping_ms = (time.time() - self.req_t0) * 1000

    def _fail(self, *_):
        self._busy = False
        self.dot.color = RED
        self.link_hist.append(0)

    # ---- تنظیمات ----
    def open_settings(self, *_):
        box = BoxLayout(orientation="vertical", padding=dp(12), spacing=dp(8),
                        size_hint_y=None)
        box.bind(minimum_height=box.setter("height"))

        box.add_widget(Label(text="ESP IP (AP default: 192.168.4.1)",
                             font_size=dp(14), color=P["dim"],
                             size_hint=(1, None), height=dp(28)))
        ip_in = TextInput(text=self.cfg["ip"], multiline=False,
                          size_hint=(1, None), height=dp(44))
        box.add_widget(ip_in)

        sliders = {}

        def add_row(key, text, lo, hi):
            row = BoxLayout(size_hint=(1, None), height=dp(44), spacing=dp(8))
            val = Label(text=str(self.cfg[key]), size_hint=(0.18, 1), color=P["text"])
            s = Slider(min=lo, max=hi, value=self.cfg[key], step=1)
            s.bind(value=lambda inst, v, vl=val: setattr(vl, "text", str(int(v))))
            row.add_widget(Label(text=text, size_hint=(0.34, 1), color=P["text"]))
            row.add_widget(s)
            row.add_widget(val)
            box.add_widget(row)
            sliders[key] = s

        add_row("steer", "Steer range", 0, 80)
        add_row("max_thr", "Max throttle", 10, 100)
        add_row("trim1", "Trim M1", -15, 15)
        add_row("trim2", "Trim M2", -15, 15)
        add_row("tilt_deg", "Tilt angle", 10, 45)

        inv_row = BoxLayout(size_hint=(1, None), height=dp(44))
        inv = CheckBox(active=self.cfg["invert"], size_hint=(None, 1), width=dp(44))
        inv_row.add_widget(Label(text="Invert steer", color=P["text"]))
        inv_row.add_widget(inv)
        box.add_widget(inv_row)

        tilt_row = BoxLayout(size_hint=(1, None), height=dp(44))
        tilt_cb = CheckBox(active=self.cfg["tilt"], size_hint=(None, 1), width=dp(44))
        tilt_row.add_widget(Label(text="Tilt steering (گوشی)", color=P["text"]))
        tilt_row.add_widget(tilt_cb)
        box.add_widget(tilt_row)

        # انتخاب تم: AUTO -> DAY -> NIGHT
        theme_order = ["auto", "day", "night"]
        theme_state = {"v": self.cfg["theme"]}
        theme_btn = Button(text=f"Theme: {theme_state['v'].upper()}", bold=True,
                           size_hint=(1, None), height=dp(44),
                           background_normal="", background_color=P["panel"],
                           color=P["accent"])

        def cycle_theme(*_):
            i = theme_order.index(theme_state["v"])
            theme_state["v"] = theme_order[(i + 1) % len(theme_order)]
            theme_btn.text = f"Theme: {theme_state['v'].upper()}"
            self.apply_theme(theme_state["v"])
            theme_btn.background_color = P["panel"]
            theme_btn.color = P["accent"]

        theme_btn.bind(on_press=cycle_theme)
        box.add_widget(theme_btn)

        if not self.tilt_ok:
            box.add_widget(Label(text="شتاب‌سنج در این دستگاه در دسترس نیست",
                                 font_size=dp(13), color=ORANGE,
                                 size_hint=(1, None), height=dp(24)))

        save = Button(text="SAVE", bold=True, size_hint=(1, None), height=dp(50),
                      background_normal="", background_color=GREEN,
                      color=(0.05, 0.05, 0.08, 1))
        box.add_widget(save)

        scroll = ScrollView(size_hint=(1, 1))
        scroll.add_widget(box)
        pop = Popup(title="Settings", title_color=P["accent"],
                    background_color=P["panel"], content=scroll,
                    size_hint=(0.92, 0.85))

        def save_cfg(*_):
            self.cfg["ip"] = ip_in.text.strip() or "192.168.4.1"
            for k, s in sliders.items():
                self.cfg[k] = int(s.value)
            self.cfg["invert"] = inv.active
            self.cfg["tilt"] = tilt_cb.active and self.tilt_ok
            self.cfg["theme"] = theme_state["v"]
            self._apply_mode()
            self.apply_theme(self.cfg["theme"])
            pop.dismiss()

        save.bind(on_press=save_cfg)
        pop.open()


if __name__ == "__main__":
    DroneApp().run()
