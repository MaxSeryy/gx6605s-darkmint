import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont, ImageTk
import tkinter as tk
from tkinter import ttk

BASE_DIR = Path(__file__).resolve().parent.parent
BUNDLED_FONT = BASE_DIR / "assets" / "fonts" / "OpenSans-Medium.ttf"

THEMES = {
    "Redesign (Dark Mint)": BASE_DIR / "rootfs" / "redesign" / "dvb" / "theme",
    "Stock 2018 (Original)": BASE_DIR / "rootfs" / "original" / "dvb" / "theme",
}
LOGOS = {
    "Redesign (Dark Mint)": BASE_DIR / "assets" / "logos" / "logo_3_retro_bars_sharp.jpg",
    "Stock 2018 (Original)": BASE_DIR / "assets" / "logos" / "logo_original.jpg",
}

MENU_TABS = [
    ("program", "Program", ["Channel Edit", "EPG", "Sort", "LCN"]),
    ("pic", "Picture", ["Aspect Ratio", "Resolution", "TV Format"]),
    ("search", "Search", ["Auto Search", "Manual Search", "Country", "Antenna Power"]),
    ("time", "Time", ["Time Offset", "Country Region", "Auto Standby", "Power On/Off"]),
    ("option", "Option", ["OSD Language", "Subtitle Language", "Audio Language", "Digital Audio"]),
    ("system", "System", ["Parental Guidance", "Set Password", "Restore Factory Default", "Information", "Software Update", "Network Setting"]),
    ("usb", "USB", ["Multimedia", "Photo Configure", "Movie Configure", "PVR Configure", "IPTV"]),
]

PINNED_WINDOWS = [
    "[BOOT LOGO]",
    "win_t2_main_menu",
    "wnd_channel_info",
    "wnd_channel_list",
    "win_t2_epg_list",
    "wnd_system_setting",
    "wnd_wifi",
    "wnd_iptv",
    "win_t2_searching",
    "wnd_volume_value",
    "win_file_browser",
    "win_music_view",
    "win_media_info",
    "win_pic_info",
]

CHANNEL_INFO_SAMPLES = {
    "txt_prog_bar_proname": "001  Суспільне Культура HD",
    "txt_prog_bar_ymd": "25.12.2026",
    "txt_prog_bar_hm": "20:15",
    "epg_prog_bar_cur": "19:45  Вечірній концерт",
    "epg_prog_bar_next": "21:00  Новини",
    "text_providername": "ZEONBUD",
    "text_transport": "522.0 MHz / 8M / DVB-T2",
    "text_value_strenght": "92%",
    "text_value_quality": "100%",
}

SAMPLE_CHANNELS = [
    "001  Суспільне Перший HD",
    "002  Рада HD",
    "003  1+1 Марафон",
    "004  ICTV",
    "005  Суспільне Культура",
    "006  СТБ",
    "007  ТЕТ",
    "008  Новий Канал",
    "009  Піксель",
]


def parse_color(val: str, color_map: dict, slot: int = 0):
    if not val:
        return None
    v = val.strip()
    if v.startswith("[") and v.endswith("]"):
        parts = [p.strip() for p in v[1:-1].split(",")]
        v = parts[min(slot, len(parts) - 1)]
    if v in color_map:
        v = color_map[v]
    if v.startswith("#") and len(v) == 7:
        try:
            return (int(v[1:3], 16), int(v[3:5], 16), int(v[5:7], 16))
        except ValueError:
            return None
    return None


def is_trans(rgb) -> bool:
    if rgb is None:
        return True
    r, g, b = rgb
    return (r > 240 and g < 15 and b > 240) or (r < 15 and g > 240 and b < 15)


def load_rgba_keyed(path: Path) -> Image.Image:
    im = Image.open(path).convert("RGBA")
    px = im.load()
    w, h = im.size
    for y in range(h):
        for x in range(w):
            r, g, b, _ = px[x, y]
            if (r > 240 and g < 15 and b > 240) or (r < 15 and g > 240 and b < 15):
                px[x, y] = (0, 0, 0, 0)
    return im


class ThemeRenderer:
    def __init__(self, theme_dir: Path, lang_name: str = "Ukrainian"):
        self.theme_dir = theme_dir
        self.colors = {}
        self.images = {}
        self.img_cache = {}
        self.trans = {}
        self.font_sizes = {"font_main": 26, "font_22": 16, "font_prog": 18}
        self.font_path = theme_dir / "font" / "arial.ttf"
        if not self.font_path.exists():
            self.font_path = BUNDLED_FONT
        self.fonts = {}
        self._load_font_sizes()
        self._load_colors()
        self._load_image_index()
        self.set_language(lang_name)

    def _load_font_sizes(self):
        p = self.theme_dir / "font" / "font.xml"
        if not p.exists():
            return
        try:
            txt = p.read_text(encoding="utf-8", errors="ignore")
            txt = re.sub(r'encoding=["\']GB2312["\']', 'encoding="UTF-8"', txt, flags=re.I)
            root = ET.fromstring(txt)
            for el in root.findall("font"):
                n = (el.findtext("name") or "").strip()
                s = (el.findtext("size") or "").strip()
                if n and s.isdigit():
                    self.font_sizes[n] = int(s)
        except Exception:
            pass

    def get_font(self, font_name: str = ""):
        size = self.font_sizes.get(font_name, self.font_sizes.get("font_prog", 18))
        if size not in self.fonts:
            try:
                self.fonts[size] = ImageFont.truetype(str(self.font_path), size)
            except Exception:
                self.fonts[size] = ImageFont.load_default()
        return self.fonts[size]

    def _load_colors(self):
        p = self.theme_dir / "color" / "color.xml"
        if not p.exists():
            return
        try:
            root = ET.parse(p).getroot()
            for el in root.findall("color"):
                if "name" in el.attrib and el.text:
                    self.colors[el.attrib["name"].strip()] = el.text.strip()
        except Exception:
            pass

    def _load_image_index(self):
        p = self.theme_dir / "image" / "image.xml"
        if not p.exists():
            return
        txt = p.read_text(encoding="latin-1", errors="ignore")
        for m in re.finditer(r'<image\s+id=\s*"([^"]+)"\s*>([^<]+)</image>', txt):
            self.images[m.group(1).strip()] = self.theme_dir / "image" / m.group(2).strip()

    def set_language(self, lang_name: str):
        self.trans = {}
        p = self.theme_dir / "language" / f"{lang_name}.xml"
        if not p.exists():
            return
        try:
            root = ET.parse(p).getroot()
            for el in root.findall("tran"):
                if "id" in el.attrib:
                    self.trans[el.attrib["id"]] = el.text or ""
        except Exception:
            txt = p.read_text(encoding="utf-8", errors="ignore")
            for m in re.finditer(r'<tran\s+id="([^"]+)"\s*>([^<]*)</tran>', txt):
                self.trans[m.group(1)] = m.group(2)

    def tr(self, s: str) -> str:
        if not s:
            return ""
        return self.trans.get(s, s)

    def get_img(self, name: str):
        if not name:
            return None
        name = name.strip()
        if name in self.img_cache:
            return self.img_cache[name]
        p = self.images.get(name)
        if p and p.exists():
            try:
                im = load_rgba_keyed(p)
                self.img_cache[name] = im
                return im
            except Exception:
                pass
        self.img_cache[name] = None
        return None

    def list_windows(self):
        wdir = self.theme_dir / "widget"
        names = sorted(f.stem for f in wdir.glob("*.xml") if f.stem != "widget")
        pinned = [w for w in PINNED_WINDOWS if w == "[BOOT LOGO]" or w in names]
        rest = [w for w in names if w not in pinned]
        return pinned + rest

    def render_9slice(self, canvas: Image.Image, x: int, y: int, w: int, h: int, props: dict):
        bc = parse_color(props.get("backcolor", ""), self.colors)
        lt = self.get_img(props.get("lt_img", ""))
        rt = self.get_img(props.get("rt_img", ""))
        lb = self.get_img(props.get("lb_img", ""))
        rb = self.get_img(props.get("rb_img", ""))
        l = self.get_img(props.get("l_img", ""))
        r = self.get_img(props.get("r_img", ""))
        t = self.get_img(props.get("t_img", ""))
        b = self.get_img(props.get("b_img", ""))

        lw = lt.width if lt else (l.width if l else 0)
        rw = rt.width if rt else (r.width if r else 0)
        th = lt.height if lt else (t.height if t else 0)
        bh = lb.height if lb else (b.height if b else 0)

        if bc and not is_trans(bc):
            d = ImageDraw.Draw(canvas)
            ix1 = x + (lw if (lt or l) else 0)
            iy1 = y + (th if (lt or t) else 0)
            ix2 = x + w - (rw if (rt or r) else 0)
            iy2 = y + h - (bh if (lb or b) else 0)
            if ix2 > ix1 and iy2 > iy1:
                d.rectangle([ix1, iy1, ix2, iy2], fill=bc + (255,))

        def paste_tile(im, px, py, tw, th_):
            if im is None or tw <= 0 or th_ <= 0:
                return
            resized = im.resize((tw, th_), Image.Resampling.NEAREST)
            canvas.alpha_composite(resized, (px, py))

        mid_w = max(0, w - lw - rw)
        mid_h = max(0, h - th - bh)
        if t and mid_w > 0:
            paste_tile(t, x + lw, y, mid_w, t.height)
        if b and mid_w > 0:
            paste_tile(b, x + lw, y + h - b.height, mid_w, b.height)
        if l and mid_h > 0:
            paste_tile(l, x, y + th, l.width, mid_h)
        if r and mid_h > 0:
            paste_tile(r, x + w - r.width, y + th, r.width, mid_h)
        if lt:
            canvas.alpha_composite(lt, (x, y))
        if rt:
            canvas.alpha_composite(rt, (x + w - rt.width, y))
        if lb:
            canvas.alpha_composite(lb, (x, y + h - lb.height))
        if rb:
            canvas.alpha_composite(rb, (x + w - rb.width, y + h - rb.height))

    def render_window(self, win_name: str, menu_tab: int = 0, menu_row: int = 0, show_bg: bool = True) -> Image.Image:
        canvas = Image.new("RGBA", (1024, 576), (12, 14, 18, 255))
        if show_bg:
            bg_path = self.theme_dir / "image" / "bg.jpg"
            if bg_path.exists():
                bg = Image.open(bg_path).convert("RGBA").resize((1024, 576))
                canvas.alpha_composite(bg, (0, 0))

        wpath = self.theme_dir / "widget" / f"{win_name}.xml"
        if not wpath.exists():
            return canvas.convert("RGB")

        try:
            raw_txt = wpath.read_text(encoding="utf-8", errors="ignore")
            raw_txt = re.sub(r'encoding=["\']GB2312["\']', 'encoding="UTF-8"', raw_txt, flags=re.I)
            raw_txt = re.sub(r'("[^"]*")([a-zA-Z_][a-zA-Z0-9_:-]*=)', r"\1 \2", raw_txt)
            root = ET.fromstring(raw_txt)
        except Exception as e:
            d = ImageDraw.Draw(canvas)
            d.text((40, 40), f"XML parse error in {win_name}.xml: {e}", fill=(255, 100, 100, 255))
            return canvas.convert("RGB")

        def parse_props(el):
            props = {}
            pel = el.find("property")
            if pel is not None:
                for ch in pel:
                    props[ch.tag] = (ch.text or "").strip()
            return props

        def parse_rect(s: str):
            m = re.findall(r"-?\d+", s or "")
            if len(m) == 4:
                return tuple(int(v) for v in m)
            return (0, 0, 0, 0)

        def draw_widget(el, ox: int, oy: int):
            wclass = el.attrib.get("class", "")
            wname = el.attrib.get("name", "")
            props = parse_props(el)
            if props.get("state") == "hide":
                return
            rx, ry, rw, rh = parse_rect(props.get("rect", "[0,0,0,0]"))
            x, y = ox + rx, oy + ry

            if wclass == "image":
                mode = props.get("mode", "single")
                if mode == "multiple":
                    self.render_9slice(canvas, x, y, rw, rh, props)
                else:
                    img_name = props.get("img", "")
                    if win_name == "win_t2_main_menu" and wname.startswith("win_t2_main_menu_title_"):
                        tab_key = MENU_TABS[menu_tab][0]
                        if (tab_key == "pic" and wname.endswith("_picture")) or wname.endswith(f"_{tab_key}"):
                            img_name = img_name.replace("_unfocus.bmp", "_focus.bmp")
                    im = self.get_img(img_name)
                    if im:
                        if rw > 0 and rh > 0 and im.size != (rw, rh):
                            im = im.resize((rw, rh), Image.Resampling.BILINEAR)
                        canvas.alpha_composite(im, (x, y))
                    else:
                        bc = parse_color(props.get("backcolor", ""), self.colors)
                        if bc and not is_trans(bc) and rw > 0 and rh > 0:
                            ImageDraw.Draw(canvas).rectangle([x, y, x + rw, y + rh], fill=bc + (255,))

            elif wclass == "button":
                im = self.get_img(props.get("unfocus_img", "") or props.get("focus_img", ""))
                if im:
                    if rw > 0 and rh > 0 and im.size != (rw, rh):
                        im = im.resize((rw, rh), Image.Resampling.BILINEAR)
                    canvas.alpha_composite(im, (x, y))
                else:
                    bc = parse_color(props.get("backcolor", ""), self.colors)
                    if bc and not is_trans(bc) and rw > 0 and rh > 0:
                        ImageDraw.Draw(canvas).rectangle([x, y, x + rw, y + rh], fill=bc + (255,))
                txt = self.tr(props.get("string", ""))
                if txt and rw > 0 and rh > 0:
                    fc = parse_color(props.get("forecolor", ""), self.colors) or (244, 244, 244)
                    fnt = self.get_font(props.get("font", "font_prog"))
                    ImageDraw.Draw(canvas).text((x + rw // 2, y + rh // 2), txt, font=fnt, fill=fc + (255,), anchor="mm")

            elif wclass in ("text", "edit", "combobox"):
                bc = parse_color(props.get("backcolor", ""), self.colors)
                if bc and not is_trans(bc) and rw > 0 and rh > 0:
                    ImageDraw.Draw(canvas).rectangle([x, y, x + rw, y + rh], fill=bc + (255,))
                txt = self.tr(props.get("string", ""))
                if win_name == "win_t2_main_menu" and wname == "txt_t2_main_menu_title":
                    txt = self.tr(MENU_TABS[menu_tab][1])
                elif win_name == "wnd_channel_info" and not txt and wname in CHANNEL_INFO_SAMPLES:
                    txt = CHANNEL_INFO_SAMPLES[wname]
                elif win_name == "wnd_channel_list" and wname == "cmb_channel_list_group" and not txt:
                    txt = self.tr("All TV")
                if txt and rw > 0 and rh > 0:
                    fc = parse_color(props.get("forecolor", ""), self.colors) or (244, 244, 244)
                    fnt = self.get_font(props.get("font", ""))
                    align = props.get("alignment", "hcentre|vcentre")
                    d = ImageDraw.Draw(canvas)
                    if "left" in align:
                        d.text((x + 6, y + rh // 2), txt, font=fnt, fill=fc + (255,), anchor="lm")
                    elif "right" in align:
                        d.text((x + rw - 6, y + rh // 2), txt, font=fnt, fill=fc + (255,), anchor="rm")
                    else:
                        d.text((x + rw // 2, y + rh // 2), txt, font=fnt, fill=fc + (255,), anchor="mm")

            elif wclass == "listview":
                item_rect = parse_rect(props.get("item_rect", "[0,0,400,36]"))
                ih = item_rect[3] or 36
                iw = item_rect[2] or rw
                ibc_even = parse_color(props.get("item_back_color", ""), self.colors, slot=0)
                ibc_odd = parse_color(props.get("item_back_color", ""), self.colors, slot=1) or ibc_even
                ifc_unfoc = parse_color(props.get("item_fore_color", ""), self.colors, slot=0) or (226, 232, 240)
                ifc_foc = parse_color(props.get("item_fore_color", ""), self.colors, slot=1) or (255, 255, 255)
                foc_im = self.get_img(props.get("focus_img", ""))
                interval = int(props.get("interval", "0") or 0)
                step_h = ih + interval
                rows_count = max(1, rh // max(1, step_h))

                if win_name == "win_t2_main_menu" and wname == "win_t2_main_menu_list":
                    sample_items = [self.tr(s) for s in MENU_TABS[menu_tab][2]]
                    active_idx = menu_row % max(1, len(sample_items))
                elif "channel" in wname or "prog_list" in wname:
                    sample_items = SAMPLE_CHANNELS[:rows_count]
                    active_idx = menu_row % max(1, len(sample_items))
                else:
                    sample_items = [f"0{i + 1}   Sample Entry {i + 1}" for i in range(rows_count)]
                    active_idx = 0

                d = ImageDraw.Draw(canvas)
                fnt = self.get_font(props.get("font", "font_prog"))
                for idx in range(min(rows_count, len(sample_items))):
                    ry_i = y + idx * step_h
                    row_bg = ibc_even if (idx % 2 == 0) else ibc_odd
                    if idx == active_idx and foc_im:
                        im = foc_im.resize((iw, ih), Image.Resampling.BILINEAR)
                        canvas.alpha_composite(im, (x, ry_i))
                    elif row_bg and not is_trans(row_bg):
                        d.rectangle([x, ry_i, x + iw, ry_i + ih - 1], fill=row_bg + (255,))
                    fg = ifc_foc if idx == active_idx else ifc_unfoc
                    d.text((x + 16, ry_i + ih // 2), sample_items[idx], font=fnt, fill=fg + (255,), anchor="lm")
                return

            elif wclass == "progbar":
                if rw > 0 and rh > 0:
                    ratio = 0.92 if "strenght" in wname else (1.0 if "quality" in wname else 0.62)
                    fill_w = max(12, int(rw * ratio))
                    bl = self.get_img(props.get("back_image_l", ""))
                    bm = self.get_img(props.get("back_image_m", ""))
                    br = self.get_img(props.get("back_image_r", ""))
                    fl = self.get_img(props.get("fore_image_l", ""))
                    fm = self.get_img(props.get("fore_image_m", ""))
                    fr = self.get_img(props.get("fore_image_r", ""))
                    if bl and bm and br:
                        canvas.alpha_composite(bl.resize((bl.width, rh), Image.Resampling.NEAREST), (x, y))
                        mid = max(0, rw - bl.width - br.width)
                        if mid > 0:
                            canvas.alpha_composite(bm.resize((mid, rh), Image.Resampling.NEAREST), (x + bl.width, y))
                        canvas.alpha_composite(br.resize((br.width, rh), Image.Resampling.NEAREST), (x + rw - br.width, y))
                    else:
                        bc = parse_color(props.get("backcolor", ""), self.colors) or (28, 32, 40)
                        ImageDraw.Draw(canvas).rectangle([x, y, x + rw, y + rh], fill=bc + (255,))
                    if fl and fm and fr and fill_w >= fl.width + fr.width:
                        canvas.alpha_composite(fl.resize((fl.width, rh), Image.Resampling.NEAREST), (x, y))
                        fmid = max(0, fill_w - fl.width - fr.width)
                        if fmid > 0:
                            canvas.alpha_composite(fm.resize((fmid, rh), Image.Resampling.NEAREST), (x + fl.width, y))
                        canvas.alpha_composite(fr.resize((fr.width, rh), Image.Resampling.NEAREST), (x + fill_w - fr.width, y))
                    else:
                        fc = parse_color(props.get("forecolor", ""), self.colors) or (45, 212, 191)
                        if fc == (0, 0, 0):
                            fc = (45, 212, 191)
                        ImageDraw.Draw(canvas).rectangle([x, y, x + fill_w, y + rh], fill=fc + (255,))

            ch_el = el.find("children")
            if ch_el is not None:
                for child in ch_el:
                    draw_widget(child, x, y)

        draw_widget(root, 0, 0)
        return canvas.convert("RGB")


class PreviewApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("T2box UI Previewer (GX6605S)")
        self.configure(bg="#111318")
        self.geometry("1280x660")

        self.theme_var = tk.StringVar(value="Redesign (Dark Mint)")
        self.lang_var = tk.StringVar(value="Ukrainian")
        self.bg_var = tk.BooleanVar(value=True)
        self.menu_tab = 0
        self.menu_row = 0
        self.cur_window = "win_t2_main_menu"

        self.renderer = ThemeRenderer(THEMES[self.theme_var.get()], self.lang_var.get())
        self._build_ui()
        self._populate_windows()
        self._render()

        self.bind("<Left>", lambda e: self._move_tab(-1))
        self.bind("<Right>", lambda e: self._move_tab(1))
        self.bind("<Up>", lambda e: self._move_row(-1))
        self.bind("<Down>", lambda e: self._move_row(1))

    def _build_ui(self):
        top = tk.Frame(self, bg="#181B20", padx=10, pady=8)
        top.pack(fill=tk.X)

        tk.Label(top, text="Theme:", fg="#E2E8F0", bg="#181B20").pack(side=tk.LEFT, padx=(0, 4))
        cb_theme = ttk.Combobox(top, textvariable=self.theme_var, values=list(THEMES.keys()), state="readonly", width=24)
        cb_theme.pack(side=tk.LEFT, padx=(0, 12))
        cb_theme.bind("<<ComboboxSelected>>", lambda e: self._reload_theme())

        tk.Label(top, text="Language:", fg="#E2E8F0", bg="#181B20").pack(side=tk.LEFT, padx=(0, 4))
        cb_lang = ttk.Combobox(top, textvariable=self.lang_var, values=["Ukrainian", "English", "Russian"], state="readonly", width=12)
        cb_lang.pack(side=tk.LEFT, padx=(0, 12))
        cb_lang.bind("<<ComboboxSelected>>", lambda e: self._change_lang())

        tk.Checkbutton(
            top, text="Background (bg.jpg)", variable=self.bg_var, command=self._render,
            fg="#E2E8F0", bg="#181B20", selectcolor="#111318", activebackground="#181B20", activeforeground="#FFFFFF"
        ).pack(side=tk.LEFT, padx=(0, 12))

        tk.Button(
            top, text="Reload", command=self._reload_theme,
            bg="#143834", fg="#5EEAD4", relief=tk.FLAT, padx=10
        ).pack(side=tk.LEFT, padx=(0, 12))

        tk.Label(
            top, text="Arrows Left/Right: menu tabs   Up/Down: list focus",
            fg="#94A3B8", bg="#181B20"
        ).pack(side=tk.RIGHT)

        body = tk.Frame(self, bg="#111318")
        body.pack(fill=tk.BOTH, expand=True)

        left = tk.Frame(body, bg="#14171D", width=230)
        left.pack(side=tk.LEFT, fill=tk.Y)
        left.pack_propagate(False)

        self.listbox = tk.Listbox(
            left, bg="#14171D", fg="#CBD5E1", selectbackground="#143834",
            selectforeground="#5EEAD4", borderwidth=0, highlightthickness=0, font=("Consolas", 10)
        )
        sb = tk.Scrollbar(left, command=self.listbox.yview)
        self.listbox.configure(yscrollcommand=sb.set)
        sb.pack(side=tk.RIGHT, fill=tk.Y)
        self.listbox.pack(fill=tk.BOTH, expand=True, padx=4, pady=4)
        self.listbox.bind("<<ListboxSelect>>", self._on_select)

        right = tk.Frame(body, bg="#0B0D11")
        right.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        self.img_label = tk.Label(right, bg="#0B0D11")
        self.img_label.pack(expand=True)

    def _populate_windows(self):
        self.listbox.delete(0, tk.END)
        wins = self.renderer.list_windows()
        for w in wins:
            self.listbox.insert(tk.END, w)
        if self.cur_window in wins:
            idx = wins.index(self.cur_window)
            self.listbox.selection_set(idx)
            self.listbox.see(idx)

    def _reload_theme(self):
        self.renderer = ThemeRenderer(THEMES[self.theme_var.get()], self.lang_var.get())
        self._populate_windows()
        self._render()

    def _change_lang(self):
        self.renderer.set_language(self.lang_var.get())
        self._render()

    def _on_select(self, _event):
        sel = self.listbox.curselection()
        if sel:
            self.cur_window = self.listbox.get(sel[0])
            self._render()

    def _move_tab(self, delta: int):
        if self.cur_window == "win_t2_main_menu":
            self.menu_tab = (self.menu_tab + delta) % len(MENU_TABS)
            self.menu_row = 0
            self._render()

    def _move_row(self, delta: int):
        if self.cur_window in ("win_t2_main_menu", "wnd_channel_list", "win_t2_epg_list"):
            self.menu_row += delta
            self._render()

    def _render(self):
        if self.cur_window == "[BOOT LOGO]":
            lp = LOGOS[self.theme_var.get()]
            im = Image.open(lp).convert("RGB").resize((1024, 576), Image.Resampling.LANCZOS)
        else:
            im = self.renderer.render_window(self.cur_window, self.menu_tab, self.menu_row, self.bg_var.get())
        self._tk_img = ImageTk.PhotoImage(im)
        self.img_label.configure(image=self._tk_img)


if __name__ == "__main__":
    if "--render-sample" in sys.argv:
        r = ThemeRenderer(THEMES["Redesign (Dark Mint)"], "Ukrainian")
        out_dir = BASE_DIR / "assets" / "previews"
        out_dir.mkdir(parents=True, exist_ok=True)
        samples = [
            ("win_t2_main_menu", "main_menu_preview.png", True),
            ("wnd_channel_info", "wnd_channel_info_real.png", False),
            ("wnd_channel_list", "wnd_channel_list_preview.png", False),
            ("win_t2_epg_list", "win_t2_epg_list_preview.png", True),
        ]
        for wname, fname, bg in samples:
            p = out_dir / fname
            r.render_window(wname, menu_tab=0, menu_row=0, show_bg=bg).save(p)
            print("Rendered sample:", p)
    else:
        PreviewApp().mainloop()
