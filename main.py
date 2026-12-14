# -*- coding: utf-8 -*-
"""Alameeere Scores - Arabic Android client for YSSCORES (glass UI)."""
import json
import re
import webbrowser
from pathlib import Path
from threading import Thread

from kivy.animation import Animation
from kivy.app import App
from kivy.clock import Clock
from kivy.core.text import LabelBase
from kivy.graphics.texture import Texture
from kivy.lang import Builder
from kivy.metrics import dp
from kivy.properties import (BooleanProperty, ListProperty, NumericProperty,
                             ObjectProperty, StringProperty)
from kivy.uix.behaviors import ButtonBehavior
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.floatlayout import FloatLayout
from kivy.uix.label import Label
from kivy.uix.modalview import ModalView
from kivy.uix.relativelayout import RelativeLayout
from kivy.utils import platform

from artext import ar

HERE = Path(__file__).resolve().parent
FONTS = HERE / "assets" / "fonts"
# Replace Kivy's default font (no Arabic glyphs) for every widget at once.
LabelBase.register(name="Roboto",
                   fn_regular=str(FONTS / "Tajawal-Regular.ttf"),
                   fn_bold=str(FONTS / "Tajawal-Bold.ttf"))

REPO = "m7372/scires"
_DIAC = re.compile(r"[\u064B-\u0652\u0640]")


def norm(s) -> str:
    """Loose Arabic matching: ignore diacritics, hamza forms, taa marbuta."""
    s = _DIAC.sub("", str(s or "")).lower().strip()
    return s.translate(str.maketrans("أإآٱىة", "اااايه"))


def newer(a: str, b: str) -> bool:
    """True when version a is newer than version b (unknown b counts as older)."""
    def parts(v):
        return [int(x) for x in re.findall(r"\d+", v)]
    pb = parts(b)
    return not pb or parts(a) > pb


def app_version() -> str:
    try:
        return (HERE / "version.txt").read_text(encoding="utf-8").strip()
    except Exception:
        return "dev"


def gradient(colors, horizontal=True):
    """Small RGBA gradient texture, stretched by the GPU."""
    n = len(colors)
    buf = bytes(int(max(0, min(1, v)) * 255) for c in colors for v in c)
    size = (n, 1) if horizontal else (1, n)
    tex = Texture.create(size=size, colorfmt="rgba")
    tex.blit_buffer(buf, colorfmt="rgba", bufferfmt="ubyte")
    tex.mag_filter = tex.min_filter = "linear"
    tex.wrap = "clamp_to_edge"
    return tex


# ---------------------------------------------------------------- widgets
class ArLabel(Label):
    """Label that shapes Arabic and wraps it for its own width."""
    raw = StringProperty("")
    lines = NumericProperty(0)
    auto_height = BooleanProperty(False)

    def __init__(self, **kw):
        super().__init__(**kw)
        self.bind(raw=self._refresh, width=self._refresh, font_size=self._refresh, lines=self._refresh)
        Clock.schedule_once(self._refresh, 0)

    def _refresh(self, *_):
        usable = max(self.width, dp(40))
        chars = max(8, int(usable / (self.font_size * 0.48)))
        self.text = ar(self.raw, chars, self.lines)
        self.text_size = (usable, None if self.auto_height else self.height)
        if self.auto_height:
            self.texture_update()
            self.height = self.texture_size[1]


class Tap(ButtonBehavior, RelativeLayout):
    pass


class Chip(ButtonBehavior, Label):
    key = StringProperty("")
    active = BooleanProperty(False)


class IconButton(ButtonBehavior, RelativeLayout):
    icon = StringProperty("refresh")
    spin = NumericProperty(0)


class BaseCard(ButtonBehavior, RelativeLayout):
    index = NumericProperty(-1)
    tag = StringProperty("")

    def on_release(self):
        if self.index >= 0:
            App.get_running_app().root.select_index(self.index)


class MatchCard(BaseCard):
    team1 = StringProperty("")
    team2 = StringProperty("")
    mid = StringProperty("")
    status = StringProperty("upcoming")


class TextCard(BaseCard):
    title = StringProperty("")
    sub = StringProperty("")
    meta = StringProperty("")
    play = BooleanProperty(False)


class SheetButton(ButtonBehavior, Label):
    gold = BooleanProperty(True)


class MessageCard(BaseCard):
    message = StringProperty("")


KV = r'''
#:import ar artext.ar
#:import dp kivy.metrics.dp

<Glass@Widget>:
    radius: dp(18)
    glass_alpha: .07
    canvas.before:
        Color:
            rgba: 1, 1, 1, self.glass_alpha
        RoundedRectangle:
            pos: self.pos
            size: self.size
            radius: [self.radius]
        Color:
            rgba: 1, 1, 1, .05
        RoundedRectangle:
            pos: self.x, self.y + self.height * .55
            size: self.width, self.height * .45
            radius: [self.radius, self.radius, 0, 0]
        Color:
            rgba: 1, 1, 1, .16
        Line:
            rounded_rectangle: self.x, self.y, self.width, self.height, self.radius
            width: dp(.8)

<ArLabel>:
    halign: 'right'
    valign: 'middle'
    color: 1, 1, 1, .95

<Chip>:
    size_hint: None, None
    height: dp(40)
    width: self.texture_size[0] + dp(34)
    font_size: '15sp'
    bold: True
    color: (.10, .07, .02, 1) if self.active else (1, 1, 1, .82)
    canvas.before:
        Color:
            rgba: (1, .78, .30, .28) if self.active else (0, 0, 0, 0)
        RoundedRectangle:
            pos: self.x - dp(3), self.y - dp(3)
            size: self.width + dp(6), self.height + dp(6)
            radius: [dp(23)]
        Color:
            rgba: (1, 1, 1, 1) if self.active else (1, 1, 1, .07)
        RoundedRectangle:
            pos: self.pos
            size: self.size
            radius: [dp(20)]
            texture: app.gold_tex if self.active else None
        Color:
            rgba: (1, 1, 1, .45) if self.active else (1, 1, 1, .16)
        Line:
            rounded_rectangle: self.x, self.y, self.width, self.height, dp(20)
            width: dp(.8)

<IconButton>:
    size_hint: None, None
    size: dp(44), dp(44)
    canvas.before:
        Color:
            rgba: 1, 1, 1, .09 if self.state == 'normal' else .2
        Ellipse:
            pos: 0, 0
            size: self.size
        Color:
            rgba: 1, 1, 1, .2
        Line:
            circle: self.width / 2, self.height / 2, self.width / 2 - dp(.5)
            width: dp(.8)
        Color:
            rgba: .98, .80, .38, 1
        PushMatrix
        Rotate:
            angle: -self.spin
            origin: self.width / 2, self.height / 2
        Line:
            circle: (self.width / 2, self.height / 2, dp(9), 40, 330) if self.icon == 'refresh' else (0, 0, 0)
            width: dp(1.6) if self.icon == 'refresh' else 0.01
        Triangle:
            points: ([self.width / 2 + dp(2), self.height / 2 + dp(13), self.width / 2 + dp(2), self.height / 2 + dp(5), self.width / 2 + dp(8), self.height / 2 + dp(9)] if self.icon == 'refresh' else [0, 0, 0, 0, 0, 0])
        PopMatrix
        Line:
            points: ([self.width / 2, self.height / 2 + dp(10), self.width / 2, self.height / 2 - dp(5)] if self.icon == 'update' else [0, 0, 0, 0])
            width: dp(1.6) if self.icon == 'update' else 0.01
        Line:
            points: ([self.width / 2 - dp(6), self.height / 2 + dp(1), self.width / 2, self.height / 2 - dp(5), self.width / 2 + dp(6), self.height / 2 + dp(1)] if self.icon == 'update' else [0, 0, 0, 0])
            width: dp(1.6) if self.icon == 'update' else 0.01
        Line:
            points: ([self.width / 2 - dp(9), self.height / 2 - dp(11), self.width / 2 + dp(9), self.height / 2 - dp(11)] if self.icon == 'update' else [0, 0, 0, 0])
            width: dp(1.6) if self.icon == 'update' else 0.01

<BaseCard>:
    canvas.before:
        Color:
            rgba: 1, 1, 1, .07 if self.state == 'normal' else .14
        RoundedRectangle:
            pos: dp(2), dp(5)
            size: self.width - dp(4), self.height - dp(10)
            radius: [dp(18)]
        Color:
            rgba: 1, 1, 1, .045
        RoundedRectangle:
            pos: dp(2), self.height * .5
            size: self.width - dp(4), self.height * .5 - dp(5)
            radius: [dp(18), dp(18), 0, 0]
        Color:
            rgba: 1, 1, 1, .14
        Line:
            rounded_rectangle: dp(2), dp(5), self.width - dp(4), self.height - dp(10), dp(18)
            width: dp(.8)
        Color:
            rgba: 1, .80, .35, .55
        RoundedRectangle:
            pos: self.width - dp(5), self.height * .3
            size: dp(3), self.height * .4
            radius: [dp(2)]

<MatchCard>:
    BoxLayout:
        padding: dp(16), dp(12)
        spacing: dp(8)
        ArLabel:
            raw: root.team2
            lines: 2
            halign: 'center'
            bold: True
            font_size: '15sp'
        BoxLayout:
            orientation: 'vertical'
            size_hint_x: None
            width: dp(96)
            padding: dp(4), dp(6)
            spacing: dp(4)
            Label:
                text: ar(root.mid)
                bold: True
                font_size: '17sp'
                color: (1, .88, .55, 1)
                canvas.before:
                    Color:
                        rgba: (1, .25, .3, .22) if root.status in ('first_half', 'second_half') else (1, .80, .35, .14)
                    RoundedRectangle:
                        pos: self.pos
                        size: self.size
                        radius: [dp(12)]
                    Color:
                        rgba: (1, .35, .4, .6) if root.status in ('first_half', 'second_half') else (1, .80, .35, .35)
                    Line:
                        rounded_rectangle: self.x, self.y, self.width, self.height, dp(12)
                        width: dp(.8)
            Label:
                text: ar({'first_half': '● مباشر', 'second_half': '● مباشر', 'finished': 'انتهت'}.get(root.status, 'قادمة'))
                font_size: '12sp'
                color: (1, .4, .45, 1) if root.status in ('first_half', 'second_half') else (1, 1, 1, .55)
                size_hint_y: None
                height: dp(18)
        ArLabel:
            raw: root.team1
            lines: 2
            halign: 'center'
            bold: True
            font_size: '15sp'
    Label:
        text: ar(root.tag)
        font_size: '11sp'
        color: 1, .82, .4, .9
        size_hint: None, None
        size: self.texture_size[0] + dp(14), dp(18) if root.tag else 0
        opacity: 1 if root.tag else 0
        pos: dp(12), self.parent.height - dp(24) if self.parent else 0

<TextCard>:
    BoxLayout:
        padding: dp(18), dp(14), dp(18), dp(14)
        spacing: dp(12)
        RelativeLayout:
            size_hint_x: None
            width: dp(44) if root.play else 0
            opacity: 1 if root.play else 0
            canvas.before:
                Color:
                    rgba: 1, 1, 1, 1
                Ellipse:
                    pos: 0, self.height / 2 - dp(22)
                    size: dp(44), dp(44)
                    texture: app.gold_tex
                Color:
                    rgba: .1, .07, .02, 1
                Triangle:
                    points: [dp(17), self.height / 2 - dp(9), dp(17), self.height / 2 + dp(9), dp(31), self.height / 2]
        BoxLayout:
            orientation: 'vertical'
            spacing: dp(4)
            ArLabel:
                raw: root.title
                lines: 2
                bold: True
                font_size: '15sp'
                valign: 'top' if root.sub else 'middle'
            ArLabel:
                raw: root.sub
                lines: 2
                font_size: '13sp'
                color: 1, 1, 1, .6
                size_hint_y: 1 if root.sub else None
                height: 0
                opacity: 1 if root.sub else 0
                valign: 'top'
            BoxLayout:
                size_hint_y: None
                height: dp(18) if (root.meta or root.tag) else 0
                opacity: 1 if (root.meta or root.tag) else 0
                Label:
                    text: ar(root.tag)
                    font_size: '11sp'
                    color: 1, .82, .4, .9
                    halign: 'left'
                    text_size: self.size
                Label:
                    text: root.meta
                    font_size: '12sp'
                    color: 1, .82, .4, .85
                    halign: 'right'
                    text_size: self.size

<MessageCard>:
    ArLabel:
        raw: root.message
        halign: 'center'
        color: 1, 1, 1, .7
        font_size: '15sp'

<Root>:
    canvas.before:
        Color:
            rgba: 1, 1, 1, 1
        Rectangle:
            pos: self.pos
            size: self.size
            source: app.bg_source
    BoxLayout:
        orientation: 'vertical'
        padding: dp(12), dp(10), dp(12), dp(6)
        spacing: dp(10)

        # ---------- header ----------
        RelativeLayout:
            id: header
            size_hint_y: None
            height: dp(74)
            canvas.before:
                Color:
                    rgba: 1, 1, 1, .08
                RoundedRectangle:
                    pos: 0, 0
                    size: self.size
                    radius: [dp(22)]
                Color:
                    rgba: 1, 1, 1, .05
                RoundedRectangle:
                    pos: 0, self.height * .5
                    size: self.width, self.height * .5
                    radius: [dp(22), dp(22), 0, 0]
                StencilPush
                RoundedRectangle:
                    pos: 0, 0
                    size: self.size
                    radius: [dp(22)]
                StencilUse
                Color:
                    rgba: 1, 1, 1, 1
                Rectangle:
                    pos: root.sheen_x * (self.width + dp(240)) - dp(240), 0
                    size: dp(160), self.height
                    texture: app.sheen_tex
                StencilUnUse
                RoundedRectangle:
                    pos: 0, 0
                    size: self.size
                    radius: [dp(22)]
                StencilPop
                Color:
                    rgba: 1, .85, .45, .35
                Line:
                    rounded_rectangle: 0, 0, self.width, self.height, dp(22)
                    width: dp(.9)
            IconButton:
                id: refresh_btn
                icon: 'refresh'
                pos: dp(12), (self.parent.height - self.height) / 2
                on_release: root.refresh_data()
            IconButton:
                icon: 'update'
                pos: dp(64), (self.parent.height - self.height) / 2
                on_release: root.check_app_update()
            BoxLayout:
                orientation: 'vertical'
                padding: 0, dp(12), dp(18), dp(10)
                pos_hint: {'right': 1}
                size_hint_x: None
                width: self.parent.width - dp(120)
                Label:
                    text: '[b]ALAMEEERE [color=f5c96a]SCORES[/color][/b]'
                    markup: True
                    font_size: '21sp'
                    halign: 'right'
                    valign: 'middle'
                    text_size: self.size
                Label:
                    text: ar(root.status_text)
                    font_size: '12sp'
                    color: 1, 1, 1, .62
                    halign: 'right'
                    valign: 'middle'
                    text_size: self.size
                    shorten: True
                    size_hint_y: None
                    height: dp(18)

        # ---------- section chips (RTL: first chip on the right) ----------
        ScrollView:
            id: chips_scroll
            size_hint_y: None
            height: dp(48)
            do_scroll_y: False
            bar_width: 0
            scroll_x: 1
            BoxLayout:
                id: chips
                size_hint_x: None
                width: max(self.minimum_width, chips_scroll.width)
                spacing: dp(8)
                padding: dp(2), dp(4)

        # ---------- search ----------
        RelativeLayout:
            size_hint_y: None
            height: dp(50)
            Widget:
                canvas.before:
                    Color:
                        rgba: 1, 1, 1, (.12 if root.search_focus else .08)
                    RoundedRectangle:
                        pos: self.pos
                        size: self.size
                        radius: [dp(25)]
                    Color:
                        rgba: (1, .82, .4, .7) if root.search_focus else (1, 1, 1, .16)
                    Line:
                        rounded_rectangle: self.x, self.y, self.width, self.height, dp(25)
                        width: dp(.9)
                    Color:
                        rgba: 1, .82, .4, .9
                    Line:
                        circle: self.right - dp(28), self.center_y + dp(2), dp(7)
                        width: dp(1.5)
                    Line:
                        points: self.right - dp(33), self.center_y - dp(3), self.right - dp(38), self.center_y - dp(8)
                        width: dp(1.5)
            TextInput:
                id: search
                multiline: False
                opacity: 0
                on_focus: root.search_focus = self.focus
                background_normal: ''
                background_active: ''
                background_color: 0, 0, 0, 0
                foreground_color: 0, 0, 0, 0
                cursor_color: 0, 0, 0, 0
                selection_color: 0, 0, 0, 0
                font_size: '15sp'
                padding: dp(46), dp(14)
                on_text: root.on_search_text(self.text)
            Label:
                text: ar(search.text) + ('|' if search.focus else '') if search.text or search.focus else ar('ابحث عن فريق، خبر، لاعب...')
                color: (1, 1, 1, .95) if search.text else (1, 1, 1, .45)
                font_size: '15sp'
                halign: 'right'
                valign: 'middle'
                shorten: True
                text_size: self.width - dp(64), self.height
                pos: -dp(48) + dp(12), 0
            Label:
                text: '×'
                font_size: '24sp'
                color: 1, 1, 1, .7
                size_hint: None, None
                size: dp(36), dp(36)
                pos: dp(10), (self.parent.height - self.height) / 2
                opacity: 1 if search.text else 0
            Button:
                size_hint: None, None
                size: dp(44), dp(44) if search.text else 0
                pos: dp(6), dp(3)
                background_color: 0, 0, 0, 0
                on_release: search.text = ''; search.focus = False

        # ---------- title ----------
        BoxLayout:
            size_hint_y: None
            height: dp(26)
            padding: dp(6), 0
            Label:
                text: str(root.count)
                font_size: '13sp'
                bold: True
                color: .10, .07, .02, 1
                size_hint_x: None
                width: max(dp(32), self.texture_size[0] + dp(16))
                canvas.before:
                    Color:
                        rgba: 1, 1, 1, 1
                    RoundedRectangle:
                        pos: self.pos
                        size: self.size
                        radius: [dp(13)]
                        texture: app.gold_tex
            Label:
                text: ar(root.title_text)
                bold: True
                font_size: '18sp'
                color: 1, 1, 1, .95
                halign: 'right'
                valign: 'middle'
                text_size: self.size

        # ---------- list ----------
        RecycleView:
            id: rv
            bar_width: dp(3)
            bar_color: 1, .8, .35, .6
            bar_inactive_color: 1, 1, 1, .1
            scroll_type: ['bars', 'content']
            effect_cls: 'ScrollEffect'
            viewclass: 'TextCard'
            RecycleBoxLayout:
                key_viewclass: 'viewclass'
                key_size: 'size'
                default_size: None, dp(96)
                default_size_hint: 1, None
                size_hint_y: None
                height: self.minimum_height
                orientation: 'vertical'
                padding: 0, 0, 0, dp(12)

<Sheet>:
    background: ''
    background_color: 0, 0, 0, .55
    overlay_color: 0, 0, 0, 0
    size_hint: .94, .86
    BoxLayout:
        orientation: 'vertical'
        padding: dp(18), dp(16)
        spacing: dp(12)
        canvas.before:
            Color:
                rgba: .07, .07, .10, .97
            RoundedRectangle:
                pos: self.pos
                size: self.size
                radius: [dp(24)]
            Color:
                rgba: 1, .82, .4, .35
            Line:
                rounded_rectangle: self.x, self.y, self.width, self.height, dp(24)
                width: dp(.9)
        ArLabel:
            raw: root.title
            lines: 3
            bold: True
            font_size: '18sp'
            color: 1, .86, .5, 1
            size_hint_y: None
            height: dp(70)
        Widget:
            size_hint_y: None
            height: dp(1)
            canvas:
                Color:
                    rgba: 1, 1, 1, .12
                Rectangle:
                    pos: self.pos
                    size: self.size
        ScrollView:
            do_scroll_x: False
            bar_width: dp(3)
            BoxLayout:
                id: body
                orientation: 'vertical'
                size_hint_y: None
                height: self.minimum_height
                spacing: dp(10)
        BoxLayout:
            id: actions
            size_hint_y: None
            height: dp(48)
            spacing: dp(10)

<SheetButton>:
    gold: True
    bold: True
    font_size: '15sp'
    color: (.10, .07, .02, 1) if self.gold else (1, 1, 1, .9)
    canvas.before:
        Color:
            rgba: (1, 1, 1, 1 if self.state == 'normal' else .8) if self.gold else (1, 1, 1, .1)
        RoundedRectangle:
            pos: self.pos
            size: self.size
            radius: [dp(16)]
            texture: app.gold_tex if self.gold else None
        Color:
            rgba: 1, 1, 1, .25
        Line:
            rounded_rectangle: self.x, self.y, self.width, self.height, dp(16)
            width: dp(.8)
'''

SECTIONS = [
    ('matches', 'المباريات'),
    ('news', 'الأخبار'),
    ('videos', 'الفيديو'),
    ('transfers', 'الانتقالات'),
    ('rankings', 'البطولات'),
]
TITLES = dict(SECTIONS)
MAX_ITEMS = 150


class Sheet(ModalView):
    title = StringProperty("")

    def add_text(self, text, **kw):
        lbl = ArLabel(raw=text, auto_height=True, size_hint_y=None, font_size=kw.get('font_size', '15sp'),
                      color=kw.get('color', (1, 1, 1, .9)), line_height=1.3, valign='top')
        self.ids.body.add_widget(lbl)

    def add_action(self, text, callback=None, gold=True):
        b = SheetButton(text=ar(text), gold=gold)
        b.bind(on_release=lambda *_: (self.dismiss(), callback and callback()))
        self.ids.actions.add_widget(b)


class Root(FloatLayout):
    status_text = StringProperty('جارٍ التجهيز...')
    title_text = StringProperty('')
    count = NumericProperty(0)
    sheen_x = NumericProperty(0)
    search_focus = BooleanProperty(False)

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.data = {key: [] for key, _ in SECTIONS}
        self.section = 'matches'
        self.query = ''
        self.visible = []
        self.loading = False
        self._search_ev = None
        self.cache_file = Path(App.get_running_app().user_data_dir) / 'cache.json'
        Clock.schedule_once(self._setup, 0)

    def _setup(self, *_):
        self.chip_widgets = {}
        for key, label in reversed(SECTIONS):  # RTL
            chip = Chip(text=ar(label), key=key, active=(key == self.section))
            chip.bind(on_release=lambda c: self.show_section(c.key))
            self.ids.chips.add_widget(chip)
            self.chip_widgets[key] = chip
        Clock.schedule_once(lambda *_: setattr(self.ids.chips_scroll, 'scroll_x', 1), .05)
        anim = Animation(sheen_x=1, duration=2.6, t='in_out_sine') + Animation(duration=2.4)
        anim += Animation(sheen_x=0, duration=0)
        anim.repeat = True
        anim.start(self)
        self._load_cache()
        Clock.schedule_once(lambda *_: self.refresh_data(), .15)
        Clock.schedule_once(lambda *_: self.check_app_update(quiet=True), 4)

    # ---------- helpers ----------
    def ui(self, fn, *args):
        Clock.schedule_once(lambda *_: fn(*args), 0)

    def set_status(self, value):
        self.status_text = value

    def run_bg(self, fn):
        Thread(target=fn, daemon=True).start()

    # ---------- data ----------
    def _load_cache(self):
        try:
            cached = json.loads(self.cache_file.read_text(encoding='utf-8'))
            for key in self.data:
                if isinstance(cached.get(key), list):
                    self.data[key] = cached[key]
        except Exception:
            pass
        self._render()

    def _save_cache(self):
        try:
            self.cache_file.parent.mkdir(parents=True, exist_ok=True)
            self.cache_file.write_text(json.dumps(self.data, ensure_ascii=False), encoding='utf-8')
        except Exception:
            pass

    def refresh_data(self):
        if self.loading:
            return
        self.loading = True
        self.set_status('جارٍ تحديث البيانات...')
        btn = self.ids.refresh_btn
        self._spin = Animation(spin=360, duration=.9)
        self._spin.repeat = True
        btn.spin = 0
        self._spin.start(btn)
        if not any(self.data.values()):
            self._render()
        self.run_bg(self._load_data)

    def _stop_spin(self):
        Animation.cancel_all(self.ids.refresh_btn)
        self.ids.refresh_btn.spin = 0

    def _load_data(self):
        try:
            from core import get_feed_data
            result = get_feed_data()
            fresh = {k: result.get(k) if isinstance(result.get(k), list) else [] for k in self.data}
            self.ui(self._after_refresh, fresh)
        except Exception as exc:
            self.ui(self._refresh_failed, f'{type(exc).__name__}: {exc}'[:90])

    def _after_refresh(self, fresh):
        self.loading = False
        self._stop_spin()
        self.data = fresh
        live = sum(1 for m in fresh.get('matches', []) if m.get('status') in ('first_half', 'second_half'))
        self.set_status(f'محدّث الآن' + (f'  •  {live} مباراة مباشرة' if live else ''))
        self._render()
        self.run_bg(self._save_cache)

    def _refresh_failed(self, why=''):
        self.loading = False
        self._stop_spin()
        if any(self.data.values()):
            self.set_status('تعذر التحديث - تعرض آخر بيانات محفوظة')
        else:
            self.set_status('تعذر الاتصال بالمصدر')
        self._last_error = why
        self._render()

    # ---------- list ----------
    def show_section(self, section):
        self.section = section
        for key, chip in self.chip_widgets.items():
            chip.active = key == section
        if self.ids.search.text:
            self.ids.search.text = ''
        else:
            self._render()

    def on_search_text(self, text):
        if self._search_ev:
            self._search_ev.cancel()
        self._search_ev = Clock.schedule_once(lambda *_: self._apply_search(text), .25)

    def _apply_search(self, text):
        self.query = norm(text)
        self._render()

    def _render(self):
        if self.query:
            words = self.query.split()
            entries = [(sec, x) for sec, _ in SECTIONS for x in self.data.get(sec, [])
                       if all(w in norm(' '.join(str(v) for k, v in x.items() if k != 'url')) for w in words)]
            self.title_text = 'نتائج البحث'
        else:
            entries = [(self.section, x) for x in self.data.get(self.section, [])]
            self.title_text = TITLES[self.section]
        self.visible = entries[:MAX_ITEMS]
        self.count = len(entries)
        if not self.visible:
            if self.query:
                msg = 'لا توجد نتائج مطابقة.'
            elif self.loading:
                msg = 'جارٍ تحميل البيانات...'
            elif getattr(self, '_last_error', ''):
                msg = 'تعذر الاتصال بالمصدر. تحقق من الإنترنت ثم اضغط زر التحديث.\n\n' + self._last_error
            else:
                msg = 'لا توجد بيانات حالياً. اضغط زر التحديث.'
            self.ids.rv.data = [{'viewclass': 'MessageCard', 'message': msg, 'size': (None, dp(160))}]
        else:
            tag = bool(self.query)
            self.ids.rv.data = [self._row(i, sec, it, tag) for i, (sec, it) in enumerate(self.visible)]
        self.ids.rv.scroll_y = 1

    def _row(self, i, sec, it, tag):
        t = TITLES[sec] if tag else ''
        if sec == 'matches':
            return {'viewclass': 'MatchCard', 'index': i, 'tag': t, 'size': (None, dp(104)),
                    'team1': it.get('team1', ''), 'team2': it.get('team2', ''),
                    'mid': it.get('center') or it.get('score') or 'VS',
                    'status': it.get('status', 'upcoming')}
        if sec == 'news':
            sub = it.get('summary', '')
            return {'viewclass': 'TextCard', 'index': i, 'tag': t, 'size': (None, dp(138 if sub else 96)),
                    'title': it.get('title', ''), 'sub': sub, 'meta': it.get('date', ''), 'play': False}
        if sec == 'videos':
            return {'viewclass': 'TextCard', 'index': i, 'tag': t, 'size': (None, dp(92)),
                    'title': it.get('title', ''), 'sub': '', 'meta': '', 'play': True}
        if sec == 'transfers':
            return {'viewclass': 'TextCard', 'index': i, 'tag': t, 'size': (None, dp(92)),
                    'title': it.get('title', ''), 'sub': '', 'meta': it.get('date', ''), 'play': False}
        return {'viewclass': 'TextCard', 'index': i, 'tag': t, 'size': (None, dp(74 if not tag else 90)),
                'title': it.get('name') or it.get('title', ''), 'sub': '', 'meta': '', 'play': False}

    def select_index(self, index):
        if not 0 <= index < len(self.visible):
            return
        section, item = self.visible[index]
        if section == 'matches':
            self._load_match(item)
        elif section == 'news':
            self._load_news(item)
        elif section == 'videos':
            self._play(item)
        elif item.get('url'):
            self._open_url(item['url'])

    # ---------- details ----------
    def _sheet(self, title, body, actions=()):
        s = Sheet(title=title)
        s.add_text(body)
        s.add_action('إغلاق', None, gold=not actions)  # RTL: main action ends up on the right
        for text, cb, gold in actions:
            s.add_action(text, cb, gold)
        s.open()
        return s

    def _load_news(self, item):
        self.set_status('جارٍ تحميل الخبر...')

        def work():
            try:
                from core import extract_article_content
                title, body = extract_article_content(item.get('url', ''))
                self.ui(self._sheet, title or item.get('title', 'الخبر'), body,
                        [('فتح في المتصفح', lambda: self._open_url(item.get('url', '')), True)])
                self.ui(self.set_status, '')
            except Exception:
                self.ui(self.set_status, 'تعذر تحميل الخبر')
        self.run_bg(work)

    def _load_match(self, item):
        self.set_status('جارٍ تحميل تفاصيل المباراة...')

        def work():
            try:
                from core import extract_match_details
                details = extract_match_details(item.get('url', ''))
                body = '\n'.join('•  ' + x for x in details.get('lines', [])[1:]) or 'لا توجد تفاصيل إضافية.'
                self.ui(self._sheet, details.get('title') or item.get('text', 'تفاصيل المباراة'), body,
                        [('صفحة المباراة', lambda: self._open_url(item.get('url', '')), True)])
                self.ui(self.set_status, '')
            except Exception:
                self.ui(self.set_status, 'تعذر تحميل تفاصيل المباراة')
        self.run_bg(work)

    def _play(self, item):
        self.set_status('جارٍ فتح الفيديو...')

        def work():
            try:
                from core import resolve_direct_video
                url, _ = resolve_direct_video(item.get('url', ''))
            except Exception:
                url = item.get('url', '')
            self.ui(self._open_url, url)
            self.ui(self.set_status, '')
        self.run_bg(work)

    def _open_url(self, url):
        if not url:
            return
        try:
            if platform == 'android':
                from jnius import autoclass
                Intent = autoclass('android.content.Intent')
                Uri = autoclass('android.net.Uri')
                PythonActivity = autoclass('org.kivy.android.PythonActivity')
                intent = Intent(Intent.ACTION_VIEW, Uri.parse(url))
                intent.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
                PythonActivity.mActivity.startActivity(intent)
            else:
                webbrowser.open(url)
        except Exception:
            self.set_status('تعذر فتح الرابط على هذا الجهاز')

    # ---------- app update ----------
    def check_app_update(self, quiet=False):
        """quiet=True: silent check at start, only speaks up when an update exists."""
        if getattr(self, '_updating', False):
            return
        if not quiet:
            self.set_status('جارٍ التحقق من وجود تحديث...')

        def say(msg):
            if not quiet:
                self.ui(self.set_status, msg)

        def work():
            try:
                from core import http_json
                from urllib.error import HTTPError
                try:
                    rel = http_json(f'https://api.github.com/repos/{REPO}/releases/latest',
                                    {'Accept': 'application/vnd.github+json',
                                     'User-Agent': 'Alameeere-Scores-Android'})
                except HTTPError as e:
                    if e.code == 404:
                        say('لا توجد تحديثات منشورة')
                        return
                    raise
                tag = (rel.get('tag_name') or '').lstrip('v')
                if tag and not newer(tag, app_version()):
                    say(f'أنت على آخر إصدار ({tag})')
                    return
                apk = next((a for a in rel.get('assets') or []
                            if str(a.get('name', '')).lower().endswith('.apk')), None)
                if not apk:
                    say('لا يوجد ملف تحديث في آخر إصدار')
                    return
                size = apk.get('size', 0) / 1e6
                self.ui(self._offer_update, tag or 'جديد', apk.get('browser_download_url'), size)
            except Exception:
                say('تعذر التحقق من التحديث')
        self.run_bg(work)

    def _offer_update(self, version, url, size):
        self.set_status('يوجد إصدار جديد')
        s = Sheet(title='تحديث جديد متوفر', size_hint=(.9, None), height=dp(320))
        s.add_text(f'الإصدار الحالي: {app_version()}\nالإصدار الجديد: {version}\nالحجم: {size:.1f} ميجا\n\n'
                   'ينزل التحديث داخل التطبيق ثم تفتح شاشة التثبيت تلقائياً.')
        s.add_action('لاحقاً', None, gold=False)
        s.add_action('تحديث الآن', lambda: self._download_update(url))
        s.open()

    def _android_download(self, url, filename, title, apk=False):
        from jnius import autoclass
        PythonActivity = autoclass('org.kivy.android.PythonActivity')
        Context = autoclass('android.content.Context')
        Uri = autoclass('android.net.Uri')
        Request = autoclass('android.app.DownloadManager$Request')
        Environment = autoclass('android.os.Environment')
        manager = PythonActivity.mActivity.getSystemService(Context.DOWNLOAD_SERVICE)
        req = Request(Uri.parse(url))
        req.setTitle(title)
        if apk:
            req.setMimeType('application/vnd.android.package-archive')
        req.setNotificationVisibility(Request.VISIBILITY_VISIBLE_NOTIFY_COMPLETED)
        req.setDestinationInExternalPublicDir(Environment.DIRECTORY_DOWNLOADS, filename)
        return manager.enqueue(req)

    def _download_update(self, url):
        if platform != 'android':
            self._open_url(url)
            return
        try:
            self._updating = True
            self._dl_id = self._android_download(url, f'AlameeereScores-{Clock.get_boottime():.0f}.apk',
                                                 'Alameeere Scores - تحديث', apk=True)
            self.set_status('جارٍ تنزيل التحديث...')
            Clock.schedule_interval(self._poll_update, 1.0)
        except Exception:
            self._updating = False
            self.set_status('سيتم فتح رابط التحديث في المتصفح')
            self._open_url(url)

    def _poll_update(self, *_):
        """When the download finishes, hand the APK to Android's installer."""
        try:
            from jnius import autoclass
            PythonActivity = autoclass('org.kivy.android.PythonActivity')
            Context = autoclass('android.content.Context')
            DM = autoclass('android.app.DownloadManager')
            Query = autoclass('android.app.DownloadManager$Query')
            manager = PythonActivity.mActivity.getSystemService(Context.DOWNLOAD_SERVICE)
            q = Query()
            q.setFilterById([self._dl_id])
            c = manager.query(q)
            if not c.moveToFirst():
                c.close()
                self._updating = False
                self.set_status('أُلغي تنزيل التحديث')
                return False
            status = c.getInt(c.getColumnIndex('status'))
            done = c.getLong(c.getColumnIndex('bytes_so_far'))
            total = c.getLong(c.getColumnIndex('total_size'))
            c.close()
            if status == DM.STATUS_SUCCESSFUL:
                self._pending_apk = manager.getUriForDownloadedFile(self._dl_id)
                self._install_pending()
                return False
            if status == DM.STATUS_FAILED:
                self._updating = False
                self.set_status('فشل تنزيل التحديث - أعد المحاولة')
                return False
            if total > 0:
                self.set_status(f'جارٍ تنزيل التحديث...  {int(done * 100 / total)}%')
        except Exception:
            self._updating = False
            self.set_status('افتح إشعار التنزيل لتثبيت التحديث')
            return False

    def _install_pending(self):
        """Open the system installer. Android 8+ first needs the user to allow
        this app to install apps; we open that setting and retry on return."""
        uri = getattr(self, '_pending_apk', None)
        if uri is None:
            return
        try:
            from jnius import autoclass
            PythonActivity = autoclass('org.kivy.android.PythonActivity')
            Intent = autoclass('android.content.Intent')
            Uri = autoclass('android.net.Uri')
            BuildVersion = autoclass('android.os.Build$VERSION')
            act = PythonActivity.mActivity
            if BuildVersion.SDK_INT >= 26 and not act.getPackageManager().canRequestPackageInstalls():
                Settings = autoclass('android.provider.Settings')
                perm = Intent(Settings.ACTION_MANAGE_UNKNOWN_APP_SOURCES,
                              Uri.parse('package:' + act.getPackageName()))
                act.startActivity(perm)
                self.set_status('فعّل "السماح من هذا المصدر" ثم ارجع للتطبيق')
                return
            intent = Intent(Intent.ACTION_VIEW)
            intent.setDataAndType(uri, 'application/vnd.android.package-archive')
            intent.addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION | Intent.FLAG_ACTIVITY_NEW_TASK)
            act.startActivity(intent)
            self._pending_apk = None
            self._updating = False
            self.set_status('اضغط تثبيت لإكمال التحديث')
        except Exception:
            self._updating = False
            self.set_status('افتح إشعار التنزيل لتثبيت التحديث')


class AlameeereScoresApp(App):
    gold_tex = ObjectProperty(None, allownone=True)
    sheen_tex = ObjectProperty(None, allownone=True)
    bg_source = StringProperty('')

    def build(self):
        # Textures need an OpenGL context. Kivy only opens the window after
        # build() returns, so creating textures here crashed on start.
        from kivy.core.window import Window  # noqa: F401  (opens the GL window)
        self.title = 'Alameeere Scores'
        self.icon = str(HERE / 'assets' / 'icon.png')
        self.bg_source = str(HERE / 'assets' / 'bg.jpg')
        self.gold_tex = gradient([(1, .89, .55, 1), (.93, .70, .26, 1), (.80, .55, .16, 1), (.98, .80, .38, 1)])
        self.sheen_tex = gradient([(1, 1, 1, 0), (1, 1, 1, .16), (1, 1, 1, 0)])
        Builder.load_string(KV)
        return Root()

    def on_pause(self):
        return True

    def on_resume(self):
        root = self.root
        if root is not None and getattr(root, '_pending_apk', None) is not None:
            Clock.schedule_once(lambda *_: root._install_pending(), .5)


if __name__ == '__main__':
    AlameeereScoresApp().run()
