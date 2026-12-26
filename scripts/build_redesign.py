import lzma
import re
import shutil
import struct
import xml.etree.ElementTree as ET
import zlib
from pathlib import Path

from cramfs_util import (
    TABLE_OFF,
    build_cramfs,
    verify_cramfs_roundtrip,
    verify_firmware_image,
)
from theme_assets import FONT_MED, build_sharp_logo3, generate_all_theme_images

BASE_DIR = Path(__file__).resolve().parent.parent
ORIG_BIN = BASE_DIR / "firmware" / "original" / "1st.bin"
ROOT_ORIG = BASE_DIR / "rootfs" / "original"
ROOT_OUT = BASE_DIR / "rootfs" / "redesign"
CRAMFS_OUT = BASE_DIR / "rootfs" / "root_redesign.cramfs"
LOGO_OUT = BASE_DIR / "assets" / "logos" / "logo_3_retro_bars_sharp.jpg"
OUT_BIN = BASE_DIR / "firmware" / "builds" / "mod_redesign_clean_final.bin"
PREVIEW_DIR = BASE_DIR / "assets" / "previews"

LOGO_START = 0x10200
LOGO_MAX_SIZE = 0xFE00
ROOT_START = 0x2A0000
ROOT_MAX_SIZE = 0xE0000

SW_VERSION = "T2 DarkMint 1.1"

DEAD_WIDGETS = {
    "wnd_3g",
    "wnd_ews",
    "wnd_factory_test",
    "wnd_biss_list",
    "wnd_biss_list_popup",
    "wnd_merge_db",
    "win_music_info",
    "win_movie_set_timer",
    "wnd_gmail",
    "wnd_weather",
    "wnd_apps_netvideo",
    "wnd_apps_netvideo_play",
    "wnd_rss",
    "wnd_snake",
    "wnd_tetris",
}

JUNK_FILES = [
    "dvb/theme/TMP30A.tmp",
    "dvb/theme/usb3g.txt",
    "dvb/theme/logo.bin",
    "dvb/theme/citylist.xml",
    "dvb/theme/rsslist.xml",
    "dvb/theme/language/i18n.xml.bak",
    "dvb/theme/language/Bulgarian.xml",
    "dvb/theme/language/German.xml",
]

DEAD_TRAN_IDS = {
    "YouPorn",
    "Redtube",
    "Youtube",
    "YouTube",
    "Weather",
    "Gmail",
    "Rss",
    "RSS",
    "Flickr",
    "Yupoo",
    "Picasa",
    "Tetris",
    "Snake",
    "Game Centre",
    "Game",
    "Megogo",
    "KINO-LIVE",
}

# Comprehensive legacy color -> Dark Graphite + Mint mapping (applied to all UI XMLs except widget.xml)
COLOR_MAP = {
    # Main window & bar backgrounds
    "#293142": "#181B20",
    "#101829": "#111318",
    "#111829": "#111318",
    "#31314a": "#1C2028",
    "#3a395a": "#1C2028",
    "#4b4b68": "#222730",
    "#292936": "#1C2028",
    "#23252f": "#181B20",
    "#17174a": "#141820",
    "#294171": "#143834",
    "#242424": "#181B20",
    "#1e1e1e": "#181B20",
    "#191819": "#14171D",
    "#16161c": "#14171D",
    "#141414": "#111318",
    "#101012": "#111318",
    "#0c0c0c": "#111318",
    "#0b0b0c": "#111318",
    "#040404": "#111318",
    "#020206": "#111318",
    "#212222": "#181B20",
    "#383a3d": "#1C2028",
    "#404040": "#222730",
    "#606060": "#242933",
    "#656570": "#222730",
    "#808080": "#242933",
    "#888888": "#2E3440",
    # Listview alternating row & header blues/slates
    "#384051": "#1E232D",
    "#1c242f": "#141820",
    "#216bbf": "#143834",
    "#428ed6": "#0F766E",
    "#408dd2": "#0F766E",
    "#215dc5": "#143834",
    "#1843c1": "#0F766E",
    "#0c2ff3": "#0F766E",
    "#7d9de2": "#181B20",
    "#88a8d8": "#1C2028",
    # Legacy style.xml / file browser rainbow colors
    "#67a958": "#1C2028",
    "#503a8f": "#143834",
    "#85347a": "#181B20",
    "#1f1f4d": "#E2E8F0",
    "#a44931": "#E2E8F0",
    "#503aff": "#5EEAD4",
    "#78d53e": "#2DD4BF",
    "#c54925": "#143834",
    "#ee43c0": "#181B20",
    # Accents, tags & highlights
    "#cee8ff": "#E2E8F0",
    "#96c1f6": "#5EEAD4",
    "#16a2c6": "#2DD4BF",
    "#94287b": "#0F766E",
    "#cc9219": "#2DD4BF",
    "#e78818": "#5EEAD4",
    "#ffaa00": "#5EEAD4",
    "#ff9600": "#5EEAD4",
    "#f39a1d": "#2DD4BF",
    "#bbff00": "#5EEAD4",
    "#bbe00b": "#5EEAD4",
    "#addd28": "#5EEAD4",
    "#97e300": "#2DD4BF",
    "#a8ca08": "#2DD4BF",
    # Muted / light text grays
    "#909092": "#94A3B8",
    "#747474": "#64748B",
    "#424247": "#475569",
    "#b4b4b4": "#94A3B8",
    "#c8c8c8": "#E2E8F0",
    "#cecece": "#E2E8F0",
    "#d6d2d6": "#E2E8F0",
    "#e0e0e0": "#E2E8F0",
    "#eeeeee": "#E2E8F0",
    "#efefef": "#F4F4F4",
    "#fcfcf4": "#F4F4F4",
    "#fdfdfd": "#FFFFFF",
}


def setup_fonts_and_core_xmls(theme: Path) -> None:
    """Install bundled OpenSans-Medium and calibrate font.xml + theme.xml + widget.xml."""
    shutil.copy2(FONT_MED, theme / "font" / "arial.ttf")

    # Calibrated sizes so OpenSans ascent+descent (36, 22, 25) <= stock Arial (36, 23, 25)
    (theme / "font" / "font.xml").write_text(
        '<?xml version="1.0" encoding="UTF-8" standalone="no"?>\r\n'
        "<fonts>\r\n"
        "    <font>\r\n"
        "        <name>font_main</name>\r\n"
        "        <file>arial.ttf</file>\r\n"
        "        <size>26</size>\r\n"
        "    </font>\r\n"
        "    <font>\r\n"
        "        <name>font_22</name>\r\n"
        "        <file>arial.ttf</file>\r\n"
        "        <size>16</size>\r\n"
        "    </font>\r\n"
        "    <font>\r\n"
        "        <name>font_prog</name>\r\n"
        "        <file>arial.ttf</file>\r\n"
        "        <size>17</size>\r\n"
        "    </font>\r\n"
        "</fonts>\r\n",
        encoding="utf-8",
    )

    # Disable CRT vertical antiflicker blur in theme.xml and normalize header to UTF-8
    txml = theme / "theme.xml"
    raw_t = txml.read_bytes()
    try:
        tt = raw_t.decode("utf-8")
    except UnicodeDecodeError:
        tt = raw_t.decode("gb18030", errors="ignore")
    tt = re.sub(r'encoding=["\']GB2312["\']', 'encoding="UTF-8"', tt, flags=re.I)
    tt = tt.replace("<antiflicker>enable</antiflicker>", "<antiflicker>disable</antiflicker>")
    txml.write_text(tt, encoding="utf-8")

    # Rebuild widget.xml cleanly: deduplicated osd_alpha_color entries + register win_pic_info + drop DEAD_WIDGETS
    wxml = theme / "widget" / "widget.xml"
    root = ET.parse(wxml).getroot()
    win_names = []
    for el in root.findall("widget"):
        name = el.attrib.get("name", "")
        if name and name not in DEAD_WIDGETS:
            win_names.append((el.attrib.get("style", "default"), name))
            if name == "win_pic_set" and not any(n == "win_pic_info" for _, n in win_names):
                win_names.append(("default", "win_pic_info"))
    if not any(n == "win_pic_info" for _, n in win_names):
        win_names.append(("default", "win_pic_info"))

    alpha_colors = [
        ("#FFFFFF", "#0000FF"),
        ("#F4F4F4", "#0000FF"),
        ("#E2E8F0", "#0000FF"),
        ("#94A3B8", "#0000FF"),
        ("#64748B", "#0000FF"),
        ("#5EEAD4", "#0000FF"),
        ("#2DD4BF", "#0000FF"),
        ("#0F766E", "#0000FF"),
        ("#010101", "#0000FF"),
        ("#181B20", "#0000EE"),
        ("#111318", "#0000EE"),
        ("#1C2028", "#0000EE"),
        ("#143834", "#0000EE"),
        ("#242933", "#0000EE"),
    ]

    lines = [
        '<?xml version="1.0" encoding="UTF-8"?>\r\n',
        "<interface>\r\n",
        "    <width>1024</width>\r\n",
        "    <height>576</height>\r\n",
        "    <bpp>16</bpp>\r\n",
        "    <osd_trans>#00FF00</osd_trans>\r\n",
        "    <gui_trans>#FF00FF</gui_trans>\r\n",
        "    <osd_alpha_global>#0000E8</osd_alpha_global>\r\n",
    ]
    for col, alpha in alpha_colors:
        lines.append(f'    <osd_alpha_color color="{col}">{alpha}</osd_alpha_color>\r\n')
    for st, name in win_names:
        lines.append(f'    <widget class="window" style="{st}" name="{name}"/>\r\n')
    lines.append("</interface>\r\n")
    wxml.write_text("".join(lines), encoding="utf-8")


def write_fixed_fullscreen_xml(theme: Path) -> None:
    """Eliminate orphan <rect> and prevent overlap with top-right Mute(804,40)/USB(890,46)/Wi-Fi(936,50)."""
    (theme / "widget" / "wnd_full_screen.xml").write_text(
        '<?xml version="1.0" encoding="UTF-8"?>\r\n'
        '<widget class="window" style="default" name="wnd_full_screen">\r\n'
        "    <property>\r\n"
        "        <rect>[0,0,1024,576]</rect>\r\n"
        "        <forecolor>[#00FF00,#00FF00,#00FF00]</forecolor>\r\n"
        "        <backcolor>[#00FF00,#00FF00,#00FF00]</backcolor>\r\n"
        "    </property>\r\n"
        "    <signal>\r\n"
        "        <create>app_full_screen_create</create>\r\n"
        "        <destroy>app_full_screen_destroy</destroy>\r\n"
        "        <got_focus>app_full_screen_got_focus</got_focus>\r\n"
        "        <keypress>app_full_screen_keypress</keypress>\r\n"
        "    </signal>\r\n"
        "    <children>\r\n"
        '        <widget class="image" style="default" name="img_full_mute">\r\n'
        "            <property>\r\n"
        "                <rect>[804,40,75,61]</rect>\r\n"
        "                <state>hide</state>\r\n"
        "                <forecolor>[#00FF00,#00FF00,#00FF00]</forecolor>\r\n"
        "                <backcolor>[#242933,#242933,#242933]</backcolor>\r\n"
        "                <mode>single</mode>\r\n"
        "                <img>s_mute.bmp</img>\r\n"
        "            </property>\r\n"
        "        </widget>\r\n"
        '        <widget class="image" style="default" name="img_full_pause">\r\n'
        "            <property>\r\n"
        "                <rect>[892,108,64,24]</rect>\r\n"
        "                <state>hide</state>\r\n"
        "                <forecolor>[#FF00FF,#FF00FF,#FF00FF]</forecolor>\r\n"
        "                <backcolor>[#FF00FF,#FF00FF,#FF00FF]</backcolor>\r\n"
        "                <mode>single</mode>\r\n"
        "                <img>s_pause.bmp</img>\r\n"
        "            </property>\r\n"
        "        </widget>\r\n"
        '        <widget class="text" style="default" name="txt_full_speed">\r\n'
        "            <property>\r\n"
        "                <rect>[960,106,48,26]</rect>\r\n"
        "                <state>hide</state>\r\n"
        "                <forecolor>[text_color,text_color,text_color]</forecolor>\r\n"
        "                <backcolor>[gui_trans,gui_trans,gui_trans]</backcolor>\r\n"
        "                <font>font_22</font>\r\n"
        "                <string></string>\r\n"
        "                <format>static</format>\r\n"
        "            </property>\r\n"
        "        </widget>\r\n"
        '        <widget class="image" style="default" name="img_full_state">\r\n'
        "            <property>\r\n"
        "                <rect>[387,220,250,32]</rect>\r\n"
        "                <state>hide</state>\r\n"
        "                <forecolor>[#FF00FF,#FF00FF,#FF00FF]</forecolor>\r\n"
        "                <backcolor>[#FF00FF,#FF00FF,#FF00FF]</backcolor>\r\n"
        "                <mode>single</mode>\r\n"
        "                <img>s_icon_ts.bmp</img>\r\n"
        "            </property>\r\n"
        "        </widget>\r\n"
        '        <widget class="text" style="default" name="txt_full_state">\r\n'
        "            <property>\r\n"
        "                <rect>[397,220,230,32]</rect>\r\n"
        "                <state>hide</state>\r\n"
        "                <forecolor>[text_color,text_color,text_color]</forecolor>\r\n"
        "                <backcolor>[gui_trans,gui_trans,gui_trans]</backcolor>\r\n"
        "                <string></string>\r\n"
        "                <format>static</format>\r\n"
        "            </property>\r\n"
        "        </widget>\r\n"
        '        <widget class="image" style="default" name="img_full_rec">\r\n'
        "            <property>\r\n"
        "                <rect>[892,138,64,24]</rect>\r\n"
        "                <state>hide</state>\r\n"
        "                <forecolor>[#FF00FF,#FF00FF,#FF00FF]</forecolor>\r\n"
        "                <backcolor>[#FF00FF,#FF00FF,#FF00FF]</backcolor>\r\n"
        "                <mode>single</mode>\r\n"
        "                <img>s_pvr_rec.bmp</img>\r\n"
        "            </property>\r\n"
        "        </widget>\r\n"
        '        <widget class="image" style="default" name="img_full_tms">\r\n'
        "            <property>\r\n"
        "                <rect>[892,168,64,24]</rect>\r\n"
        "                <state>hide</state>\r\n"
        "                <forecolor>[#FF00FF,#FF00FF,#FF00FF]</forecolor>\r\n"
        "                <backcolor>[#FF00FF,#FF00FF,#FF00FF]</backcolor>\r\n"
        "                <mode>single</mode>\r\n"
        "                <img>s_pvr_tms.bmp</img>\r\n"
        "            </property>\r\n"
        "        </widget>\r\n"
        '        <widget class="text" style="default" name="txt_full_screen_shortcuts">\r\n'
        "            <property>\r\n"
        "                <rect>[680,108,200,30]</rect>\r\n"
        "                <state>hide</state>\r\n"
        "                <forecolor>[#FFFFFF,#FFFFFF,#FFFFFF]</forecolor>\r\n"
        "                <backcolor>[window_bg_color,window_bg_color,window_bg_color]</backcolor>\r\n"
        "                <string></string>\r\n"
        "                <format>static</format>\r\n"
        "            </property>\r\n"
        "        </widget>\r\n"
        "    </children>\r\n"
        "</widget>\r\n",
        encoding="utf-8",
    )


def write_fixed_channel_info_xml(theme: Path) -> None:
    """Write hardware-safe Compact 126px wnd_channel_info.xml.

    Fixes both hardware bugs:
    1. All text widgets have explicit <font> and rect height >= font ascent+descent
       (40px >= 36px for font_main; 26px >= 22px for font_22) so GoXceed never drops lines.
    2. All 3 progbar widgets (time, strength, quality) use full stock water properties and
       exact 16px height matching T2_progress_*.bmp (8px slim pill centered inside 16px BMP).
    """
    (theme / "widget" / "wnd_channel_info.xml").write_text(
        '<?xml version="1.0" encoding="UTF-8"?>\r\n'
        '<widget class="window" style="default" name="wnd_channel_info">\r\n'
        "    <property>\r\n"
        "        <rect>[72,424,880,126]</rect>\r\n"
        "        <forecolor>[osd_trans,osd_trans,osd_trans]</forecolor>\r\n"
        "        <backcolor>[osd_trans,osd_trans,osd_trans]</backcolor>\r\n"
        "    </property>\r\n"
        "    <signal>\r\n"
        "        <create>app_channel_info_create</create>\r\n"
        "        <destroy>app_channel_info_destroy</destroy>\r\n"
        "        <got_focus>app_channel_info_got_focus</got_focus>\r\n"
        "        <lost_focus>app_channel_info_lost_focus</lost_focus>\r\n"
        "        <keypress>app_channel_info_keypress</keypress>\r\n"
        "    </signal>\r\n"
        "    <children>\r\n"
        '        <widget class="image" style="default" name="img_prog_bar_bak">\r\n'
        "            <property>\r\n"
        "                <rect>[0,0,880,126]</rect>\r\n"
        "                <forecolor>[#000000,#000000,#000000]</forecolor>\r\n"
        "                <backcolor>[#181B20,#181B20,#181B20]</backcolor>\r\n"
        "                <mode>multiple</mode>\r\n"
        "                <img></img>\r\n"
        "                <lt_img>T2_win1_l_u_gui.bmp</lt_img>\r\n"
        "                <rt_img>T2_win1_r_u_gui.bmp</rt_img>\r\n"
        "                <lb_img>T2_win1_l_b_gui.bmp</lb_img>\r\n"
        "                <rb_img>T2_win1_r_b_gui.bmp</rb_img>\r\n"
        "                <l_img>T2_win1_l_m.bmp</l_img>\r\n"
        "                <r_img>T2_win1_r_m.bmp</r_img>\r\n"
        "                <t_img>T2_win1_u_m.bmp</t_img>\r\n"
        "                <b_img>T2_win1_b_m.bmp</b_img>\r\n"
        "            </property>\r\n"
        "        </widget>\r\n"
        '        <widget class="image" style="default" name="img_top_backup">\r\n'
        "            <property>\r\n"
        "                <rect>[4,4,872,44]</rect>\r\n"
        "                <forecolor>[#000000,#000000,#000000]</forecolor>\r\n"
        "                <backcolor>[#111318,#111318,#111318]</backcolor>\r\n"
        "                <mode>multiple</mode>\r\n"
        "                <img></img>\r\n"
        "                <lt_img>T2_win2_l_u.bmp</lt_img>\r\n"
        "                <rt_img>T2_win2_r_u.bmp</rt_img>\r\n"
        "                <lb_img>T2_win2_l_b.bmp</lb_img>\r\n"
        "                <rb_img>T2_win2_r_b.bmp</rb_img>\r\n"
        "                <l_img>T2_win2_l_m.bmp</l_img>\r\n"
        "                <r_img>T2_win2_r_m.bmp</r_img>\r\n"
        "                <t_img>T2_win2_u_m.bmp</t_img>\r\n"
        "                <b_img>T2_win2_b_m.bmp</b_img>\r\n"
        "            </property>\r\n"
        "        </widget>\r\n"
        '        <widget class="text" style="default" name="txt_prog_bar_proname">\r\n'
        "            <property>\r\n"
        "                <rect>[20,6,520,40]</rect>\r\n"
        "                <forecolor>[#FFFFFF,#FFFFFF,#FFFFFF]</forecolor>\r\n"
        "                <backcolor>[#FF00FF,#FF00FF,#FF00FF]</backcolor>\r\n"
        "                <font>font_main</font>\r\n"
        "                <alignment>left|vcentre</alignment>\r\n"
        "                <string></string>\r\n"
        "                <format>static</format>\r\n"
        "            </property>\r\n"
        "        </widget>\r\n"
        '        <widget class="image" style="default" name="img_t2_prog_bar_doller">\r\n'
        "            <property>\r\n"
        "                <rect>[548,16,14,20]</rect>\r\n"
        "                <forecolor>[#000000,#000000,#000000]</forecolor>\r\n"
        "                <backcolor>[#242933,#242933,#242933]</backcolor>\r\n"
        "                <mode>single</mode>\r\n"
        "                <img>T2_dorllar.bmp</img>\r\n"
        "            </property>\r\n"
        "        </widget>\r\n"
        '        <widget class="image" style="default" name="img_t2_prog_bar_lock">\r\n'
        "            <property>\r\n"
        "                <rect>[568,16,17,20]</rect>\r\n"
        "                <forecolor>[#000000,#000000,#000000]</forecolor>\r\n"
        "                <backcolor>[#242933,#242933,#242933]</backcolor>\r\n"
        "                <mode>single</mode>\r\n"
        "                <img>T2_lock.bmp</img>\r\n"
        "            </property>\r\n"
        "        </widget>\r\n"
        '        <widget class="text" style="default" name="txt_prog_bar_ymd">\r\n'
        "            <property>\r\n"
        "                <rect>[596,13,146,26]</rect>\r\n"
        "                <forecolor>[#94A3B8,#94A3B8,#94A3B8]</forecolor>\r\n"
        "                <backcolor>[#FF00FF,#FF00FF,#FF00FF]</backcolor>\r\n"
        "                <font>font_22</font>\r\n"
        "                <alignment>right|vcentre</alignment>\r\n"
        "                <string></string>\r\n"
        "                <format>static</format>\r\n"
        "            </property>\r\n"
        "        </widget>\r\n"
        '        <widget class="text" style="default" name="txt_prog_bar_hm">\r\n'
        "            <property>\r\n"
        "                <rect>[748,6,112,40]</rect>\r\n"
        "                <forecolor>[#5EEAD4,#5EEAD4,#5EEAD4]</forecolor>\r\n"
        "                <backcolor>[#FF00FF,#FF00FF,#FF00FF]</backcolor>\r\n"
        "                <font>font_main</font>\r\n"
        "                <alignment>right|vcentre</alignment>\r\n"
        "                <string></string>\r\n"
        "                <format>static</format>\r\n"
        "            </property>\r\n"
        "        </widget>\r\n"
        '        <widget class="text" style="default" name="epg_prog_bar_cur">\r\n'
        "            <property>\r\n"
        "                <rect>[20,50,460,26]</rect>\r\n"
        "                <forecolor>[#E2E8F0,#E2E8F0,#E2E8F0]</forecolor>\r\n"
        "                <backcolor>[#181B20,#181B20,#181B20]</backcolor>\r\n"
        "                <font>font_22</font>\r\n"
        "                <alignment>left|vcentre</alignment>\r\n"
        "                <string></string>\r\n"
        "                <format>static</format>\r\n"
        "            </property>\r\n"
        "        </widget>\r\n"
        '        <widget class="text" style="default" name="epg_prog_bar_next">\r\n'
        "            <property>\r\n"
        "                <rect>[490,50,370,26]</rect>\r\n"
        "                <forecolor>[#94A3B8,#94A3B8,#94A3B8]</forecolor>\r\n"
        "                <backcolor>[#181B20,#181B20,#181B20]</backcolor>\r\n"
        "                <font>font_22</font>\r\n"
        "                <alignment>right|vcentre</alignment>\r\n"
        "                <string></string>\r\n"
        "                <format>static</format>\r\n"
        "            </property>\r\n"
        "        </widget>\r\n"
        '        <widget class="progbar" style="default" name="progbar_time_percent">\r\n'
        "            <property>\r\n"
        "                <rect>[20,77,840,16]</rect>\r\n"
        "                <forecolor>[#000000,#000000,#000000]</forecolor>\r\n"
        "                <backcolor>[#181B20,#181B20,#181B20]</backcolor>\r\n"
        "                <min>0</min>\r\n"
        "                <max>100</max>\r\n"
        "                <back_image>T2_progress_l1.bmp</back_image>\r\n"
        "                <back_image_l>T2_progress_l1.bmp</back_image_l>\r\n"
        "                <back_image_m>T2_progress_m1.bmp</back_image_m>\r\n"
        "                <back_image_r>T2_progress_r1.bmp</back_image_r>\r\n"
        "                <fore_image>T2_progress_l2.bmp</fore_image>\r\n"
        "                <fore_image_l>T2_progress_l2.bmp</fore_image_l>\r\n"
        "                <fore_image_m>T2_progress_m2.bmp</fore_image_m>\r\n"
        "                <fore_image_r>T2_progress_r2.bmp</fore_image_r>\r\n"
        "                <format>water</format>\r\n"
        "                <text_format>hide</text_format>\r\n"
        "                <alignment>hcentre|vcentre</alignment>\r\n"
        "            </property>\r\n"
        "        </widget>\r\n"
        '        <widget class="text" style="default" name="text_providername">\r\n'
        "            <property>\r\n"
        "                <rect>[20,94,174,26]</rect>\r\n"
        "                <forecolor>[#94A3B8,#94A3B8,#94A3B8]</forecolor>\r\n"
        "                <backcolor>[#FF00FF,#FF00FF,#FF00FF]</backcolor>\r\n"
        "                <font>font_22</font>\r\n"
        "                <alignment>left|vcentre</alignment>\r\n"
        "                <string></string>\r\n"
        "                <format>static</format>\r\n"
        "            </property>\r\n"
        "        </widget>\r\n"
        '        <widget class="text" style="default" name="text_transport">\r\n'
        "            <property>\r\n"
        "                <rect>[200,94,316,26]</rect>\r\n"
        "                <forecolor>[#94A3B8,#94A3B8,#94A3B8]</forecolor>\r\n"
        "                <backcolor>[#FF00FF,#FF00FF,#FF00FF]</backcolor>\r\n"
        "                <font>font_22</font>\r\n"
        "                <alignment>left|vcentre</alignment>\r\n"
        "                <string></string>\r\n"
        "                <format>static</format>\r\n"
        "            </property>\r\n"
        "        </widget>\r\n"
        '        <widget class="text" style="default" name="text_strenght">\r\n'
        "            <property>\r\n"
        "                <rect>[524,94,18,26]</rect>\r\n"
        "                <forecolor>[#94A3B8,#94A3B8,#94A3B8]</forecolor>\r\n"
        "                <backcolor>[#FF00FF,#FF00FF,#FF00FF]</backcolor>\r\n"
        "                <font>font_22</font>\r\n"
        "                <alignment>right|vcentre</alignment>\r\n"
        "                <string>S</string>\r\n"
        "                <format>static</format>\r\n"
        "            </property>\r\n"
        "        </widget>\r\n"
        '        <widget class="progbar" style="default" name="progbar_strenght">\r\n'
        "            <property>\r\n"
        "                <rect>[546,99,74,16]</rect>\r\n"
        "                <forecolor>[#000000,#000000,#000000]</forecolor>\r\n"
        "                <backcolor>[#181B20,#181B20,#181B20]</backcolor>\r\n"
        "                <min>0</min>\r\n"
        "                <max>100</max>\r\n"
        "                <back_image>T2_progress_l1.bmp</back_image>\r\n"
        "                <back_image_l>T2_progress_l1.bmp</back_image_l>\r\n"
        "                <back_image_m>T2_progress_m1.bmp</back_image_m>\r\n"
        "                <back_image_r>T2_progress_r1.bmp</back_image_r>\r\n"
        "                <fore_image>T2_progress_l2.bmp</fore_image>\r\n"
        "                <fore_image_l>T2_progress_l2.bmp</fore_image_l>\r\n"
        "                <fore_image_m>T2_progress_m2.bmp</fore_image_m>\r\n"
        "                <fore_image_r>T2_progress_r2.bmp</fore_image_r>\r\n"
        "                <format>water</format>\r\n"
        "                <text_format>hide</text_format>\r\n"
        "                <alignment>hcentre|vcentre</alignment>\r\n"
        "            </property>\r\n"
        "        </widget>\r\n"
        '        <widget class="text" style="default" name="text_value_strenght">\r\n'
        "            <property>\r\n"
        "                <rect>[624,94,62,26]</rect>\r\n"
        "                <forecolor>[#5EEAD4,#5EEAD4,#5EEAD4]</forecolor>\r\n"
        "                <backcolor>[#FF00FF,#FF00FF,#FF00FF]</backcolor>\r\n"
        "                <font>font_22</font>\r\n"
        "                <alignment>left|vcentre</alignment>\r\n"
        "                <string></string>\r\n"
        "                <format>static</format>\r\n"
        "            </property>\r\n"
        "        </widget>\r\n"
        '        <widget class="text" style="default" name="text_quality">\r\n'
        "            <property>\r\n"
        "                <rect>[692,94,18,26]</rect>\r\n"
        "                <forecolor>[#94A3B8,#94A3B8,#94A3B8]</forecolor>\r\n"
        "                <backcolor>[#FF00FF,#FF00FF,#FF00FF]</backcolor>\r\n"
        "                <font>font_22</font>\r\n"
        "                <alignment>right|vcentre</alignment>\r\n"
        "                <string>Q</string>\r\n"
        "                <format>static</format>\r\n"
        "            </property>\r\n"
        "        </widget>\r\n"
        '        <widget class="progbar" style="default" name="progbar_quality">\r\n'
        "            <property>\r\n"
        "                <rect>[714,99,74,16]</rect>\r\n"
        "                <forecolor>[#000000,#000000,#000000]</forecolor>\r\n"
        "                <backcolor>[#181B20,#181B20,#181B20]</backcolor>\r\n"
        "                <min>0</min>\r\n"
        "                <max>100</max>\r\n"
        "                <back_image>T2_progress_l1.bmp</back_image>\r\n"
        "                <back_image_l>T2_progress_l1.bmp</back_image_l>\r\n"
        "                <back_image_m>T2_progress_m1.bmp</back_image_m>\r\n"
        "                <back_image_r>T2_progress_r1.bmp</back_image_r>\r\n"
        "                <fore_image>T2_progress_l2_g.bmp</fore_image>\r\n"
        "                <fore_image_l>T2_progress_l2_g.bmp</fore_image_l>\r\n"
        "                <fore_image_m>T2_progress_m2_g.bmp</fore_image_m>\r\n"
        "                <fore_image_r>T2_progress_r2_g.bmp</fore_image_r>\r\n"
        "                <format>water</format>\r\n"
        "                <text_format>hide</text_format>\r\n"
        "                <alignment>hcentre|vcentre</alignment>\r\n"
        "            </property>\r\n"
        "        </widget>\r\n"
        '        <widget class="text" style="default" name="text_value_quality">\r\n'
        "            <property>\r\n"
        "                <rect>[792,94,68,26]</rect>\r\n"
        "                <forecolor>[#5EEAD4,#5EEAD4,#5EEAD4]</forecolor>\r\n"
        "                <backcolor>[#FF00FF,#FF00FF,#FF00FF]</backcolor>\r\n"
        "                <font>font_22</font>\r\n"
        "                <alignment>left|vcentre</alignment>\r\n"
        "                <string></string>\r\n"
        "                <format>static</format>\r\n"
        "            </property>\r\n"
        "        </widget>\r\n"
        "    </children>\r\n"
        "</widget>\r\n",
        encoding="utf-8",
    )


def fix_xml_syntax_and_recolor(theme: Path) -> None:
    """Fix malformed stock XML attributes, recolor UI palette, and polish dialog widgets via ET."""
    color_pat = re.compile(r"#[0-9a-fA-F]{6}")
    attr_space_pat = re.compile(r'("[^"]*")([a-zA-Z_][a-zA-Z0-9_:-]*=)')

    def repl_color(match: re.Match) -> str:
        c = match.group(0).lower()
        return COLOR_MAP.get(c, match.group(0))

    target_xmls = (
        [theme / "color" / "color.xml", theme / "style.xml"]
        + [f for f in (theme / "widget").glob("*.xml") if f.name != "widget.xml"]
    )

    recolored = 0
    for f in target_xmls:
        if not f.exists():
            continue
        raw = f.read_bytes()
        try:
            txt = raw.decode("utf-8")
        except UnicodeDecodeError:
            txt = raw.decode("gb18030", errors="ignore")
        txt = re.sub(r'encoding=["\']GB2312["\']', 'encoding="UTF-8"', txt, flags=re.I)
        txt = attr_space_pat.sub(r"\1 \2", txt)
        new_txt = color_pat.sub(repl_color, txt)
        if new_txt != txt or b"GB2312" in raw or b"gb2312" in raw:
            recolored += 1
        f.write_text(new_txt, encoding="utf-8")

    # Ensure focused text (slot 1) on dark teal highlight bars is crisp white (#FFFFFF), never dark navy/black
    dark_focus_tokens = {"#000000", "black", "#010101", "#111318", "#181b20", "#141820", "#1c2028", "#14171d"}
    light_unfocus_tokens = {"#ffffff", "#f4f4f4", "#e2e8f0", "#5eead4", "#2dd4bf", "#94a3b8", "white", "text_color", "pop_text_color"}
    for wp in (theme / "widget").glob("*.xml"):
        if wp.name == "widget.xml":
            continue
        tree = ET.parse(wp)
        modified = False
        for el in tree.getroot().iter("widget"):
            prop = el.find("property")
            if prop is None:
                continue
            for tag in ("item_fore_color", "forecolor"):
                cel = prop.find(tag)
                if cel is None or not cel.text or not cel.text.strip().startswith("["):
                    continue
                parts = [p.strip() for p in cel.text.strip()[1:-1].split(",")]
                if len(parts) >= 2 and parts[0].lower() in light_unfocus_tokens and parts[1].lower() in dark_focus_tokens:
                    parts[1] = "#FFFFFF"
                    cel.text = "[" + ",".join(parts) + "]"
                    modified = True
        if modified:
            wp.write_bytes(b'<?xml version="1.0" encoding="UTF-8"?>\r\n' + ET.tostring(tree.getroot(), encoding="utf-8") + b"\r\n")

    # Targeted ElementTree widget layout & title tinting (no blind <rect> regexes)
    rect_overrides = {
        "win_media_info.xml": {
            "media_info_text_title": ("[190,12,200,28]", "[#5EEAD4,#5EEAD4,#5EEAD4]"),
            "media_info_button_ok": ("[258,228,65,32]", "[#E2E8F0,#5EEAD4,#00FF00]"),
        },
        "win_pic_info.xml": {
            "pic_info_text_title": ("[140,10,200,28]", "[#5EEAD4,#5EEAD4,#5EEAD4]"),
            "pic_info_button_ok": ("[208,224,65,32]", "[#E2E8F0,#5EEAD4,osd_trans]"),
        },
        "win_movie_info.xml": {
            "movie_info_button_ok": ("[208,228,65,32]", "[#E2E8F0,#5EEAD4,osd_trans]"),
        },
    }
    wdir = theme / "widget"
    for fname, overrides in rect_overrides.items():
        wp = wdir / fname
        if not wp.exists():
            continue
        tree = ET.parse(wp)
        for el in tree.getroot().iter("widget"):
            wname = el.attrib.get("name", "")
            if wname in overrides:
                new_rect, new_fc = overrides[wname]
                prop = el.find("property")
                if prop is not None:
                    r_el = prop.find("rect")
                    if r_el is not None:
                        r_el.text = new_rect
                    fc_el = prop.find("forecolor")
                    if fc_el is not None and new_fc:
                        fc_el.text = new_fc
        wp.write_bytes(b'<?xml version="1.0" encoding="UTF-8"?>\r\n' + ET.tostring(tree.getroot(), encoding="utf-8") + b"\r\n")

    # Give media settings dialog titles crisp mint accent via ElementTree (first text child = title)
    for fname in ["win_movie_set.xml", "win_movie_subt.xml", "win_music_set.xml", "win_pic_set.xml", "win_text_set.xml", "win_pmp_set.xml"]:
        wp = wdir / fname
        if not wp.exists():
            continue
        tree = ET.parse(wp)
        ch = tree.getroot().find("children")
        if ch is not None:
            for w in ch.findall("widget"):
                if w.attrib.get("class") == "text":
                    prop = w.find("property")
                    if prop is not None and prop.find("forecolor") is not None:
                        prop.find("forecolor").text = "[#5EEAD4,#5EEAD4,#5EEAD4]"
                    break
        wp.write_bytes(b'<?xml version="1.0" encoding="UTF-8"?>\r\n' + ET.tostring(tree.getroot(), encoding="utf-8") + b"\r\n")

    print(f"Normalized & recolored {recolored} XML files.")


def clean_languages_and_defaults(theme: Path) -> None:
    """Align i18n.xml + default.xml indices and deduplicate/complete UA, EN, RU translations."""
    # Include Bulgarian/German fallback aliases so unpatched KERNEL never fails a file lookup
    (theme / "language" / "i18n.xml").write_text(
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\r\n'
        "<i18n>\r\n"
        '    <language id="Ukrainian">Ukrainian.xml</language>\r\n'
        '    <language id="English">English.xml</language>\r\n'
        '    <language id="Russian">Russian.xml</language>\r\n'
        '    <language id="Bulgarian">Ukrainian.xml</language>\r\n'
        '    <language id="German">English.xml</language>\r\n'
        "</i18n>\r\n",
        encoding="utf-8",
    )

    dxml = theme / "default.xml"
    dtxt = dxml.read_text(encoding="utf-8", errors="ignore")
    dtxt = re.sub(
        r'<list display="Ukrainian" value="0" />.*?</item>',
        '<list display="Ukrainian" value="0" />\r\n'
        '        <list display="English" value="1" />\r\n'
        '        <list display="Russian" value="2" />\r\n'
        "    </item>",
        dtxt,
        flags=re.S,
    )
    dtxt = dtxt.replace(
        'display="solftware version" value="v1.3.0.0"',
        f'display="solftware version" value="{SW_VERSION}"',
    )
    dxml.write_text(dtxt, encoding="utf-8")

    uk_fixes = {
        "Роздільна здатниість": "Роздільна здатність",
        "Батьківській контроль": "Батьківський контроль",
        "Розмір файла:": "Розмір файлу:",
        "Korean": "Корейська",
    }
    required_keys = {
        "Ukrainian.xml": [
            ("File name:", "Ім'я файлу:"),
            ("Code format:", "Кодек:"),
            ("Info", "Інформація"),
            ("Picture Info", "Інфо фото"),
        ],
        "Russian.xml": [
            ("File name:", "Имя файла:"),
            ("Code format:", "Кодек:"),
            ("Info", "Информация"),
            ("Picture Info", "Инфо фото"),
        ],
        "English.xml": [
            ("File name:", "File name:"),
            ("Code format:", "Codec:"),
            ("Info", "Information"),
            ("Picture Info", "Picture Info"),
        ],
    }

    for fname, req in required_keys.items():
        lp = theme / "language" / fname
        if not lp.exists():
            continue
        tree = ET.parse(lp)
        root = tree.getroot()
        seen = {}
        for el in list(root.findall("tran")):
            tid = el.attrib.get("id", "")
            val = el.text or ""
            if tid in DEAD_TRAN_IDS:
                continue
            if fname == "Ukrainian.xml":
                for old, new in uk_fixes.items():
                    val = val.replace(old, new)
            seen[tid] = val  # keep latest non-empty definition, eliminating duplicates

        for k, v in req:
            if k not in seen or not seen[k].strip():
                seen[k] = v

        out_lines = ['<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\r\n', "<language>\r\n"]
        for tid, val in seen.items():
            esc_id = (
                tid.replace("&", "&amp;")
                .replace('"', "&quot;")
                .replace("<", "&lt;")
                .replace(">", "&gt;")
            )
            esc_val = (
                val.replace("&", "&amp;")
                .replace("<", "&lt;")
                .replace(">", "&gt;")
            )
            out_lines.append(f'    <tran id="{esc_id}">{esc_val}</tran>\r\n')
        out_lines.append("</language>\r\n")
        lp.write_text("".join(out_lines), encoding="utf-8")


def clean_unused_images(theme: Path, ecos: bytes) -> None:
    """Remove unused images and broken stock entries (.BMP, MP_LINE) from image.xml."""
    active_text = "".join(
        f.read_text(encoding="utf-8", errors="ignore")
        for f in theme.rglob("*.xml")
        if f.name not in ("image.xml", "widget.xml")
    )
    img_dir = theme / "image"
    removed_imgs = {".BMP", "MP_LINE"}
    for f in list(img_dir.rglob("*")):
        if f.is_file() and f.suffix.lower() in (".bmp", ".jpg", ".png"):
            if f.name not in active_text and f.name.encode("ascii", errors="ignore") not in ecos:
                removed_imgs.add(f.name)
                f.unlink()
    for d in sorted(img_dir.rglob("*"), key=lambda x: len(x.parts), reverse=True):
        if d.is_dir() and not any(d.iterdir()):
            d.rmdir()

    ixml = img_dir / "image.xml"
    raw = ixml.read_bytes().decode("latin-1")
    out_lines = ['<?xml version="1.0" encoding="UTF-8" standalone="no"?>\r\n', "<images>\r\n"]
    seen_ids = set()
    for m in re.finditer(r'<image\s+id=\s*"([^"]+)"\s*>([^<]+)</image>', raw):
        iid, rel_path = m.group(1).strip(), m.group(2).strip()
        if iid in removed_imgs or iid in seen_ids:
            continue
        if not (img_dir / rel_path).exists():
            continue
        seen_ids.add(iid)
        out_lines.append(f'    <image id="{iid}">{rel_path}</image>\r\n')
    out_lines.append("</images>\r\n")
    ixml.write_text("".join(out_lines), encoding="utf-8")


def sync_single_image_colorkeys(theme: Path) -> None:
    """Ensure <forecolor> on all single-mode <image> widgets using #FF00FF BMPs is [#FF00FF,...].

    In GoXceed (ecos.bin @ 0x2B17EC..0x2B18B0), <widget class="image" mode="single"> temporarily
    overrides gui_trans with widget->forecolor[state] when forecolor is non-zero and != gui_trans.
    If forecolor was left at #00FF00 or default_color (#242933), #FF00FF corner pixels in BMPs are
    not treated as transparent and render as bright purple corners on screen.
    """
    from PIL import Image

    img_map = {
        el.attrib["id"].strip(): theme / "image" / (el.text or "").strip()
        for el in ET.parse(theme / "image" / "image.xml").getroot().findall("image")
    }
    mag_bmps = set()
    for iid, p in img_map.items():
        if p.exists() and p.suffix.lower() == ".bmp":
            with Image.open(p) as im:
                if any(r == 255 and g == 0 and b == 255 for r, g, b in im.convert("RGB").getdata()):
                    mag_bmps.add(iid)

    fixed_widgets = 0
    for xp in [theme / "style.xml"] + [f for f in (theme / "widget").glob("*.xml") if f.name != "widget.xml"]:
        if not xp.exists():
            continue
        tree = ET.parse(xp)
        changed = False
        for el in tree.getroot().iter("widget"):
            if el.attrib.get("class") != "image":
                continue
            prop = el.find("property")
            if prop is None:
                continue
            if (prop.findtext("mode") or "single").strip() != "single":
                continue
            iid = (prop.findtext("img") or "").strip()
            if iid in mag_bmps:
                fc_el = prop.find("forecolor")
                if fc_el is not None and (fc_el.text or "").strip().upper() != "[#FF00FF,#FF00FF,#FF00FF]":
                    fc_el.text = "[#FF00FF,#FF00FF,#FF00FF]"
                    changed = True
                    fixed_widgets += 1
        if changed:
            xp.write_bytes(b'<?xml version="1.0" encoding="UTF-8"?>\r\n' + ET.tostring(tree.getroot(), encoding="utf-8") + b"\r\n")
    print(f"Synced [#FF00FF] chroma-key <forecolor> on {fixed_widgets} single-mode image widgets.")


def minify_and_validate_xmls(root_dir: Path) -> int:
    """Strip XML comments and leading indentation (keeping 1 tag per line) and verify via ET."""
    count = 0
    saved = 0
    for xml_path in sorted(root_dir.rglob("*.xml")):
        ET.parse(xml_path)
        raw = xml_path.read_text(encoding="utf-8")
        clean = re.sub(r"<!--.*?-->", "", raw, flags=re.S)
        minified = "\n".join(line.strip() for line in clean.splitlines() if line.strip()) + "\n"
        saved += len(raw.encode("utf-8")) - len(minified.encode("utf-8"))
        xml_path.write_text(minified, encoding="utf-8")
        ET.parse(xml_path)
        count += 1
    print(f"Minified & validated {count} XML files (stripped {saved // 1024} KB of whitespace/comments for faster boot).")
    return count


def main() -> None:
    orig = ORIG_BIN.read_bytes()
    k_used = struct.unpack(">I", orig[TABLE_OFF + 5 + 3 * 24 + 12 : TABLE_OFF + 5 + 3 * 24 + 16])[0]
    ecos = lzma.LZMADecompressor(format=lzma.FORMAT_ALONE).decompress(
        orig[0x20080 : 0x20000 + k_used]
    )

    # 1. Build sharp splash #3 using bundled OpenSans
    logo = build_sharp_logo3(LOGO_OUT)
    assert len(logo) <= LOGO_MAX_SIZE
    print(f"Sharp Logo #3: {len(logo)} bytes ({len(logo)/1024:.1f} KB)")

    # 2. Prepare clean ROOT tree
    if ROOT_OUT.exists():
        shutil.rmtree(ROOT_OUT)
    shutil.copytree(ROOT_ORIG, ROOT_OUT)
    theme = ROOT_OUT / "dvb" / "theme"

    for w in DEAD_WIDGETS:
        p = theme / "widget" / f"{w}.xml"
        if p.exists():
            p.unlink()
    for rel in JUNK_FILES:
        p = ROOT_OUT / rel
        if p.exists():
            p.unlink()

    # 3. Configure fonts, core XMLs, fullscreen & compact channel infobar, colors, languages, images
    setup_fonts_and_core_xmls(theme)
    write_fixed_fullscreen_xml(theme)
    write_fixed_channel_info_xml(theme)
    fix_xml_syntax_and_recolor(theme)
    clean_languages_and_defaults(theme)
    clean_unused_images(theme, ecos)
    generate_all_theme_images(theme, PREVIEW_DIR)
    sync_single_image_colorkeys(theme)

    xml_cnt = minify_and_validate_xmls(ROOT_OUT)
    print(f"All {xml_cnt} XML files verified OK.")

    # 4. Pack & round-trip verify cramfs
    cramfs = build_cramfs(ROOT_OUT)
    assert len(cramfs) <= ROOT_MAX_SIZE, f"CRAMFS too big: {len(cramfs)} > {ROOT_MAX_SIZE}"
    verify_cramfs_roundtrip(cramfs, ROOT_OUT)
    CRAMFS_OUT.write_bytes(cramfs)
    print(f"CRAMFS built & verified: {len(cramfs)} bytes (0x{len(cramfs):X}, {len(cramfs)*100//ROOT_MAX_SIZE}%)")

    # 5. Assemble clean final firmware binary (untouched KERNEL, untouched DATA)
    buf = bytearray(orig)
    buf[LOGO_START : LOGO_START + len(logo)] = logo
    buf[LOGO_START + len(logo) : LOGO_START + LOGO_MAX_SIZE] = b"\xFF" * (LOGO_MAX_SIZE - len(logo))
    struct.pack_into(">I", buf, TABLE_OFF + 5 + 2 * 24 + 12, len(logo))
    struct.pack_into(">I", buf, TABLE_OFF + 0x19D + 2 * 4, zlib.crc32(logo) & 0xFFFFFFFF)

    buf[ROOT_START : ROOT_START + len(cramfs)] = cramfs
    buf[ROOT_START + len(cramfs) : ROOT_START + ROOT_MAX_SIZE] = b"\xFF" * (ROOT_MAX_SIZE - len(cramfs))
    struct.pack_into(">I", buf, TABLE_OFF + 5 + 4 * 24 + 12, len(cramfs))
    struct.pack_into(">I", buf, TABLE_OFF + 0x19D + 4 * 4, zlib.crc32(cramfs) & 0xFFFFFFFF)

    table_crc = zlib.crc32(buf[TABLE_OFF : TABLE_OFF + 0x1FC]) & 0xFFFFFFFF
    struct.pack_into(">I", buf, TABLE_OFF + 0x1FC, table_crc)

    out_bytes = bytes(buf)
    verify_firmware_image(out_bytes, OUT_BIN.name)
    OUT_BIN.parent.mkdir(parents=True, exist_ok=True)
    OUT_BIN.write_bytes(out_bytes)
    print(f"Saved: {OUT_BIN} ({len(out_bytes)} bytes)")


if __name__ == "__main__":
    main()
