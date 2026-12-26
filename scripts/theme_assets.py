import math
import struct
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

BASE_DIR = Path(__file__).resolve().parent.parent
FONT_MED = BASE_DIR / "assets" / "fonts" / "OpenSans-Medium.ttf"
FONT_BOLD = BASE_DIR / "assets" / "fonts" / "OpenSans-Bold.ttf"

# Theme palette: Dark Graphite + Mint/Teal
BG_WIN = (24, 27, 32)       # #181B20 main window body
BG_BAR = (17, 19, 24)       # #111318 top/bottom bars
BG_CARD = (28, 32, 40)      # #1C2028 subtle card
BORDER_SUB = (46, 52, 64)   # #2E3440 subtle border
BORDER_IN = (36, 41, 51)    # #242933 inner border
MINT = (45, 212, 191)       # #2DD4BF primary accent
MINT_SOFT = (94, 234, 212)  # #5EEAD4 highlight
TEAL_BG = (20, 56, 52)      # #143834 focused button/card fill
ICON_MUTED = (130, 140, 156)
ICON_BRIGHT = (240, 246, 248)
MAG_KEY = (255, 0, 255)     # #FF00FF gui_trans


def save_bmp_rgb565(img: Image.Image, path: Path) -> None:
    """Save RGB image as exact 16-bit RGB565 BI_BITFIELDS BMP (stock GoXceed format)."""
    rgb = img.convert("RGB")
    w, h = rgb.size
    px = rgb.load()
    row_bytes = w * 2
    pad = (4 - (row_bytes & 3)) & 3
    data = bytearray()
    for y in range(h - 1, -1, -1):
        for x in range(w):
            r, g, b = px[x, y]
            val = ((r >> 3) << 11) | ((g >> 2) << 5) | (b >> 3)
            data.append(val & 0xFF)
            data.append((val >> 8) & 0xFF)
        if pad:
            data.extend(b"\x00" * pad)

    bfOffBits = 70
    bfSize = bfOffBits + len(data)
    hdr = struct.pack("<2sIHHI", b"BM", bfSize, 0, 0, bfOffBits) + struct.pack(
        "<IiiHHIIiiIIIIII",
        56, w, h, 1, 16, 3, len(data), 0, 0, 0, 0,
        0x0000F800, 0x000007E0, 0x0000001F, 0x00000000,
    )
    path.write_bytes(hdr + data)


def radial_bg(w: int, h: int, c_center, c_edge) -> Image.Image:
    sw, sh = 180, max(100, int(180 * h / w))
    small = Image.new("RGB", (sw, sh))
    spx = small.load()
    scx, scy = sw / 2, sh / 2
    smax = math.hypot(scx, scy)
    for y in range(sh):
        for x in range(sw):
            t = min(1.0, math.hypot(x - scx, y - scy) / smax)
            t = t * t
            spx[x, y] = (
                int(c_center[0] * (1 - t) + c_edge[0] * t),
                int(c_center[1] * (1 - t) + c_edge[1] * t),
                int(c_center[2] * (1 - t) + c_edge[2] * t),
            )
    return small.resize((w, h), Image.Resampling.BICUBIC)


def build_sharp_logo3(logo_out: Path) -> bytes:
    """Sharper, bolder version of logo #3 using bundled open-source OpenSans."""
    W, H = 1440, 1152
    img = radial_bg(W, H, (28, 31, 38), (13, 15, 19))
    d = ImageDraw.Draw(img)
    colors = [
        (236, 240, 244),
        (242, 204, 78),
        (45, 212, 191),
        (92, 206, 136),
        (198, 116, 218),
        (232, 98, 98),
        (86, 144, 232),
    ]
    bar_w, bar_h, gap = 76, 24, 18
    total_w = len(colors) * bar_w + (len(colors) - 1) * gap
    sx = (W - total_w) // 2
    sy = 420
    for i, c in enumerate(colors):
        x0 = sx + i * (bar_w + gap)
        d.rounded_rectangle([x0, sy, x0 + bar_w, sy + bar_h], radius=12, fill=c)

    f_t = ImageFont.truetype(str(FONT_BOLD), 160)
    f_s = ImageFont.truetype(str(FONT_MED), 34)
    d.text((W // 2, 565), "T2", font=f_t, fill=(246, 248, 250), anchor="mm")
    d.text((W // 2, 682), "DIGITAL   TV", font=f_s, fill=(148, 158, 172), anchor="mm")

    im = img.resize((720, 576), Image.Resampling.LANCZOS).convert("RGB")
    logo_out.parent.mkdir(parents=True, exist_ok=True)
    im.save(logo_out, format="JPEG", quality=92, subsampling=0, progressive=False, optimize=False)
    return logo_out.read_bytes()


def draw_focus_button(w: int, h: int, has_mag: bool) -> Image.Image:
    bg = MAG_KEY if has_mag else BG_WIN
    img = Image.new("RGB", (w, h), bg)
    d = ImageDraw.Draw(img)
    r = 6 if has_mag else 0
    if r > 0:
        d.rounded_rectangle([0, 0, w - 1, h - 1], radius=r, fill=TEAL_BG, outline=MINT, width=1)
    else:
        d.rectangle([0, 0, w - 1, h - 1], fill=TEAL_BG, outline=MINT, width=1)
    if w >= 160:
        d.rectangle([2, 4, 5, h - 5], fill=MINT)
    return img


def draw_arrow(w: int, h: int, direction: str) -> Image.Image:
    img = Image.new("RGB", (w, h), MAG_KEY)
    d = ImageDraw.Draw(img)
    if direction == "u":
        pts = [(w // 2, 1), (w - 2, h - 2), (1, h - 2)]
    elif direction == "d":
        pts = [(1, 1), (w - 2, 1), (w // 2, h - 2)]
    elif direction == "l":
        pts = [(1, h // 2), (w - 2, 1), (w - 2, h - 2)]
    else:
        pts = [(1, 1), (w - 2, h // 2), (1, h - 2)]
    d.polygon(pts, fill=MINT_SOFT)
    return img


def draw_kb_keycap(w: int, h: int, action: str, focused: bool) -> Image.Image:
    """Vector-drawn keyboard action keycaps (left, right, enter) — zero missing font glyphs."""
    img = Image.new("RGB", (w, h), MAG_KEY)
    d = ImageDraw.Draw(img)
    fill = TEAL_BG if focused else (32, 38, 48)
    bdr = MINT if focused else (70, 80, 96)
    fg = MINT_SOFT if focused else (226, 232, 240)
    d.rounded_rectangle([0, 0, w - 1, h - 1], radius=5, fill=fill, outline=bdr, width=1)
    cx, cy = w // 2, h // 2
    if action == "left":
        d.line([(cx - 7, cy), (cx + 8, cy)], fill=fg, width=2)
        d.polygon([(cx - 9, cy), (cx - 2, cy - 5), (cx - 2, cy + 5)], fill=fg)
    elif action == "right":
        d.line([(cx - 8, cy), (cx + 7, cy)], fill=fg, width=2)
        d.polygon([(cx + 9, cy), (cx + 2, cy - 5), (cx + 2, cy + 5)], fill=fg)
    else:  # enter / return corner arrow
        d.line([(cx + 7, cy - 5), (cx + 7, cy + 2), (cx - 5, cy + 2)], fill=fg, width=2)
        d.polygon([(cx - 8, cy + 2), (cx - 2, cy - 3), (cx - 2, cy + 7)], fill=fg)
    return img


def draw_keycap(w: int, h: int, label: str, accent: bool = False) -> Image.Image:
    img = Image.new("RGB", (w, h), MAG_KEY)
    d = ImageDraw.Draw(img)
    fill = TEAL_BG if accent else (32, 38, 48)
    bdr = MINT if accent else (70, 80, 96)
    fg = MINT_SOFT if accent else (226, 232, 240)
    d.rounded_rectangle([0, 0, w - 1, h - 1], radius=5, fill=fill, outline=bdr, width=1)
    if label:
        fsize = 11 if len(label) <= 4 else 9
        fnt = ImageFont.truetype(str(FONT_BOLD), fsize)
        d.text((w // 2, h // 2), label, font=fnt, fill=fg, anchor="mm")
    return img


def draw_frame_tiles(out_dir: Path, in_dir: Path) -> None:
    def out_tile(w, h, corner=None, edge=None, use_mag=False):
        img = Image.new("RGB", (w, h), MAG_KEY if use_mag else BG_WIN)
        d = ImageDraw.Draw(img)
        if corner:
            rad = 10
            if corner == "lu":
                d.rounded_rectangle([0, 0, w * 2, h * 2], radius=rad, fill=BG_WIN, outline=BORDER_SUB, width=2)
            elif corner == "ru":
                d.rounded_rectangle([-w, 0, w - 1, h * 2], radius=rad, fill=BG_WIN, outline=BORDER_SUB, width=2)
            elif corner == "lb":
                d.rounded_rectangle([0, -h, w * 2, h - 1], radius=rad, fill=BG_WIN, outline=BORDER_SUB, width=2)
            elif corner == "rb":
                d.rounded_rectangle([-w, -h, w - 1, h - 1], radius=rad, fill=BG_WIN, outline=BORDER_SUB, width=2)
        elif edge == "u":
            d.rectangle([0, 0, w - 1, 1], fill=BORDER_SUB)
        elif edge == "b":
            d.rectangle([0, h - 2, w - 1, h - 1], fill=BORDER_SUB)
        elif edge == "l":
            d.rectangle([0, 0, 1, h - 1], fill=BORDER_SUB)
        elif edge == "r":
            d.rectangle([w - 2, 0, w - 1, h - 1], fill=BORDER_SUB)
        return img

    for name, (w, h, c, e, m) in {
        "T2_win1_u_m.bmp": (20, 19, None, "u", False),
        "T2_win1_b_m.bmp": (20, 20, None, "b", False),
        "T2_win1_l_m.bmp": (20, 20, None, "l", False),
        "T2_win1_r_m.bmp": (20, 20, None, "r", False),
        "T2_win1_l_u.bmp": (20, 19, "lu", None, True),
        "T2_win1_l_u_gui.bmp": (20, 19, "lu", None, True),
        "T2_win1_r_u.bmp": (20, 19, "ru", None, True),
        "T2_win1_r_u_gui.bmp": (20, 19, "ru", None, True),
        "T2_win1_l_b.bmp": (20, 20, "lb", None, True),
        "T2_win1_l_b_gui.bmp": (20, 20, "lb", None, True),
        "T2_win1_r_b.bmp": (20, 20, "rb", None, True),
        "T2_win1_r_b_gui.bmp": (20, 20, "rb", None, True),
    }.items():
        p = out_dir / name
        if p.exists():
            save_bmp_rgb565(out_tile(w, h, c, e, m), p)

    def in_tile(w, h, corner=None, edge=None, use_mag=False):
        img = Image.new("RGB", (w, h), MAG_KEY if use_mag else BG_BAR)
        d = ImageDraw.Draw(img)
        if corner:
            rad = 6
            if corner == "lu":
                d.rounded_rectangle([0, 0, w * 2, h * 2], radius=rad, fill=BG_BAR, outline=BORDER_IN, width=1)
            elif corner == "ru":
                d.rounded_rectangle([-w, 0, w - 1, h * 2], radius=rad, fill=BG_BAR, outline=BORDER_IN, width=1)
            elif corner == "lb":
                d.rounded_rectangle([0, -h, w * 2, h - 1], radius=rad, fill=BG_BAR, outline=BORDER_IN, width=1)
            elif corner == "rb":
                d.rounded_rectangle([-w, -h, w - 1, h - 1], radius=rad, fill=BG_BAR, outline=BORDER_IN, width=1)
        elif edge == "u":
            d.line([(0, 0), (w - 1, 0)], fill=BORDER_IN, width=1)
        elif edge == "b":
            d.line([(0, h - 1), (w - 1, h - 1)], fill=BORDER_IN, width=1)
        elif edge == "l":
            d.line([(0, 0), (0, h - 1)], fill=BORDER_IN, width=1)
        elif edge == "r":
            d.line([(w - 1, 0), (w - 1, h - 1)], fill=BORDER_IN, width=1)
        return img

    for name, (w, h, c, e, m) in {
        "T2_win2_u_m.bmp": (12, 12, None, "u", False),
        "T2_win2_b_m.bmp": (12, 12, None, "b", False),
        "T2_win2_l_m.bmp": (12, 12, None, "l", False),
        "T2_win2_r_m.bmp": (12, 12, None, "r", False),
        "T2_win2_l_u.bmp": (12, 12, "lu", None, True),
        "T2_win2_r_u.bmp": (12, 12, "ru", None, True),
        "T2_win2_l_b.bmp": (12, 12, "lb", None, True),
        "T2_win2_r_b.bmp": (12, 12, "rb", None, True),
    }.items():
        p = in_dir / name
        if p.exists():
            save_bmp_rgb565(in_tile(w, h, c, e, m), p)


def draw_mainmenu_icon(kind: str, focused: bool) -> Image.Image:
    W, H = 224, 274
    img = Image.new("RGB", (W, H), BG_BAR)
    d = ImageDraw.Draw(img)
    d.rectangle([0, H - 4, W - 1, H - 1], fill=BORDER_SUB)

    card_rect = [24, 34, W - 24, H - 52]
    if focused:
        d.rounded_rectangle(card_rect, radius=28, fill=TEAL_BG, outline=MINT, width=5)
        d.rounded_rectangle([W // 2 - 34, H - 30, W // 2 + 34, H - 18], radius=6, fill=MINT)
        fg = ICON_BRIGHT
        acc = MINT_SOFT
    else:
        d.rounded_rectangle(card_rect, radius=28, fill=BG_CARD, outline=BORDER_IN, width=3)
        fg = ICON_MUTED
        acc = ICON_MUTED

    cx, cy = W // 2, (card_rect[1] + card_rect[3]) // 2
    lw = 7

    if kind == "program":
        d.rounded_rectangle([cx - 48, cy - 34, cx + 48, cy + 26], radius=12, outline=fg, width=lw)
        d.line([(cx - 22, cy + 40), (cx + 22, cy + 40)], fill=fg, width=lw)
        d.line([(cx, cy + 26), (cx, cy + 40)], fill=fg, width=lw)
        d.polygon([(cx - 10, cy - 16), (cx - 10, cy + 10), (cx + 16, cy - 3)], fill=acc)
    elif kind == "pic":
        d.rounded_rectangle([cx - 46, cy - 36, cx + 46, cy + 36], radius=12, outline=fg, width=lw)
        d.ellipse([cx - 28, cy - 22, cx - 12, cy - 6], fill=acc)
        d.polygon([(cx - 34, cy + 24), (cx - 8, cy - 4), (cx + 12, cy + 16), (cx + 26, cy + 2), (cx + 36, cy + 24)], fill=fg)
    elif kind == "search":
        d.ellipse([cx - 38, cy - 38, cx + 18, cy + 18], outline=fg, width=lw)
        d.line([(cx + 10, cy + 10), (cx + 38, cy + 38)], fill=acc, width=10)
    elif kind == "time":
        d.ellipse([cx - 42, cy - 42, cx + 42, cy + 42], outline=fg, width=lw)
        d.line([(cx, cy), (cx, cy - 24)], fill=acc, width=lw)
        d.line([(cx, cy), (cx + 20, cy + 10)], fill=fg, width=lw)
        d.ellipse([cx - 5, cy - 5, cx + 5, cy + 5], fill=acc)
    elif kind == "option":
        for dy, kx in [(-26, -16), (0, 18), (26, -6)]:
            d.line([(cx - 42, cy + dy), (cx + 42, cy + dy)], fill=fg, width=6)
            d.ellipse([cx + kx - 11, cy + dy - 11, cx + kx + 11, cy + dy + 11], fill=acc)
    elif kind == "system":
        r_out, r_in = 34, 15
        for ang in range(0, 360, 45):
            rad = math.radians(ang)
            d.line([
                (cx + int(math.cos(rad) * 26), cy + int(math.sin(rad) * 26)),
                (cx + int(math.cos(rad) * 44), cy + int(math.sin(rad) * 44)),
            ], fill=fg, width=12)
        d.ellipse([cx - r_out, cy - r_out, cx + r_out, cy + r_out], fill=fg)
        d.ellipse([cx - r_in, cy - r_in, cx + r_in, cy + r_in], fill=TEAL_BG if focused else BG_CARD, outline=acc, width=5)
    elif kind == "usb":
        d.line([(cx, cy + 38), (cx, cy - 32)], fill=fg, width=lw)
        d.polygon([(cx, cy - 44), (cx - 12, cy - 26), (cx + 12, cy - 26)], fill=acc)
        d.line([(cx, cy + 14), (cx - 26, cy - 6), (cx - 26, cy - 18)], fill=fg, width=6)
        d.ellipse([cx - 35, cy - 32, cx - 17, cy - 14], fill=acc)
        d.line([(cx, cy + 4), (cx + 26, cy - 14), (cx + 26, cy - 24)], fill=fg, width=6)
        d.rectangle([cx + 18, cy - 36, cx + 34, cy - 20], fill=acc)
        d.ellipse([cx - 11, cy + 28, cx + 11, cy + 50], fill=fg)

    return img.resize((112, 137), Image.Resampling.LANCZOS)


def draw_progbar_tiles(prog_dir: Path) -> None:
    """Draw sleek 8px slim pill centered inside the native 16px-tall BMP canvas."""
    def make_cap(w, h, fill, border, side):
        img = Image.new("RGB", (w, h), MAG_KEY)
        d = ImageDraw.Draw(img)
        # 8px slim pill centered vertically at y=4..11 inside h=16
        y0, y1 = (h - 8) // 2, (h + 8) // 2 - 1
        r = 4
        if side == "l":
            d.rounded_rectangle([0, y0, w * 2, y1], radius=r, fill=fill, outline=border, width=1)
        elif side == "r":
            d.rounded_rectangle([-w, y0, w - 1, y1], radius=r, fill=fill, outline=border, width=1)
        else:
            d.rectangle([0, y0, w - 1, y1], fill=fill)
            d.line([(0, y0), (w - 1, y0)], fill=border)
            d.line([(0, y1), (w - 1, y1)], fill=border)
        return img

    variants = {
        "1": ((28, 33, 42), (46, 53, 66)),
        "2": (MINT, MINT_SOFT),
        "2_g": ((52, 211, 153), (110, 231, 183)),
        "2_b": ((56, 189, 248), (125, 211, 252)),
    }
    for suf, (fill, bdr) in variants.items():
        for side in ("l", "m", "r"):
            p = prog_dir / f"T2_progress_{side}{suf}.bmp"
            if p.exists():
                with Image.open(p) as im:
                    w, h = im.size
                save_bmp_rgb565(make_cap(w, h, fill, bdr, side), p)


def draw_speaker_icon(w: int, h: int, muted: bool) -> Image.Image:
    W, H = w * 2, h * 2
    img = Image.new("RGB", (W, H), BG_WIN)
    d = ImageDraw.Draw(img)
    bdr = (248, 113, 113) if muted else MINT
    fill = (42, 24, 28) if muted else TEAL_BG
    d.rounded_rectangle([4, 4, W - 5, H - 5], radius=16, fill=fill, outline=bdr, width=3)
    cx, cy = W // 2, H // 2
    fg = ICON_BRIGHT
    d.rectangle([cx - 38, cy - 14, cx - 20, cy + 14], fill=fg)
    d.polygon([(cx - 22, cy - 14), (cx + 2, cy - 30), (cx + 2, cy + 30), (cx - 22, cy + 14)], fill=fg)
    if muted:
        col = (248, 113, 113)
        d.line([(cx + 14, cy - 16), (cx + 40, cy + 16)], fill=col, width=7)
        d.line([(cx + 40, cy - 16), (cx + 14, cy + 16)], fill=col, width=7)
    else:
        for r in (18, 32):
            d.arc([cx + 4 - r, cy - r, cx + 4 + r, cy + r], start=-45, end=45, fill=MINT_SOFT, width=5)
    return img.resize((w, h), Image.Resampling.LANCZOS)


def draw_wifi_signal(w: int, h: int, level: int) -> Image.Image:
    img = Image.new("RGB", (w, h), MAG_KEY)
    d = ImageDraw.Draw(img)
    bars, bw, gap = 5, 5, 2
    sx = (w - (bars * bw + (bars - 1) * gap)) // 2
    for i in range(bars):
        bh = int((h - 6) * (i + 1) / bars)
        x0 = sx + i * (bw + gap)
        y0 = h - 3 - bh
        col = MINT if i < level else (54, 62, 76)
        d.rounded_rectangle([x0, y0, x0 + bw - 1, h - 3], radius=1, fill=col)
    return img


def draw_mp_icon(w: int, h: int, kind: str, focused: bool) -> Image.Image:
    W, H = w * 2, h * 2
    img = Image.new("RGB", (W, H), BG_BAR)
    d = ImageDraw.Draw(img)
    fill = TEAL_BG if focused else BG_CARD
    bdr = MINT if focused else BORDER_SUB
    fg = ICON_BRIGHT if focused else (196, 206, 220)
    acc = MINT_SOFT if focused else fg
    rad = max(8, W // 5)
    d.rounded_rectangle([3, 3, W - 4, H - 4], radius=rad, fill=fill, outline=bdr, width=3)
    cx, cy = W // 2, H // 2
    s = min(W, H)

    if kind == "play":
        r = s // 4
        d.polygon([(cx - r // 2, cy - r), (cx - r // 2, cy + r), (cx + r, cy)], fill=acc)
    elif kind == "pause":
        r = s // 4
        bw = max(4, s // 10)
        d.rounded_rectangle([cx - r + 2, cy - r, cx - r + 2 + bw, cy + r], radius=2, fill=acc)
        d.rounded_rectangle([cx + r - 2 - bw, cy - r, cx + r - 2, cy + r], radius=2, fill=acc)
    elif kind == "stop":
        r = s // 5
        d.rounded_rectangle([cx - r, cy - r, cx + r, cy + r], radius=3, fill=acc)
    elif kind == "next":
        r = s // 5
        d.polygon([(cx - r, cy - r), (cx - r, cy + r), (cx + r // 2, cy)], fill=acc)
        d.rectangle([cx + r // 2 + 2, cy - r, cx + r + 2, cy + r], fill=acc)
    elif kind == "prev":
        r = s // 5
        d.polygon([(cx + r, cy - r), (cx + r, cy + r), (cx - r // 2, cy)], fill=acc)
        d.rectangle([cx - r - 2, cy - r, cx - r // 2 - 2, cy + r], fill=acc)
    elif kind == "ff":
        r = s // 5
        d.polygon([(cx - r - 2, cy - r), (cx - r - 2, cy + r), (cx, cy)], fill=acc)
        d.polygon([(cx, cy - r), (cx, cy + r), (cx + r + 2, cy)], fill=acc)
    elif kind == "rw":
        r = s // 5
        d.polygon([(cx + r + 2, cy - r), (cx + r + 2, cy + r), (cx, cy)], fill=acc)
        d.polygon([(cx, cy - r), (cx, cy + r), (cx - r - 2, cy)], fill=acc)
    elif kind == "set":
        r_out, r_in = s // 4, s // 9
        for ang in range(0, 360, 45):
            rad_a = math.radians(ang)
            d.line([
                (cx + int(math.cos(rad_a) * (r_out - 4)), cy + int(math.sin(rad_a) * (r_out - 4))),
                (cx + int(math.cos(rad_a) * (r_out + 6)), cy + int(math.sin(rad_a) * (r_out + 6))),
            ], fill=acc, width=5)
        d.ellipse([cx - r_out, cy - r_out, cx + r_out, cy + r_out], fill=acc)
        d.ellipse([cx - r_in, cy - r_in, cx + r_in, cy + r_in], fill=fill)
    elif kind == "info":
        r = s // 4
        for dy in (-r + 4, 0, r - 4):
            d.line([(cx - r, cy + dy), (cx + r, cy + dy)], fill=acc, width=5)
    elif kind == "lrc":
        fnt = ImageFont.truetype(str(FONT_BOLD), max(14, s // 4))
        d.text((cx, cy), "LRC", font=fnt, fill=acc, anchor="mm")
    elif kind == "vol":
        r = s // 5
        d.rectangle([cx - r - 4, cy - r // 2, cx - 4, cy + r // 2], fill=acc)
        d.polygon([(cx - 4, cy - r // 2), (cx + r // 2, cy - r), (cx + r // 2, cy + r), (cx - 4, cy + r // 2)], fill=acc)
        d.arc([cx + 2, cy - r, cx + r + 8, cy + r], start=-45, end=45, fill=MINT_SOFT, width=4)
    elif kind == "wait":
        r = s // 3
        d.arc([cx - r, cy - r, cx + r, cy + r], start=0, end=270, fill=MINT, width=7)
        d.arc([cx - r, cy - r, cx + r, cy + r], start=270, end=360, fill=BORDER_SUB, width=7)
    elif kind == "error":
        r = s // 3
        col = (248, 113, 113)
        d.ellipse([cx - r, cy - r, cx + r, cy + r], outline=col, width=6)
        d.line([(cx, cy - r // 2), (cx, cy + 4)], fill=col, width=6)
        d.ellipse([cx - 3, cy + r // 2 - 4, cx + 3, cy + r // 2 + 2], fill=col)

    return img.resize((w, h), Image.Resampling.LANCZOS)


def draw_status_badge(w: int, h: int, kind: str, connected: bool) -> Image.Image:
    """Draw 1x halo-free outer rounded card on MAG_KEY + 2x supersampled inner glyph on opaque fill."""
    fill = TEAL_BG if connected else (38, 24, 28)
    bdr = MINT if connected else (248, 113, 113)
    fg = ICON_BRIGHT if connected else (220, 150, 156)
    acc = MINT_SOFT if connected else (248, 113, 113)

    # 1x outer frame on MAG_KEY -> zero LANCZOS magenta blending on corners/edges
    out = Image.new("RGB", (w, h), MAG_KEY)
    do = ImageDraw.Draw(out)
    do.rounded_rectangle([0, 0, w - 1, h - 1], radius=5, fill=fill, outline=bdr, width=1)

    # 2x supersampled interior glyph on solid `fill` background (no MAG_KEY present!)
    iw, ih = max(8, w - 6), max(8, h - 6)
    W, H = iw * 2, ih * 2
    inner = Image.new("RGB", (W, H), fill)
    d = ImageDraw.Draw(inner)
    cx, cy = W // 2, H // 2
    if kind == "usb":
        d.line([(cx, cy + 20), (cx, cy - 18)], fill=fg, width=5)
        d.polygon([(cx, cy - 26), (cx - 8, cy - 14), (cx + 8, cy - 14)], fill=acc)
        d.line([(cx, cy + 8), (cx - 14, cy - 4), (cx - 14, cy - 10)], fill=fg, width=4)
        d.ellipse([cx - 19, cy - 18, cx - 9, cy - 8], fill=acc)
        d.line([(cx, cy + 2), (cx + 14, cy - 8), (cx + 14, cy - 14)], fill=fg, width=4)
        d.rectangle([cx + 10, cy - 20, cx + 18, cy - 12], fill=acc)
        d.ellipse([cx - 7, cy + 14, cx + 7, cy + 28], fill=fg)
    else:
        for r, col in [(10, acc), (20, fg), (30, acc if connected else (110, 80, 86))]:
            d.arc([cx - r, cy + 12 - r, cx + r, cy + 12 + r], start=215, end=325, fill=col, width=5)
        d.ellipse([cx - 4, cy + 10, cx + 4, cy + 18], fill=acc)
        if not connected:
            d.line([(cx - 16, cy - 16), (cx + 16, cy + 18)], fill=(248, 113, 113), width=5)

    out.paste(inner.resize((iw, ih), Image.Resampling.LANCZOS), (3, 3))
    return out


def generate_all_theme_images(theme: Path, preview_dir: Path) -> None:
    """Redraw all theme bitmaps and backgrounds into Dark Graphite + Mint."""
    img_dir = theme / "image"
    t2_dir = img_dir / "image_T2"

    # 1. Backgrounds
    bg = radial_bg(1024, 576, (28, 32, 40), (14, 16, 20))
    bg.save(img_dir / "bg.jpg", format="JPEG", quality=88, subsampling=0, progressive=False)

    abg = radial_bg(1024, 576, (24, 34, 38), (13, 15, 19))
    ad = ImageDraw.Draw(abg)
    heights = [28, 56, 94, 68, 124, 82, 110, 60, 42, 74, 48, 26]
    bw, gap = 14, 16
    sx = (1024 - (len(heights) * bw + (len(heights) - 1) * gap)) // 2
    for i, bh in enumerate(heights):
        x0 = sx + i * (bw + gap)
        ad.rounded_rectangle([x0, 288 - bh // 2, x0 + bw, 288 + bh // 2], radius=7, fill=MINT if i in (4, 6) else (44, 72, 76))
    abg.save(img_dir / "audioback.jpg", format="JPEG", quality=88, subsampling=0, progressive=False)

    # 2. Buttons & arrows
    for f in (t2_dir / "BUTTON").glob("*.bmp"):
        with Image.open(f) as im:
            w, h = im.size
            has_mag = any(r > 240 and g < 15 and b > 240 for r, g, b in im.convert("RGB").getdata())
        if "arrow_u" in f.name:
            save_bmp_rgb565(draw_arrow(w, h, "u"), f)
        elif "arrow_d" in f.name:
            save_bmp_rgb565(draw_arrow(w, h, "d"), f)
        elif "arrow_l" in f.name:
            save_bmp_rgb565(draw_arrow(w, h, "l"), f)
        elif "arrow_r" in f.name:
            save_bmp_rgb565(draw_arrow(w, h, "r"), f)
        else:
            save_bmp_rgb565(draw_focus_button(w, h, has_mag), f)

    # 3. 9-slice frames & mainmenu icons
    draw_frame_tiles(t2_dir / "outwindow", t2_dir / "inwindow")
    mm_dir = t2_dir / "mainmenu"
    for name, (w, h) in [("T2_menu_up_l.bmp", (34, 53)), ("T2_menu_up_m.bmp", (3, 53)), ("T2_menu_up_r.bmp", (34, 53))]:
        p = mm_dir / name
        if p.exists():
            im = Image.new("RGB", (w, h), BG_BAR)
            ImageDraw.Draw(im).rectangle([0, h - 2, w - 1, h - 1], fill=BORDER_SUB)
            save_bmp_rgb565(im, p)
    for kind in ["program", "pic", "search", "time", "option", "system", "usb"]:
        for state, is_foc in [("focus", True), ("unfocus", False)]:
            p = mm_dir / f"T2_icon_{kind}_{state}.bmp"
            if p.exists():
                save_bmp_rgb565(draw_mainmenu_icon(kind, is_foc), p)

    # 4. Progress bars (slim 8px pill inside 16px height)
    draw_progbar_tiles(t2_dir / "progbar")

    # 5. Remote keycaps & No-Signal banner (popinfo/)
    pop_dir = t2_dir / "popinfo"
    for name, (lbl, acc) in {
        "T2_tips_exit.bmp": ("EXIT", False),
        "T2_tips_ok.bmp": ("OK", True),
        "T2_tips_menu.bmp": ("MENU", False),
        "T2_tips_info.bmp": ("INFO", False),
        "T2_tips_fav.bmp": ("FAV", False),
        "T2_tips_fav1.bmp": ("FAV", False),
        "T2_tips_fav_focus.bmp": ("FAV", True),
        "T2_tips_recall.bmp": ("BACK", False),
        "T2_tips_0.bmp": ("0", False),
    }.items():
        p = pop_dir / name
        if p.exists():
            with Image.open(p) as im:
                w, h = im.size
            save_bmp_rgb565(draw_keycap(w, h, lbl, acc), p)
    arr = pop_dir / "T2_tips_arrow.bmp"
    if arr.exists():
        with Image.open(arr) as im:
            w, h = im.size
        im_a = Image.new("RGB", (w, h), MAG_KEY)
        d = ImageDraw.Draw(im_a)
        cx, cy = w // 2, h // 2
        for pts in [
            [(cx, 2), (cx - 5, 9), (cx + 5, 9)],
            [(cx, h - 3), (cx - 5, h - 10), (cx + 5, h - 10)],
            [(2, cy), (9, cy - 5), (9, cy + 5)],
            [(w - 3, cy), (w - 10, cy - 5), (w - 10, cy + 5)],
        ]:
            d.polygon(pts, fill=MINT_SOFT)
        save_bmp_rgb565(im_a, arr)

    ts_bg = pop_dir / "s_icon_ts.bmp"
    if ts_bg.exists():
        with Image.open(ts_bg) as im:
            w, h = im.size
        im_ts = Image.new("RGB", (w, h), MAG_KEY)
        dts = ImageDraw.Draw(im_ts)
        dts.rounded_rectangle([0, 0, w - 1, h - 1], radius=6, fill=BG_WIN, outline=BORDER_SUB, width=2)
        dts.rectangle([4, 6, 7, h - 7], fill=MINT)
        save_bmp_rgb565(im_ts, ts_bg)

    # 6. Volume, mute, status badges, color dots & PIN buttons in other/
    oth = t2_dir / "other"
    for name, muted in [("s_mute.bmp", True), ("s_vol_mute.bmp", True), ("s_vol.bmp", False)]:
        p = oth / name
        if p.exists():
            with Image.open(p) as im:
                w, h = im.size
            save_bmp_rgb565(draw_speaker_icon(w, h, muted), p)
    for name, col in [
        ("s_process_blue.bmp", MINT),
        ("s_process_grey.bmp", (42, 48, 60)),
        ("s_vol3_l.bmp", MINT), ("s_vol3_m.bmp", MINT), ("s_vol3_r.bmp", MINT),
        ("s_vol2_l.bmp", (32, 38, 48)), ("s_vol2_m.bmp", (32, 38, 48)), ("s_vol2_r.bmp", (32, 38, 48)),
        ("s_vol1_m.bmp", BG_WIN), ("s_vol1_r.bmp", BG_WIN),
    ]:
        p = oth / name
        if p.exists():
            with Image.open(p) as im:
                w, h = im.size
            save_bmp_rgb565(Image.new("RGB", (w, h), col), p)
    for name, dr in [("T2_arrow_l.bmp", "l"), ("T2_arrow_r.bmp", "r")]:
        p = oth / name
        if p.exists():
            with Image.open(p) as im:
                w, h = im.size
            save_bmp_rgb565(draw_arrow(w, h, dr), p)
    for fname, kind, conn in [
        ("s_icon_usb_in.bmp", "usb", True), ("s_icon_usb_out.bmp", "usb", False),
        ("s_icon_wifi_in.bmp", "wifi", True), ("s_icon_wifi_out.bmp", "wifi", False),
        ("s_icon_usbnet_in.bmp", "wifi", True), ("s_icon_usbnet_out.bmp", "wifi", False),
    ]:
        p = oth / fname
        if p.exists():
            with Image.open(p) as im:
                w, h = im.size
            save_bmp_rgb565(draw_status_badge(w, h, kind, conn), p)
    for name, is_foc in [("T2_password_button.bmp", False), ("T2_password_button_focus.bmp", True)]:
        p = oth / name
        if p.exists():
            with Image.open(p) as im:
                w, h = im.size
            save_bmp_rgb565(draw_keycap(w, h, "", is_foc), p)
    for name, col in [
        ("T2_ts_red.bmp", (239, 68, 68)), ("T2_ts_green.bmp", (52, 211, 153)),
        ("T2_ts_yellow.bmp", (250, 204, 21)), ("T2_ts_blue.bmp", (56, 189, 248)),
    ]:
        p = oth / name
        if p.exists():
            with Image.open(p) as im:
                w, h = im.size
            im_c = Image.new("RGB", (w, h), MAG_KEY)
            ImageDraw.Draw(im_c).ellipse([1, 1, w - 2, h - 2], fill=col)
            save_bmp_rgb565(im_c, p)

    # Small channel/Wi-Fi flat vector status badges (lock, dollar, fav, hd, clock, move, skip, delete)
    def draw_mini_icon(p_icon: Path, kind: str) -> None:
        if not p_icon.exists():
            return
        with Image.open(p_icon) as im:
            w, h = im.size
        im_m = Image.new("RGB", (w, h), MAG_KEY)
        dm = ImageDraw.Draw(im_m)
        cx, cy = w // 2, h // 2
        if kind == "lock":
            col = (250, 204, 21)
            dm.arc([cx - 4, 2, cx + 4, 11], start=180, end=360, fill=col, width=2)
            dm.rounded_rectangle([2, 8, w - 3, h - 2], radius=2, fill=col)
            dm.rectangle([cx - 1, 12, cx + 1, 15], fill=BG_WIN)
        elif kind == "dollar":
            mask = Image.new("L", (w, h), 0)
            fnt = ImageFont.truetype(str(FONT_BOLD), min(h - 2, 15))
            ImageDraw.Draw(mask).text((cx, cy), "$", font=fnt, fill=255, anchor="mm")
            mpx = mask.load()
            ipx = im_m.load()
            for yy in range(h):
                for xx in range(w):
                    if mpx[xx, yy] >= 110:
                        ipx[xx, yy] = (250, 204, 21)
        elif kind == "hd":
            dm.rounded_rectangle([0, 2, w - 1, h - 3], radius=3, fill=TEAL_BG, outline=MINT, width=1)
            fnt = ImageFont.truetype(str(FONT_BOLD), max(9, min(h - 6, 12)))
            dm.text((cx, cy), "HD", font=fnt, fill=MINT_SOFT, anchor="mm")
        elif kind == "fav":
            col = (248, 113, 113)
            dm.ellipse([2, 3, cx, cy + 1], fill=col)
            dm.ellipse([cx, 3, w - 3, cy + 1], fill=col)
            dm.polygon([(2, cy - 1), (w - 3, cy - 1), (cx, h - 3)], fill=col)
        elif kind == "delete":
            col = (248, 113, 113)
            dm.line([(3, 3), (w - 4, h - 4)], fill=col, width=3)
            dm.line([(w - 4, 3), (3, h - 4)], fill=col, width=3)
        elif kind == "skip":
            dm.polygon([(2, 3), (2, h - 4), (cx + 1, cy)], fill=MINT_SOFT)
            dm.polygon([(cx, 3), (cx, h - 4), (w - 3, cy)], fill=MINT)
        elif kind == "move":
            dm.polygon([(cx, 1), (cx - 4, 6), (cx + 4, 6)], fill=MINT_SOFT)
            dm.polygon([(cx, h - 2), (cx - 4, h - 7), (cx + 4, h - 7)], fill=MINT_SOFT)
            dm.line([(cx, 5), (cx, h - 6)], fill=MINT_SOFT, width=2)
        elif kind == "clock":
            r = min(w, h) // 2 - 2
            dm.ellipse([cx - r, cy - r, cx + r, cy + r], outline=MINT_SOFT, width=2)
            dm.line([(cx, cy), (cx, cy - r + 3)], fill=MINT_SOFT, width=2)
            dm.line([(cx, cy), (cx + r - 4, cy)], fill=MINT_SOFT, width=2)
        save_bmp_rgb565(im_m, p_icon)

    for p_ic, k_ic in [
        (oth / "T2_lock.bmp", "lock"),
        (img_dir / "wifi" / "s_lock.bmp", "lock"),
        (oth / "T2_dorllar.bmp", "dollar"),
        (oth / "s_icon_hd2.bmp", "hd"),
        (oth / "T2_fav.bmp", "fav"),
        (oth / "delete.bmp", "delete"),
        (oth / "T2_skip.bmp", "skip"),
        (oth / "T2_move.bmp", "move"),
        (oth / "T2_icon_clock.bmp", "clock"),
    ]:
        draw_mini_icon(p_ic, k_ic)

    # 7. Vector keyboard action buttons (zero font dependency!)
    for f in (t2_dir / "keyboard").glob("*.bmp"):
        with Image.open(f) as im:
            w, h = im.size
        is_foc = "_focus_" in f.name
        act = "left" if "left" in f.name else ("right" if "right" in f.name else "enter")
        save_bmp_rgb565(draw_kb_keycap(w, h, act, is_foc), f)

    # 8. Scrollbar & PVR
    for name, col in [
        ("T2_scroll_up.bmp", BG_CARD), ("T2_scroll_bottom.bmp", BG_CARD),
        ("T2_scroll_middle.bmp", BG_CARD), ("T2_scroll_middle2.bmp", MINT),
    ]:
        p = t2_dir / "scrollbar" / name
        if p.exists():
            with Image.open(p) as im:
                w, h = im.size
            im_s = Image.new("RGB", (w, h), BG_WIN)
            ImageDraw.Draw(im_s).rounded_rectangle([3, 0, w - 4, h - 1], radius=3, fill=col)
            save_bmp_rgb565(im_s, p)

    pvr_dir = t2_dir / "pvr"
    for f in pvr_dir.glob("s_pvr_progress_*.bmp"):
        with Image.open(f) as im:
            w, h = im.size
        col = (34, 40, 50) if ("grey" in f.name or f.name.endswith(("_l.bmp", "_m.bmp", "_r.bmp"))) else ((245, 158, 11) if "yellow" in f.name else MINT)
        save_bmp_rgb565(Image.new("RGB", (w, h), col), f)

    for p_badge, lbl, is_red in [
        (oth / "s_pause.bmp", "PAUSE", False),
        (pvr_dir / "s_pvr_rec.bmp", "REC", True),
        (pvr_dir / "s_pvr_tms.bmp", "TMS", False),
        (pvr_dir / "s_pvr_fb.bmp", "<<", False),
        (pvr_dir / "s_pvr_ff.bmp", ">>", False),
    ]:
        if p_badge.exists():
            with Image.open(p_badge) as im:
                w, h = im.size
            if is_red:
                im_r = Image.new("RGB", (w, h), MAG_KEY)
                dr = ImageDraw.Draw(im_r)
                dr.rounded_rectangle([0, 0, w - 1, h - 1], radius=5, fill=(42, 20, 24), outline=(248, 113, 113), width=1)
                dr.ellipse([8, h // 2 - 4, 16, h // 2 + 4], fill=(239, 68, 68))
                dr.text((w // 2 + 6, h // 2), "REC", font=ImageFont.truetype(str(FONT_BOLD), 11), fill=(252, 165, 165), anchor="mm")
                save_bmp_rgb565(im_r, p_badge)
            else:
                save_bmp_rgb565(draw_keycap(w, h, lbl, lbl == "TMS"), p_badge)

    # 9. Wi-Fi & Media Player
    wifi_dir = img_dir / "wifi"
    if wifi_dir.exists():
        for lvl in range(6):
            p = wifi_dir / f"s_signal_{lvl}.BMP"
            if p.exists():
                with Image.open(p) as im:
                    w, h = im.size
                save_bmp_rgb565(draw_wifi_signal(w, h, lvl), p)
        for name in ("s_bar_choice_blue4.bmp", "s_bar_choice_blue4_l.bmp"):
            p = wifi_dir / name
            if p.exists():
                with Image.open(p) as im:
                    w, h = im.size
                save_bmp_rgb565(draw_focus_button(w, h, True), p)
        mb = wifi_dir / "menuback.jpg"
        if mb.exists():
            radial_bg(1280, 720, (28, 32, 40), (14, 16, 20)).save(mb, format="JPEG", quality=86, subsampling=0, progressive=False)

    mb_dir = img_dir / "media" / "browse"
    mp_dir = img_dir / "media" / "play"
    for p in [mb_dir / "MP_BUTTON_OK.bmp", mb_dir / "MP_BUTTON3_NEW.bmp", mp_dir / "MP_BUTTON3.bmp", mp_dir / "MP_BUTTON4.bmp"]:
        if p.exists():
            with Image.open(p) as im:
                w, h = im.size
            save_bmp_rgb565(draw_focus_button(w, h, True), p)
    for p in [mb_dir / "HDMP_LINE_PART.bmp", mp_dir / "MP_LINE.bmp"]:
        if p.exists():
            with Image.open(p) as im:
                w, h = im.size
            save_bmp_rgb565(Image.new("RGB", (w, h), MINT), p)

    mp_icon_map = {
        "MP_ICON_PLAY": "play", "MP_ICON_PAUSE": "pause", "MP_ICON_STOP": "stop",
        "MP_ICON_NEXT": "next", "MP_ICON_PREVIOUS": "prev",
        "MP_ICON_FSPEED": "ff", "MP_ICON_BSPEED": "rw",
        "MP_ICON_SET": "set", "MP_ICON_INFO": "info", "MP_ICON_LRC": "lrc",
    }
    for f in mp_dir.glob("*.bmp"):
        n = f.stem
        with Image.open(f) as im:
            w, h = im.size
            has_mag = any(r > 240 and g < 15 and b > 240 for r, g, b in im.convert("RGB").getdata())
        if n.upper().startswith("MP_WIN4_"):
            nu = n.upper()
            tile = Image.new("RGB", (w, h), MAG_KEY if has_mag else BG_WIN)
            d = ImageDraw.Draw(tile)
            if "_L_U" in nu:
                d.rounded_rectangle([0, 0, w * 2, h * 2], radius=8, fill=BG_WIN, outline=BORDER_SUB, width=2)
            elif "_R_U" in nu:
                d.rounded_rectangle([-w, 0, w - 1, h * 2], radius=8, fill=BG_WIN, outline=BORDER_SUB, width=2)
            elif "_L_B" in nu:
                d.rounded_rectangle([0, -h, w * 2, h - 1], radius=8, fill=BG_WIN, outline=BORDER_SUB, width=2)
            elif "_R_B" in nu:
                d.rounded_rectangle([-w, -h, w - 1, h - 1], radius=8, fill=BG_WIN, outline=BORDER_SUB, width=2)
            elif "_U_M" in nu:
                d.rectangle([0, 0, w - 1, 1], fill=BORDER_SUB)
            elif "_B_M" in nu:
                d.rectangle([0, h - 2, w - 1, h - 1], fill=BORDER_SUB)
            elif "_L_M" in nu:
                d.rectangle([0, 0, 1, h - 1], fill=BORDER_SUB)
            elif "_R_M" in nu:
                d.rectangle([w - 2, 0, w - 1, h - 1], fill=BORDER_SUB)
            save_bmp_rgb565(tile, f)
        elif n == "MP_WAIT":
            save_bmp_rgb565(draw_mp_icon(w, h, "wait", True), f)
        elif n == "MP_ERROR":
            save_bmp_rgb565(draw_mp_icon(w, h, "error", False), f)
        elif n == "s_mpicon_vol_focus":
            save_bmp_rgb565(draw_mp_icon(w, h, "vol", True), f)
        elif n == "s_mpicon_vol_unfocus":
            save_bmp_rgb565(draw_mp_icon(w, h, "vol", False), f)
        elif n == "MP_ICON_ARROW_L":
            save_bmp_rgb565(draw_arrow(w, h, "l"), f)
        elif n == "MP_ICON_ARROW_R":
            save_bmp_rgb565(draw_arrow(w, h, "r"), f)
        elif n in ("MP_PROGRESS_L", "MP_PROGRESS_M", "MP_PROGRESS_R"):
            im_p = Image.new("RGB", (w, h), BG_BAR)
            ImageDraw.Draw(im_p).rectangle([0, h // 2 - 5, w - 1, h // 2 + 5], fill=(30, 36, 46), outline=BORDER_SUB, width=1)
            save_bmp_rgb565(im_p, f)
        elif n in ("MP_PROGRESS_M1", "MP_PROGRESS_CURSOR"):
            save_bmp_rgb565(Image.new("RGB", (w, h), MINT if n == "MP_PROGRESS_M1" else MINT_SOFT), f)
        elif n in ("MP_BUTTON_FRONT", "MP_BUTTON_NEXT", "MP_BUTTON_PLAY", "MP_BUTTON_STOP"):
            lbl = n.replace("MP_BUTTON_", "")
            save_bmp_rgb565(draw_keycap(w, h, lbl, lbl == "PLAY"), f)
        else:
            for prefix, kind in mp_icon_map.items():
                if n == prefix:
                    save_bmp_rgb565(draw_mp_icon(w, h, kind, False), f)
                    break
                elif n in (f"{prefix}_YELLOW", f"{prefix}2"):
                    save_bmp_rgb565(draw_mp_icon(w, h, kind, True), f)
                    break

    preview_dir.mkdir(parents=True, exist_ok=True)
    draw_mainmenu_icon("program", True).save(preview_dir / "icon_program_focus.png")
    draw_mainmenu_icon("program", False).save(preview_dir / "icon_program_unfocus.png")
    draw_mainmenu_icon("usb", True).save(preview_dir / "icon_usb_focus.png")
    draw_focus_button(440, 37, True).save(preview_dir / "button_focus.png")
    abg.save(preview_dir / "audioback.png")
