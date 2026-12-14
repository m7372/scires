# -*- coding: utf-8 -*-
"""Alameeere Scores - Arabic Android client for YSSCORES."""
from threading import Thread
from pathlib import Path
import os
import re
import webbrowser
import requests

from kivy.app import App
from kivy.clock import Clock
from kivy.lang import Builder
from kivy.properties import StringProperty
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.label import Label
from kivy.uix.popup import Popup
from kivy.uix.scrollview import ScrollView
from kivy.utils import platform

from core import (
    get_feed_data,
    extract_article_content,
    extract_match_details,
    download_video_from_url,
)

KV = r'''
#:import dp kivy.metrics.dp
<GoldButton@Button>:
    background_normal: ''
    background_down: ''
    background_color: (.68,.48,.12,1)
    color: (.05,.05,.05,1)
    bold: True
    font_size: '14sp'
    size_hint_y: None
    height: dp(46)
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
        height: dp(68)
        padding: dp(10), dp(4)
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
        text: root.status_text
        color: (.88,.72,.38,1)
        size_hint_y: None
        height: dp(30)
        font_size: '12sp'
    GridLayout:
        cols: 3
        size_hint_y: None
        height: dp(98)
        spacing: dp(4)
        padding: dp(6), dp(2)
        GoldButton:
            text: 'المباريات'
            on_release: root.show_section('matches')
        GoldButton:
            text: 'الأخبار'
            on_release: root.show_section('news')
        GoldButton:
            text: 'الفيديو'
            on_release: root.show_section('videos')
        GoldButton:
            text: 'التصنيفات'
            on_release: root.show_section('rankings')
        GoldButton:
            text: 'الانتقالات'
            on_release: root.show_section('transfers')
        GoldButton:
            text: 'حول التطبيق'
            on_release: root.about()
    BoxLayout:
        size_hint_y: None
        height: dp(46)
        padding: dp(7), dp(2)
        spacing: dp(5)
        TextInput:
            id: search
            hint_text: 'ابحث عن فريق أو خبر...'
            multiline: False
            halign: 'right'
            background_color: (.13,.13,.14,1)
            foreground_color: (1,1,1,1)
            hint_text_color: (.65,.65,.65,1)
            on_text_validate: root.search_items(self.text)
        GoldButton:
            text: 'بحث'
            size_hint_x: None
            width: dp(72)
            on_release: root.search_items(search.text)
    ScrollView:
        do_scroll_x: False
        GridLayout:
            id: items
            cols: 1
            spacing: dp(7)
            padding: dp(9), dp(8)
            size_hint_y: None
            height: self.minimum_height
    BoxLayout:
        size_hint_y: None
        height: dp(54)
        padding: dp(8), dp(4)
        GoldButton:
            text: '⟳  تحديث البيانات'
            on_release: root.refresh_data()
        GoldButton:
            text: 'تحديث التطبيق'
            on_release: root.check_app_update()
'''

SECTIONS = {
    'matches': ('المباريات', 'matches'),
    'news': ('الأخبار', 'news'),
    'videos': ('الفيديوهات', 'videos'),
    'rankings': ('التصنيفات والبطولات', 'rankings'),
    'transfers': ('الانتقالات', 'transfers'),
}

class Root(BoxLayout):
    status_text = StringProperty('جارٍ تجهيز التطبيق...')

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.data = {key: [] for _, key in SECTIONS.values()}
        self.section = 'matches'
        self.query = ''
        Clock.schedule_once(lambda *_: self.refresh_data(), .5)

    def set_status(self, value):
        self.status_text = value

    def refresh_data(self):
        self.set_status('جارٍ الاتصال بمصدر البيانات...')
        Thread(target=self._load_data, daemon=True).start()

    def _load_data(self):
        try:
            result = get_feed_data(None)
            for key in ('matches', 'news', 'videos', 'transfers', 'rankings'):
                self.data[key] = result.get(key, []) if isinstance(result.get(key, []), list) else []
            Clock.schedule_once(lambda *_: self._after_refresh(), 0)
        except Exception as exc:
            msg = str(exc)[:120]
            Clock.schedule_once(lambda *_: self.set_status('تعذر الاتصال بالمصدر. تحقق من الإنترنت ثم أعد المحاولة.'), 0)
            Clock.schedule_once(lambda *_: self._show_empty_error(msg), 0)

    def _after_refresh(self):
        self.set_status('تم تحديث البيانات')
        self._render()

    def _show_empty_error(self, message):
        if not any(self.data.values()):
            self._render()

    def show_section(self, section):
        self.section = section
        self.query = ''
        self._render()

    def search_items(self, query):
        self.query = (query or '').strip().lower()
        if self.section not in ('matches', 'news', 'videos', 'transfers', 'rankings'):
            self.section = 'matches'
        self._render()

    def _render(self):
        box = self.ids.items
        box.clear_widgets()
        title, key = SECTIONS[self.section]
        entries = self.data.get(key, [])
        if self.query:
            entries = [x for x in entries if self.query in ' '.join(str(v) for v in x.values()).lower()]
        self._add_label(f'{title}  ({len(entries)})', gold=True, height=42)
        if not entries:
            self._add_label('لا توجد بيانات حالياً. اسحب تحديث البيانات أو جرّب لاحقاً.', height=72)
            return
        for item in entries[:100]:
            caption = self._caption(item)
            button = Button(
                text=caption, size_hint_y=None, height=dp_safe(68),
                background_normal='', background_down='',
                background_color=(.12,.12,.13,1), color=(1,.94,.78,1),
                halign='right', valign='middle', font_size='14sp'
            )
            button.bind(size=lambda inst, size: setattr(inst, 'text_size', (size[0]-18, None)))
            button.bind(on_release=lambda _, obj=item, sec=self.section: self._select_item(sec, obj))
            box.add_widget(button)

    def _caption(self, item):
        if self.section == 'matches':
            text = item.get('text') or (item.get('team1','') + ' ضد ' + item.get('team2',''))
            score = item.get('score')
            return f"● {text}" + (f'  |  {score}' if score else '')
        return item.get('title') or item.get('name') or item.get('raw') or item.get('url','عنصر')

    def _add_label(self, text, gold=False, height=60):
        label = Label(text=text, color=(.87,.70,.34,1) if gold else (.9,.88,.82,1),
                      size_hint_y=None, height=height, halign='center', valign='middle')
        label.bind(size=lambda inst, size: setattr(inst, 'text_size', (size[0]-12, None)))
        self.ids.items.add_widget(label)

    def _select_item(self, section, item):
        if section == 'matches':
            self._load_match(item)
        elif section == 'news':
            self._load_news(item)
        elif section == 'videos':
            self._video_actions(item)
        else:
            url = item.get('url')
            if url:
                self._open_url(url)
            else:
                self._info_popup(item.get('name') or item.get('title') or 'التفاصيل', str(item))

    def _load_news(self, item):
        self.set_status('جارٍ تحميل الخبر...')
        def work():
            try:
                title, body = extract_article_content(item.get('url',''))
                Clock.schedule_once(lambda *_: self._info_popup(title or item.get('title','الخبر'), body), 0)
                Clock.schedule_once(lambda *_: self.set_status(''), 0)
            except Exception:
                Clock.schedule_once(lambda *_: self.set_status('تعذر تحميل الخبر'), 0)
        Thread(target=work, daemon=True).start()

    def _load_match(self, item):
        self.set_status('جارٍ تحميل تفاصيل المباراة...')
        def work():
            try:
                details = extract_match_details(item.get('url',''))
                lines = details.get('lines', [])
                targets = details.get('video_targets', [])
                body = '\n'.join('• ' + x for x in lines) or 'لا توجد تفاصيل إضافية.'
                if targets:
                    body += '\n\nروابط الفيديو المكتشفة: ' + str(len(targets))
                Clock.schedule_once(lambda *_: self._info_popup(details.get('title') or item.get('text','تفاصيل المباراة'), body), 0)
                Clock.schedule_once(lambda *_: self.set_status(''), 0)
            except Exception:
                Clock.schedule_once(lambda *_: self.set_status('تعذر تحميل تفاصيل المباراة'), 0)
        Thread(target=work, daemon=True).start()

    def _video_actions(self, item):
        content = BoxLayout(orientation='vertical', padding=10, spacing=8)
        popup = Popup(title='الفيديو', content=content, size_hint=(.9,.36))
        for title, callback in [('فتح صفحة الفيديو', lambda: self._open_url(item.get('url',''))),
                                ('تنزيل الفيديو', lambda: self._download(item))]:
            button = Button(text=title, size_hint_y=None, height=46,
                            background_normal='', background_color=(.68,.48,.12,1), color=(0,0,0,1))
            button.bind(on_release=lambda _, cb=callback: (popup.dismiss(), cb()))
            content.add_widget(button)
        close = Button(text='إغلاق', size_hint_y=None, height=40)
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
        self.set_status('جارٍ تجهيز التنزيل...')
        def work():
            try:
                folder = Path(App.get_running_app().user_data_dir) / 'downloads'
                folder.mkdir(parents=True, exist_ok=True)
                download_video_from_url(item.get('url',''), item.get('title','video'), output_dir=folder)
                Clock.schedule_once(lambda *_: self.set_status(f'اكتمل التنزيل: {folder}'), 0)
            except Exception as exc:
                msg = str(exc)[:100]
                Clock.schedule_once(lambda *_: self.set_status('تعذر التنزيل: ' + msg), 0)
        Thread(target=work, daemon=True).start()

    def _info_popup(self, title, body):
        content = BoxLayout(orientation='vertical', padding=10, spacing=8)
        scroll = ScrollView()
        label = Label(text=body, color=(.95,.93,.86,1), size_hint_y=None, halign='right', valign='top')
        label.bind(width=lambda inst, w: setattr(inst, 'text_size', (w-10, None)))
        label.bind(texture_size=lambda inst, size: setattr(inst, 'height', size[1]+20))
        scroll.add_widget(label)
        content.add_widget(scroll)
        close = Button(text='إغلاق', size_hint_y=None, height=44,
                       background_normal='', background_color=(.68,.48,.12,1), color=(0,0,0,1))
        content.add_widget(close)
        popup = Popup(title=title, content=content, size_hint=(.94,.84),
                      title_color=(.9,.72,.3,1), separator_color=(.7,.5,.15,1))
        close.bind(on_release=popup.dismiss)
        popup.open()

    def check_app_update(self):
        """Check the latest GitHub Release and offer its APK download."""
        self.set_status('جارٍ التحقق من وجود تحديث للتطبيق...')

        def work():
            try:
                response = requests.get(
                    'https://api.github.com/repos/m7372/scires/releases/latest',
                    headers={'Accept': 'application/vnd.github+json',
                             'User-Agent': 'Alameeere-Scores-Android'},
                    timeout=20,
                )
                response.raise_for_status()
                release = response.json()
                assets = release.get('assets') or []
                apk = next((a for a in assets if str(a.get('name', '')).lower().endswith('.apk')), None)
                if not apk:
                    Clock.schedule_once(lambda *_: self._update_message(
                        'لا يوجد ملف APK في آخر إصدار منشور حالياً.'), 0)
                    return
                tag = release.get('tag_name') or 'إصدار جديد'
                url = apk.get('browser_download_url') or release.get('html_url')
                notes = (release.get('body') or '').strip()[:700]
                Clock.schedule_once(lambda *_: self._offer_update(tag, url, notes), 0)
            except Exception:
                Clock.schedule_once(lambda *_: self._update_message(
                    'تعذر التحقق من التحديث. تحقق من الإنترنت وحاول مرة أخرى.'), 0)

        Thread(target=work, daemon=True).start()

    def _update_message(self, message):
        self.set_status(message)
        self._info_popup('تحديث التطبيق', message)

    def _download_update(self, url):
        """Download the APK through Android Download Manager.

        Android shows download progress and a notification; tapping the completed
        notification opens the package installer. The user still confirms install.
        """
        if platform != 'android':
            self._open_url(url)
            return
        try:
            from jnius import autoclass
            PythonActivity = autoclass('org.kivy.android.PythonActivity')
            Context = autoclass('android.content.Context')
            Uri = autoclass('android.net.Uri')
            DownloadManager = autoclass('android.app.DownloadManager')
            Environment = autoclass('android.os.Environment')

            activity = PythonActivity.mActivity
            manager = activity.getSystemService(Context.DOWNLOAD_SERVICE)
            request = DownloadManager.Request(Uri.parse(url))
            request.setTitle('Alameeere Scores - تحديث التطبيق')
            request.setDescription('جارٍ تنزيل ملف التحديث')
            request.setMimeType('application/vnd.android.package-archive')
            request.setNotificationVisibility(
                DownloadManager.Request.VISIBILITY_VISIBLE_NOTIFY_COMPLETED
            )
            request.setDestinationInExternalPublicDir(
                Environment.DIRECTORY_DOWNLOADS, 'AlameeereScores-update.apk'
            )
            manager.enqueue(request)
            self.set_status('بدأ تنزيل التحديث؛ افتح إشعار التنزيل عند اكتماله لتثبيته.')
            self._info_popup(
                'تنزيل التحديث',
                'بدأ تنزيل التحديث في الخلفية. عند اكتماله اضغط إشعار التنزيل لتثبيت النسخة الجديدة. '                'قد يطلب Android السماح بتثبيت التطبيقات من هذا المصدر.'
            )
        except Exception as exc:
            self._update_message(
                'تعذر بدء التنزيل داخل التطبيق. سيتم فتح رابط التنزيل في المتصفح.\n' + str(exc)
            )
            self._open_url(url)

    def _offer_update(self, version, url, notes):
        self.set_status('تم العثور على إصدار منشور.')
        content = BoxLayout(orientation='vertical', padding=10, spacing=8)
        text = f'الإصدار المتاح: {version}\n\n'
        if notes:
            text += notes + '\n\n'
        text += 'سيتم فتح رابط ملف APK في المتصفح، وبعد تنزيله وافق على التثبيت من Android.'
        label = Label(text=text, color=(.95,.93,.86,1), halign='right', valign='middle')
        label.bind(size=lambda inst, size: setattr(inst, 'text_size', (size[0]-12, None)))
        content.add_widget(label)
        actions = BoxLayout(size_hint_y=None, height=46, spacing=8)
        download = Button(text='تنزيل التحديث', background_normal='',
                          background_color=(.68,.48,.12,1), color=(0,0,0,1))
        close = Button(text='لاحقاً')
        popup = Popup(title='تحديث Alameeere Scores', content=content,
                      size_hint=(.92,.55), title_color=(.9,.72,.3,1))
        download.bind(on_release=lambda *_: (popup.dismiss(), self._download_update(url)))
        close.bind(on_release=popup.dismiss)
        actions.add_widget(download)
        actions.add_widget(close)
        content.add_widget(actions)
        popup.open()

    def about(self):
        self._info_popup('حول Alameeere Scores',
            'تطبيق رياضي عربي لعرض المباريات والأخبار والفيديوهات والانتقالات والتصنيفات.\n\n'
            'مصدر البيانات: YSSCORES.\nالتطبيق لا يضيف إعلانات خاصة به. قد تظهر إعلانات داخل صفحات المصدر عند فتحها خارج التطبيق.')


def dp_safe(value):
    from kivy.metrics import dp
    return dp(value)

class AlameeereScoresApp(App):
    def build(self):
        self.title = 'Alameeere Scores'
        self.icon = str(Path(__file__).parent / 'assets' / 'icon.png')
        Builder.load_string(KV)
        return Root()

if __name__ == '__main__':
    AlameeereScoresApp().run()
