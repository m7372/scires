# -*- coding: utf-8 -*-
"""Alameeere Scores - Arabic Android client for YSSCORES."""
import json
import webbrowser
from pathlib import Path
from threading import Thread

from kivy.app import App
from kivy.clock import Clock
from kivy.core.text import LabelBase
from kivy.lang import Builder
from kivy.metrics import dp
from kivy.properties import NumericProperty, StringProperty, BooleanProperty
from kivy.uix.behaviors import ButtonBehavior
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.label import Label
from kivy.uix.popup import Popup
from kivy.uix.scrollview import ScrollView
from kivy.utils import platform

from artext import ar

HERE = Path(__file__).resolve().parent
FONTS = HERE / "assets" / "fonts"
# Replace Kivy's default font (no Arabic glyphs) for every widget at once.
LabelBase.register(name="Roboto",
                   fn_regular=str(FONTS / "Tajawal-Regular.ttf"),
                   fn_bold=str(FONTS / "Tajawal-Bold.ttf"))

GOLD = (.68, .48, .12, 1)
REPO = "m7372/scires"


def app_version() -> str:
    try:
        return (HERE / "version.txt").read_text(encoding="utf-8").strip()
    except Exception:
        return "dev"


class ArLabel(Label):
    """Label that shapes Arabic and wraps it correctly for its width."""
    raw = StringProperty("")
    auto_height = BooleanProperty(False)
    pad = NumericProperty(dp(16))

    def __init__(self, **kw):
        super().__init__(**kw)
        self.bind(raw=self._refresh, width=self._refresh, font_size=self._refresh)
        self._refresh()

    def _refresh(self, *_):
        usable = max(self.width - self.pad, dp(40))
        chars = max(8, int(usable / (self.font_size * 0.5)))
        self.text = ar(self.raw, chars)
        self.text_size = (usable, None)
        if self.auto_height:
            self.texture_update()
            self.height = self.texture_size[1] + dp(16)


class ItemCard(ButtonBehavior, ArLabel):
    index = NumericProperty(0)

    def on_release(self):
        App.get_running_app().root.select_index(self.index)


KV = r'''
#:import ar artext.ar
<GoldButton@Button>:
    background_normal: ''
    background_down: ''
    background_color: (.68,.48,.12,1) if self.state == 'normal' else (.85,.62,.2,1)
    color: (.05,.05,.05,1)
    bold: True
    font_size: '15sp'
    size_hint_y: None
    height: dp(46)
<ItemCard>:
    halign: 'right'
    valign: 'middle'
    color: (1,.94,.78,1)
    font_size: '14sp'
    shorten: False
    canvas.before:
        Color:
            rgba: (.17,.15,.11,1) if self.state == 'down' else (.11,.11,.12,1)
        RoundedRectangle:
            pos: self.x, self.y + dp(3)
            size: self.width, self.height - dp(6)
            radius: [dp(10)]
<Root>:
    orientation: 'vertical'
    canvas.before:
        Color:
            rgba: (.025,.025,.03,1)
        Rectangle:
            pos: self.pos
            size: self.size
    BoxLayout:
        size_hint_y: None
        height: dp(60)
        canvas.before:
            Color:
                rgba: (.10,.085,.055,1)
            Rectangle:
                pos: self.pos
                size: self.size
        Label:
            text: '[b]ALAMEEERE [color=ddb44c]SCORES[/color][/b]'
            markup: True
            font_size: '22sp'
    Label:
        text: ar(root.status_text)
        color: (.88,.72,.38,1)
        size_hint_y: None
        height: dp(28)
        font_size: '13sp'
    GridLayout:
        cols: 3
        size_hint_y: None
        height: dp(98)
        spacing: dp(4)
        padding: dp(6), dp(2)
        GoldButton:
            text: ar('الانتقالات')
            on_release: root.show_section('transfers')
        GoldButton:
            text: ar('الأخبار')
            on_release: root.show_section('news')
        GoldButton:
            text: ar('المباريات')
            on_release: root.show_section('matches')
        GoldButton:
            text: ar('حول التطبيق')
            on_release: root.about()
        GoldButton:
            text: ar('التصنيفات')
            on_release: root.show_section('rankings')
        GoldButton:
            text: ar('الفيديو')
            on_release: root.show_section('videos')
    BoxLayout:
        size_hint_y: None
        height: dp(48)
        padding: dp(7), dp(2)
        spacing: dp(5)
        GoldButton:
            text: ar('بحث')
            size_hint_x: None
            width: dp(72)
            on_release: root.search_items(search.text)
        TextInput:
            id: search
            hint_text: ar('ابحث عن فريق أو خبر...')
            multiline: False
            halign: 'right'
            font_size: '15sp'
            padding: dp(10), dp(12)
            background_color: (.13,.13,.14,1)
            foreground_color: (1,1,1,1)
            cursor_color: (.87,.70,.34,1)
            hint_text_color: (.65,.65,.65,1)
            on_text_validate: root.search_items(self.text)
    Label:
        text: ar(root.title_text)
        color: (.87,.70,.34,1)
        bold: True
        size_hint_y: None
        height: dp(34)
    RecycleView:
        id: rv
        viewclass: 'ItemCard'
        bar_width: dp(4)
        RecycleBoxLayout:
            default_size: None, dp(74)
            default_size_hint: 1, None
            size_hint_y: None
            height: self.minimum_height
            orientation: 'vertical'
            padding: dp(9), dp(2)
    BoxLayout:
        size_hint_y: None
        height: dp(54)
        padding: dp(8), dp(4)
        spacing: dp(6)
        GoldButton:
            text: ar('تحديث التطبيق')
            on_release: root.check_app_update()
        GoldButton:
            text: ar('تحديث البيانات')
            on_release: root.refresh_data()
'''

SECTIONS = {
    'matches': 'المباريات',
    'news': 'الأخبار',
    'videos': 'الفيديوهات',
    'rankings': 'التصنيفات والبطولات',
    'transfers': 'الانتقالات',
}
MAX_ITEMS = 150


class Root(BoxLayout):
    status_text = StringProperty('جارٍ تجهيز التطبيق...')
    title_text = StringProperty('')

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.data = {key: [] for key in SECTIONS}
        self.section = 'matches'
        self.query = ''
        self.visible = []
        self.loading = False
        self.cache_file = Path(App.get_running_app().user_data_dir) / 'cache.json'
        self._load_cache()
        Clock.schedule_once(lambda *_: self.refresh_data(), .2)

    # ---------- helpers ----------
    def ui(self, fn, *args):
        """Run fn on the UI thread (Kivy widgets must not be touched from threads)."""
        Clock.schedule_once(lambda *_: fn(*args), 0)

    def set_status(self, value):
        self.status_text = value

    def run_bg(self, fn):
        Thread(target=fn, daemon=True).start()

    # ---------- data ----------
    def _load_cache(self):
        try:
            cached = json.loads(self.cache_file.read_text(encoding='utf-8'))
            for key in SECTIONS:
                if isinstance(cached.get(key), list):
                    self.data[key] = cached[key]
            self.set_status('آخر بيانات محفوظة - جارٍ التحديث...')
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
        self.run_bg(self._load_data)

    def _load_data(self):
        try:
            from core import get_feed_data
            result = get_feed_data()
            fresh = {k: result.get(k) if isinstance(result.get(k), list) else [] for k in SECTIONS}
            self.ui(self._after_refresh, fresh)
        except Exception:
            self.ui(self._refresh_failed)

    def _after_refresh(self, fresh):
        self.loading = False
        self.data = fresh
        self.set_status('تم تحديث البيانات')
        self._render()
        self.run_bg(self._save_cache)

    def _refresh_failed(self):
        self.loading = False
        if any(self.data.values()):
            self.set_status('تعذر التحديث - تعرض آخر بيانات محفوظة')
        else:
            self.set_status('تعذر الاتصال بالمصدر. تحقق من الإنترنت ثم أعد المحاولة.')
        self._render()

    # ---------- list ----------
    def show_section(self, section):
        self.section = section
        self.query = ''
        self.ids.search.text = ''
        self._render()

    def search_items(self, query):
        self.query = (query or '').strip().lower()
        self._render()

    def _render(self):
        entries = self.data.get(self.section, [])
        if self.query:
            entries = [x for x in entries
                       if self.query in ' '.join(str(v) for v in x.values()).lower()]
        self.visible = entries[:MAX_ITEMS]
        self.title_text = f'{SECTIONS[self.section]}  ({len(entries)})'
        if not self.visible:
            msg = 'لا توجد نتائج مطابقة.' if self.query else 'لا توجد بيانات حالياً. اضغط تحديث البيانات.'
            self.ids.rv.data = [{'raw': msg, 'index': -1}]
        else:
            self.ids.rv.data = [{'raw': self._caption(it), 'index': i}
                                for i, it in enumerate(self.visible)]
        self.ids.rv.scroll_y = 1

    def _caption(self, item):
        if self.section == 'matches':
            text = item.get('text') or f"{item.get('team1', '')} ضد {item.get('team2', '')}"
            score = item.get('score')
            text = text + (f'  |  {score}' if score and score not in text else '')
        else:
            text = item.get('title') or item.get('name') or item.get('url', 'عنصر')
        return text if len(text) <= 110 else text[:107] + '...'

    def select_index(self, index):
        if not 0 <= index < len(self.visible):
            return
        item = self.visible[index]
        if self.section == 'matches':
            self._load_match(item)
        elif self.section == 'news':
            self._load_news(item)
        elif self.section == 'videos':
            self._video_actions(item)
        elif item.get('url'):
            self._open_url(item['url'])

    # ---------- details ----------
    def _load_news(self, item):
        self.set_status('جارٍ تحميل الخبر...')

        def work():
            try:
                from core import extract_article_content
                title, body = extract_article_content(item.get('url', ''))
                self.ui(self._info_popup, title or item.get('title', 'الخبر'), body)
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
                body = '\n'.join('• ' + x for x in details.get('lines', [])) or 'لا توجد تفاصيل إضافية.'
                if details.get('video_targets'):
                    body += f"\n\nروابط الفيديو المكتشفة: {len(details['video_targets'])}"
                self.ui(self._info_popup, details.get('title') or item.get('text', 'تفاصيل المباراة'), body)
                self.ui(self.set_status, '')
            except Exception:
                self.ui(self.set_status, 'تعذر تحميل تفاصيل المباراة')
        self.run_bg(work)

    def _gold_button(self, text, height=46):
        return Button(text=ar(text), size_hint_y=None, height=dp(height),
                      background_normal='', background_color=GOLD, color=(0, 0, 0, 1), bold=True)

    def _video_actions(self, item):
        content = BoxLayout(orientation='vertical', padding=dp(10), spacing=dp(8))
        popup = Popup(title=ar('الفيديو'), content=content, size_hint=(.9, None), height=dp(250),
                      title_align='right', title_color=(.9, .72, .3, 1))
        for title, cb in (('فتح صفحة الفيديو', lambda: self._open_url(item.get('url', ''))),
                          ('تنزيل الفيديو', lambda: self._download(item))):
            b = self._gold_button(title)
            b.bind(on_release=lambda _, c=cb: (popup.dismiss(), c()))
            content.add_widget(b)
        close = Button(text=ar('إغلاق'), size_hint_y=None, height=dp(42))
        close.bind(on_release=popup.dismiss)
        content.add_widget(close)
        popup.open()

    def _open_url(self, url):
        if not url:
            return
        try:
            webbrowser.open(url)
        except Exception:
            self.set_status('تعذر فتح الرابط على هذا الجهاز')

    def _download(self, item):
        self.set_status('جارٍ تنزيل الفيديو...')

        def work():
            try:
                from core import download_video_from_url
                folder = Path(App.get_running_app().user_data_dir) / 'downloads'
                download_video_from_url(item.get('url', ''), item.get('title', 'video'), output_dir=folder)
                self.ui(self.set_status, 'اكتمل تنزيل الفيديو')
            except Exception as exc:
                self.ui(self.set_status, 'تعذر التنزيل: ' + str(exc)[:80])
        self.run_bg(work)

    def _info_popup(self, title, body):
        content = BoxLayout(orientation='vertical', padding=dp(8), spacing=dp(8))
        scroll = ScrollView(do_scroll_x=False)
        label = ArLabel(raw=body, auto_height=True, size_hint_y=None, halign='right',
                        valign='top', color=(.95, .93, .86, 1), font_size='15sp', line_height=1.25)
        scroll.add_widget(label)
        content.add_widget(scroll)
        close = self._gold_button('إغلاق', 44)
        content.add_widget(close)
        short = title if len(title) <= 45 else title[:42] + '...'
        popup = Popup(title=ar(short), content=content, size_hint=(.95, .86), title_align='right',
                      title_color=(.9, .72, .3, 1), separator_color=(.7, .5, .15, 1))
        close.bind(on_release=popup.dismiss)
        popup.open()

    # ---------- app update ----------
    def check_app_update(self):
        self.set_status('جارٍ التحقق من وجود تحديث...')

        def work():
            try:
                import requests
                r = requests.get(f'https://api.github.com/repos/{REPO}/releases/latest',
                                 headers={'Accept': 'application/vnd.github+json',
                                          'User-Agent': 'Alameeere-Scores-Android'}, timeout=15)
                if r.status_code == 404:
                    self.ui(self._update_message, 'لا يوجد إصدار منشور حالياً.')
                    return
                r.raise_for_status()
                rel = r.json()
                tag = (rel.get('tag_name') or '').lstrip('v')
                if tag and tag == app_version():
                    self.ui(self._update_message, f'أنت تستخدم آخر إصدار ({tag}).')
                    return
                apk = next((a for a in rel.get('assets') or []
                            if str(a.get('name', '')).lower().endswith('.apk')), None)
                if not apk:
                    self.ui(self._update_message, 'لا يوجد ملف APK في آخر إصدار.')
                    return
                self.ui(self._offer_update, tag or 'جديد', apk.get('browser_download_url'))
            except Exception:
                self.ui(self._update_message, 'تعذر التحقق من التحديث. إذا كان المستودع خاصاً فلن يعمل التحديث من داخل التطبيق.')
        self.run_bg(work)

    def _update_message(self, message):
        self.set_status(message)
        self._info_popup('تحديث التطبيق', message)

    def _offer_update(self, version, url):
        self.set_status('يوجد إصدار جديد')
        content = BoxLayout(orientation='vertical', padding=dp(10), spacing=dp(8))
        content.add_widget(ArLabel(raw=f'الإصدار الحالي: {app_version()}\nالإصدار المتاح: {version}\n\n'
                                       'بعد اكتمال التنزيل اضغط الإشعار ووافق على التثبيت.',
                                   halign='right', color=(.95, .93, .86, 1)))
        row = BoxLayout(size_hint_y=None, height=dp(46), spacing=dp(8))
        later = Button(text=ar('لاحقاً'))
        get = self._gold_button('تنزيل التحديث')
        row.add_widget(later)
        row.add_widget(get)
        content.add_widget(row)
        popup = Popup(title=ar('تحديث Alameeere Scores'), content=content, size_hint=(.92, .5),
                      title_align='right', title_color=(.9, .72, .3, 1))
        get.bind(on_release=lambda *_: (popup.dismiss(), self._download_update(url)))
        later.bind(on_release=popup.dismiss)
        popup.open()

    def _download_update(self, url):
        if platform != 'android':
            self._open_url(url)
            return
        try:
            from jnius import autoclass
            PythonActivity = autoclass('org.kivy.android.PythonActivity')
            Context = autoclass('android.content.Context')
            Uri = autoclass('android.net.Uri')
            DownloadManager = autoclass('android.app.DownloadManager')
            Request = autoclass('android.app.DownloadManager$Request')
            Environment = autoclass('android.os.Environment')
            manager = PythonActivity.mActivity.getSystemService(Context.DOWNLOAD_SERVICE)
            req = Request(Uri.parse(url))
            req.setTitle('Alameeere Scores')
            req.setDescription('Downloading update')
            req.setMimeType('application/vnd.android.package-archive')
            req.setNotificationVisibility(Request.VISIBILITY_VISIBLE_NOTIFY_COMPLETED)
            req.setDestinationInExternalPublicDir(Environment.DIRECTORY_DOWNLOADS, 'AlameeereScores-update.apk')
            manager.enqueue(req)
            self.set_status('بدأ تنزيل التحديث - افتح الإشعار عند اكتماله')
        except Exception:
            self.set_status('سيتم فتح رابط التحديث في المتصفح')
            self._open_url(url)

    def about(self):
        self._info_popup('حول Alameeere Scores',
                         f'الإصدار: {app_version()}\n\n'
                         'تطبيق رياضي عربي لعرض المباريات والأخبار والفيديوهات والانتقالات والتصنيفات.\n\n'
                         'مصدر البيانات: YSSCORES.\n'
                         'التطبيق لا يضيف إعلانات خاصة به.')


class AlameeereScoresApp(App):
    def build(self):
        self.title = 'Alameeere Scores'
        self.icon = str(HERE / 'assets' / 'icon.png')
        Builder.load_string(KV)
        return Root()

    def on_pause(self):
        return True


if __name__ == '__main__':
    AlameeereScoresApp().run()
