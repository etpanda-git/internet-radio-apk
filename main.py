# -*- coding: utf-8 -*-
import json
import os
import threading
import time
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from kivy.app import App
from kivy.clock import Clock
from kivy.core.audio import SoundLoader
from kivy.core.window import Window
from kivy.graphics import Color, Rectangle, RoundedRectangle
from kivy.metrics import dp
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.filechooser import FileChooserListView
from kivy.uix.gridlayout import GridLayout
from kivy.uix.label import Label
from kivy.uix.popup import Popup
from kivy.uix.scrollview import ScrollView
from kivy.uix.slider import Slider
from kivy.uix.textinput import TextInput

API_BASE = "https://de1.api.radio-browser.info/json/stations/search"

CATEGORIES = {
    "警廣": ["警察廣播電臺", "警廣"],
    "中廣": ["中國廣播公司", "中廣"],
    "教育電台": ["教育廣播電臺", "教育電台"],
    "北部": ["台北", "新北", "基隆", "桃園", "新竹", "宜蘭"],
    "中部": ["台中", "彰化", "南投", "雲林", "苗栗"],
    "南部": ["高雄", "台南", "嘉義", "屏東"],
    "東部／離島": ["花蓮", "台東", "澎湖", "金門", "馬祖"],
}

C_BG_MAIN = (0.94, 0.97, 1.0, 1)
C_BG_SEARCH = (0.88, 0.95, 1.0, 1)
C_BG_CAT = (1.0, 0.98, 0.92, 1)
C_BG_LIST = (1.0, 1.0, 1.0, 1)
C_BG_CTRL = (0.93, 0.99, 0.96, 1)
C_BG_FOOT = (0.88, 0.90, 1.0, 1)

C_BLUE = (0.01, 0.52, 0.78, 1)
C_GREEN = (0.09, 0.64, 0.29, 1)
C_AMBER = (0.85, 0.47, 0.02, 1)
C_RED = (0.86, 0.15, 0.15, 1)
C_SLATE = (0.20, 0.29, 0.37, 1)
C_TEXT_DARK = (0.06, 0.09, 0.16, 1)


def normalize_station(item):
    if not isinstance(item, dict):
        return None
    url = (item.get("url") or item.get("url_resolved") or "").strip()
    if not url:
        return None
    name = (item.get("name") or "未命名電台").strip() or "未命名電台"
    country = (item.get("country") or "台灣").strip() or "台灣"
    codec = (item.get("codec") or "").strip()
    try:
        bitrate = int(item.get("bitrate") or 0)
    except Exception:
        bitrate = 0
    return {"name": name, "country": country, "codec": codec, "bitrate": bitrate, "url": url}


class RadioAndroidApp(App):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.favorites = []
        self.stations = []
        self.selected_index = -1
        self.current_list_mode = "search"
        self.search_generation = 0
        self.sound = None
        self.current_station = None

    def _data_dir(self):
        base = self.user_data_dir or os.getcwd()
        os.makedirs(base, exist_ok=True)
        return base

    def _fav_path(self):
        return os.path.join(self._data_dir(), "favorites.json")

    def _settings_path(self):
        return os.path.join(self._data_dir(), "settings.json")

    def _load_json(self, path, default):
        try:
            with open(path, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return default

    def _save_json(self, path, data):
        try:
            with open(path, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
        except Exception:
            pass

    def _bind_bg(self, widget, rgba, radius=0):
        with widget.canvas.before:
            Color(*rgba)
            if radius:
                rect = RoundedRectangle(pos=widget.pos, size=widget.size, radius=[dp(radius)])
            else:
                rect = Rectangle(pos=widget.pos, size=widget.size)
        widget.bind(
            pos=lambda _i, v, r=rect: setattr(r, "pos", v),
            size=lambda _i, v, r=rect: setattr(r, "size", v),
        )

    def build(self):
        Window.clearcolor = C_BG_MAIN
        settings = self._load_json(self._settings_path(), {})
        raw_favs = self._load_json(self._fav_path(), [])
        self.favorites = [s for s in (normalize_station(x) for x in raw_favs) if s]
        vol = float(settings.get("volume", 0.8))

        root = BoxLayout(orientation="vertical", padding=dp(8), spacing=dp(6))

        title_lbl = Label(
            text="網路收音機 V2.1（Android 5+）",
            size_hint_y=None,
            height=dp(36),
            color=C_BLUE,
            bold=True,
            font_size=dp(18),
            halign="left",
            valign="middle",
        )
        title_lbl.bind(size=lambda i, v: setattr(i, "text_size", (v[0], None)))
        root.add_widget(title_lbl)

        search_box = BoxLayout(orientation="vertical", size_hint_y=None, height=dp(84), padding=dp(6), spacing=dp(5))
        self._bind_bg(search_box, C_BG_SEARCH, radius=8)
        row1 = BoxLayout(orientation="horizontal", spacing=dp(5), size_hint_y=None, height=dp(36))
        self.search_input = TextInput(hint_text="輸入電台關鍵字", multiline=False, font_size=dp(14))
        self.search_input.bind(on_text_validate=lambda _i: self.search_stations())
        btn_search = Button(text="搜尋", background_normal="", background_color=C_BLUE, color=(1, 1, 1, 1), size_hint_x=None, width=dp(68))
        btn_search.bind(on_release=lambda _b: self.search_stations())
        btn_tw = Button(text="全部台灣", background_normal="", background_color=C_SLATE, color=(1, 1, 1, 1), size_hint_x=None, width=dp(86))
        btn_tw.bind(on_release=lambda _b: self.search_taiwan())
        row1.add_widget(self.search_input)
        row1.add_widget(btn_search)
        row1.add_widget(btn_tw)

        row2 = BoxLayout(orientation="horizontal", spacing=dp(5), size_hint_y=None, height=dp(34))
        for label, cb, col in [
            ("我的收藏", lambda _b: self.show_favorites(), C_AMBER),
            ("匯出收藏", lambda _b: self.export_favorites(), C_BLUE),
            ("匯入收藏", lambda _b: self.import_favorites(), C_BLUE),
        ]:
            b = Button(text=label, background_normal="", background_color=col, color=(1, 1, 1, 1))
            b.bind(on_release=cb)
            row2.add_widget(b)
        search_box.add_widget(row1)
        search_box.add_widget(row2)
        root.add_widget(search_box)

        cat_box = GridLayout(cols=4, size_hint_y=None, height=dp(76), padding=dp(5), spacing=dp(4))
        self._bind_bg(cat_box, C_BG_CAT, radius=8)
        for cat_name in CATEGORIES:
            btn = Button(
                text=cat_name,
                background_normal="",
                background_color=(1.0, 0.92, 0.65, 1),
                color=(0.47, 0.21, 0.03, 1),
                font_size=dp(13),
            )
            btn.bind(on_release=lambda _b, n=cat_name: self.search_category(n))
            cat_box.add_widget(btn)
        root.add_widget(cat_box)

        scroll = ScrollView(do_scroll_x=False, do_scroll_y=True)
        self._bind_bg(scroll, C_BG_LIST)
        self.list_container = GridLayout(cols=1, size_hint_y=None, spacing=dp(4), padding=dp(4))
        self.list_container.bind(minimum_height=self.list_container.setter("height"))
        scroll.add_widget(self.list_container)
        root.add_widget(scroll)

        ctrl_box = BoxLayout(orientation="vertical", size_hint_y=None, height=dp(112), padding=dp(6), spacing=dp(5))
        self._bind_bg(ctrl_box, C_BG_CTRL, radius=8)
        c_row1 = BoxLayout(orientation="horizontal", spacing=dp(5), size_hint_y=None, height=dp(36))
        for text, col, cb in [
            ("播放", C_GREEN, lambda _b: self.play_selected()),
            ("停止", C_SLATE, lambda _b: self.stop_playback()),
            ("收藏", C_BLUE, lambda _b: self.add_favorite()),
            ("改名", C_AMBER, lambda _b: self.rename_favorite()),
            ("刪除", C_RED, lambda _b: self.remove_favorite()),
        ]:
            b = Button(text=text, background_normal="", background_color=col, color=(1, 1, 1, 1), font_size=dp(13))
            b.bind(on_release=cb)
            c_row1.add_widget(b)

        c_row2 = BoxLayout(orientation="horizontal", spacing=dp(6), size_hint_y=None, height=dp(32))
        c_row2.add_widget(Label(text="音量", size_hint_x=None, width=dp(46), color=C_TEXT_DARK, font_size=dp(13)))
        self.volume_slider = Slider(min=0.0, max=1.0, value=vol)
        self.volume_slider.bind(value=self._on_volume_change)
        btn_exit = Button(text="退出程式", background_normal="", background_color=C_RED, color=(1, 1, 1, 1), size_hint_x=None, width=dp(92), font_size=dp(13))
        btn_exit.bind(on_release=lambda _b: self.exit_app())
        c_row2.add_widget(self.volume_slider)
        c_row2.add_widget(btn_exit)
        ctrl_box.add_widget(c_row1)
        ctrl_box.add_widget(c_row2)
        root.add_widget(ctrl_box)

        foot = BoxLayout(orientation="vertical", size_hint_y=None, height=dp(52), padding=dp(6), spacing=dp(2))
        self._bind_bg(foot, C_BG_FOOT, radius=8)
        self.now_label = Label(text="尚未播放", color=C_TEXT_DARK, bold=True, font_size=dp(14), halign="left", valign="middle")
        self.now_label.bind(size=lambda i, v: setattr(i, "text_size", (v[0], None)))
        self.status_label = Label(text="就緒：請搜尋電台或開啟「我的收藏」。", color=C_SLATE, font_size=dp(12), halign="left", valign="middle")
        self.status_label.bind(size=lambda i, v: setattr(i, "text_size", (v[0], None)))
        foot.add_widget(self.now_label)
        foot.add_widget(self.status_label)
        root.add_widget(foot)

        if self.favorites:
            self.show_favorites()
        return root

    def _set_status(self, msg):
        self.status_label.text = msg

    def _popup_msg(self, title, msg):
        box = BoxLayout(orientation="vertical", padding=dp(12), spacing=dp(10))
        lbl = Label(text=msg, color=C_TEXT_DARK, font_size=dp(14))
        lbl.bind(size=lambda i, v: setattr(i, "text_size", (v[0] - dp(10), None)))
        btn = Button(text="確定", size_hint_y=None, height=dp(40), background_normal="", background_color=C_BLUE, color=(1, 1, 1, 1))
        pop = Popup(title=title, content=box, size_hint=(0.85, 0.42), background_color=(1, 1, 1, 1), title_color=C_TEXT_DARK)
        btn.bind(on_release=pop.dismiss)
        box.add_widget(lbl)
        box.add_widget(btn)
        pop.open()

    def _begin_search(self, label, mode="search"):
        self.search_generation += 1
        req_id = self.search_generation
        self.current_list_mode = mode
        self.stations = []
        self.selected_index = -1
        self.list_container.clear_widgets()
        self._set_status(f"正在搜尋：{label}……")
        return req_id

    def _render_list(self, rows, label, req_id=None, mode="search"):
        if req_id is not None and req_id != self.search_generation:
            return
        self.current_list_mode = mode
        self.stations = list(rows)
        self.selected_index = -1
        self.list_container.clear_widgets()

        for idx, st in enumerate(self.stations):
            bg = (0.97, 0.99, 1.0, 1) if (idx % 2 == 0) else (0.93, 0.96, 1.0, 1)
            meta = f"[{st['country']}] {st['codec']} {st['bitrate']} kbps" if st["bitrate"] else f"[{st['country']}] {st['codec']}"
            row_btn = Button(
                text=f"{st['name']}\n{meta}",
                size_hint_y=None,
                height=dp(52),
                background_normal="",
                background_color=bg,
                color=C_TEXT_DARK,
                font_size=dp(13),
                halign="left",
                valign="middle",
                padding=(dp(10), dp(4)),
            )
            row_btn.bind(size=lambda i, v: setattr(i, "text_size", (v[0] - dp(16), None)))
            row_btn.bind(on_release=lambda _b, i=idx: self._select_and_maybe_play(i))
            self.list_container.add_widget(row_btn)

        self._set_status(f"{label}：共 {len(self.stations)} 個電台。")

    def _select_and_maybe_play(self, idx):
        prev = self.selected_index
        self.selected_index = idx
        for i, child in enumerate(reversed(self.list_container.children)):
            child.background_color = (0.73, 0.90, 1.0, 1) if i == idx else ((0.97, 0.99, 1.0, 1) if i % 2 == 0 else (0.93, 0.96, 1.0, 1))
        if prev == idx and 0 <= idx < len(self.stations):
            self.play_station(self.stations[idx])

    def _fetch_api(self, params, label):
        req_id = self._begin_search(label, mode="search")

        def worker():
            try:
                url = API_BASE + "?" + urlencode(params)
                req = Request(url, headers={"User-Agent": "InternetRadioAndroid/2.1"})
                with urlopen(req, timeout=18) as r:
                    data = json.loads(r.read().decode("utf-8"))
                rows = [s for s in (normalize_station(x) for x in data) if s]
                Clock.schedule_once(lambda _dt: self._render_list(rows, label, req_id, mode="search"), 0)
            except Exception as e:
                Clock.schedule_once(lambda _dt, err=e: self._set_status(f"搜尋失敗：{err}"), 0)

        threading.Thread(target=worker, daemon=True).start()

    def search_stations(self):
        q = (self.search_input.text or "").strip()
        if not q:
            self._popup_msg("搜尋", "請先輸入電台名稱關鍵字。")
            return
        self._fetch_api({"name": q, "countrycode": "TW", "limit": 100, "hidebroken": "true", "order": "votes", "reverse": "true"}, f"搜尋「{q}」")

    def search_taiwan(self):
        self._fetch_api({"countrycode": "TW", "limit": 200, "hidebroken": "true", "order": "votes", "reverse": "true"}, "全部台灣電台")

    def search_category(self, cat_name):
        terms = CATEGORIES[cat_name]
        req_id = self._begin_search(f"分類：{cat_name}", mode="search")

        def worker():
            merged, seen = [], set()
            for term in terms:
                try:
                    params = {"name": term, "countrycode": "TW", "limit": 40, "hidebroken": "true", "order": "votes", "reverse": "true"}
                    req = Request(API_BASE + "?" + urlencode(params), headers={"User-Agent": "InternetRadioAndroid/2.1"})
                    with urlopen(req, timeout=12) as r:
                        data = json.loads(r.read().decode("utf-8"))
                    for x in data:
                        st = normalize_station(x)
                        if st and st["url"] not in seen:
                            seen.add(st["url"])
                            merged.append(st)
                except Exception:
                    continue
            Clock.schedule_once(lambda _dt: self._render_list(merged, cat_name, req_id, mode="search"), 0)

        threading.Thread(target=worker, daemon=True).start()

    def show_favorites(self):
        self.search_generation += 1
        self._render_list(list(self.favorites), "我的收藏", self.search_generation, mode="favorites")

    def play_selected(self):
        if 0 <= self.selected_index < len(self.stations):
            self.play_station(self.stations[self.selected_index])
        else:
            self._popup_msg("播放", "請先從清單點選一個電台。")

    def play_station(self, station):
        self.stop_playback(silent=True)
        self.current_station = station
        self.now_label.text = f"正在播放：{station['name']}"
        snd = SoundLoader.load(station["url"])
        if snd is None:
            self._set_status("無法載入此串流格式。")
            return
        snd.volume = float(self.volume_slider.value)
        snd.play()
        self.sound = snd
        self._set_status("播放中。")
        self._save_json(self._settings_path(), {"volume": snd.volume, "last_station": station})

    def stop_playback(self, silent=False):
        if self.sound is not None:
            try:
                self.sound.stop()
                self.sound.unload()
            except Exception:
                pass
            self.sound = None
        self.current_station = None
        self.now_label.text = "已停止播放"
        if not silent:
            self._set_status("播放已停止。")

    def _on_volume_change(self, _inst, val):
        if self.sound is not None:
            try:
                self.sound.volume = float(val)
            except Exception:
                pass
        self._save_json(self._settings_path(), {"volume": float(val), "last_station": self.current_station})

    def add_favorite(self):
        if not (0 <= self.selected_index < len(self.stations)):
            self._popup_msg("收藏", "請先選擇一個電台。")
            return
        st = normalize_station(self.stations[self.selected_index])
        if not st:
            return
        if any(x["url"] == st["url"] for x in self.favorites):
            self._popup_msg("收藏", "此電台已在「我的收藏」中。")
            return
        self.favorites.append(st)
        self._save_json(self._fav_path(), self.favorites)
        self._set_status(f"已收藏：{st['name']}")

    def rename_favorite(self):
        if not (0 <= self.selected_index < len(self.stations)):
            self._popup_msg("修改名稱", "請先選擇一個收藏電台。")
            return
        target = self.stations[self.selected_index]
        match_idx = next((i for i, x in enumerate(self.favorites) if x["url"] == target["url"]), None)
        if match_idx is None:
            self._popup_msg("修改名稱", "此電台不在「我的收藏」中。")
            return

        box = BoxLayout(orientation="vertical", padding=dp(10), spacing=dp(8))
        inp = TextInput(text=target["name"], multiline=False, font_size=dp(14))
        btns = BoxLayout(orientation="horizontal", spacing=dp(8), size_hint_y=None, height=dp(40))
        btn_ok = Button(text="確定", background_normal="", background_color=C_GREEN, color=(1, 1, 1, 1))
        btn_cancel = Button(text="取消", background_normal="", background_color=C_SLATE, color=(1, 1, 1, 1))
        pop = Popup(title="修改收藏名稱", content=box, size_hint=(0.85, 0.35), background_color=(1, 1, 1, 1), title_color=C_TEXT_DARK)

        def do_save(_b):
            new_name = (inp.text or "").strip()
            if not new_name:
                return
            self.favorites[match_idx]["name"] = new_name
            self._save_json(self._fav_path(), self.favorites)
            if self.current_station and self.current_station["url"] == target["url"]:
                self.current_station["name"] = new_name
                self.now_label.text = f"正在播放：{new_name}"
            if self.current_list_mode == "favorites":
                self.show_favorites()
            self._set_status(f"已修改名稱為：{new_name}")
            pop.dismiss()

        btn_ok.bind(on_release=do_save)
        btn_cancel.bind(on_release=pop.dismiss)
        btns.add_widget(btn_ok)
        btns.add_widget(btn_cancel)
        box.add_widget(inp)
        box.add_widget(btns)
        pop.open()

    def remove_favorite(self):
        if not (0 <= self.selected_index < len(self.stations)):
            self._popup_msg("刪除收藏", "請先選擇一個收藏電台。")
            return
        target = self.stations[self.selected_index]
        match_idx = next((i for i, x in enumerate(self.favorites) if x["url"] == target["url"]), None)
        if match_idx is None:
            self._popup_msg("刪除收藏", "此電台不在「我的收藏」中。")
            return
        removed = self.favorites.pop(match_idx)
        self._save_json(self._fav_path(), self.favorites)
        if self.current_list_mode == "favorites":
            self.show_favorites()
        self._set_status(f"已刪除收藏：{removed['name']}")

    def export_favorites(self):
        if not self.favorites:
            self._popup_msg("匯出收藏", "目前沒有收藏電台可匯出。")
            return
        out_path = os.path.join(self._data_dir(), f"radio_favorites_{int(time.time())}.json")
        self._save_json(out_path, {"count": len(self.favorites), "favorites": self.favorites})
        self._set_status(f"已匯出至：{out_path}")
        self._popup_msg("匯出成功", f"已匯出 {len(self.favorites)} 筆收藏至：\n{out_path}")

    def import_favorites(self):
        box = BoxLayout(orientation="vertical", padding=dp(8), spacing=dp(8))
        fc = FileChooserListView(path=self._data_dir(), filters=["*.json"])
        btns = BoxLayout(orientation="horizontal", spacing=dp(8), size_hint_y=None, height=dp(40))
        btn_imp = Button(text="匯入合併", background_normal="", background_color=C_GREEN, color=(1, 1, 1, 1))
        btn_cls = Button(text="關閉", background_normal="", background_color=C_SLATE, color=(1, 1, 1, 1))
        pop = Popup(title="選擇收藏 JSON 檔", content=box, size_hint=(0.92, 0.78), background_color=(1, 1, 1, 1), title_color=C_TEXT_DARK)

        def do_import(_b):
            if not fc.selection:
                return
            raw = self._load_json(fc.selection[0], None)
            items = raw.get("favorites") if isinstance(raw, dict) else (raw if isinstance(raw, list) else [])
            valid = [s for s in (normalize_station(x) for x in items) if s]
            existing = {x["url"] for x in self.favorites}
            added = 0
            for v in valid:
                if v["url"] not in existing:
                    existing.add(v["url"])
                    self.favorites.append(v)
                    added += 1
            self._save_json(self._fav_path(), self.favorites)
            if self.current_list_mode == "favorites":
                self.show_favorites()
            self._set_status(f"已匯入 {added} 個新電台。")
            pop.dismiss()

        btn_imp.bind(on_release=do_import)
        btn_cls.bind(on_release=pop.dismiss)
        btns.add_widget(btn_imp)
        btns.add_widget(btn_cls)
        box.add_widget(fc)
        box.add_widget(btns)
        pop.open()

    def exit_app(self):
        self.stop_playback(silent=True)
        self.stop()
        Window.close()


if __name__ == "__main__":
    RadioAndroidApp().run()