# T2box — NationalChip GX6605S Custom UI & Firmware Patcher

**English** | [Українська](README.uk.md)

> **Experimental Project:** This is an experimental project created mostly with AI assistance to test its capabilities in embedded firmware reverse engineering and UI modding. Use at your own risk and always back up your original flash dump first.

Python-based theme redesign, `cramfs` repacker, and surgical `ecos.bin` patcher for **NationalChip GX6605S** DVB-T2/C set-top boxes running **eCos 3.0 + GoXceed UI**.

> **Important:** No factory SPI flash dumps, compiled firmware binaries, or personal user data (`DATA` partition / Wi-Fi credentials / channel lists) are included in this repository. All scripts operate on **your own** flash dump placed locally (ignored by `.gitignore`).

## Previews

| Main Menu (Dark Mint) | Compact Channel Infobar |
| :---: | :---: |
| ![Main Menu](assets/previews/main_menu_preview.png) | ![Channel Info](assets/previews/wnd_channel_info_real.png) |

| Channel List | EPG Guide |
| :---: | :---: |
| ![Channel List](assets/previews/wnd_channel_list_preview.png) | ![EPG Guide](assets/previews/win_t2_epg_list_preview.png) |

## Target Chip & Hardware Profile

Tested and reverse-engineered on a **`DVB-T2-125 V2.1`** board:

| Component | Specification |
| --- | --- |
| **SoC / CPU** | **NationalChip GX6605S** (32-bit **C-SKY CK610M**, CSKYv1 / ABIv1, little-endian, no MMU separation) |
| **RAM** | **64 MB DDR2** (24 MB OS/App Bank 0 + 40 MB GXAV/VPU Bank 1) |
| **Flash** | **4 MB SPI NOR** (`ZB25VQ32` / `W25Q32FV` / `W25Q32BV`) |
| **OS / UI Framework** | **eCos 3.0** + **GoXceed v1.9.6-4+patch** (monolithic `ecos.bin`, `LZMA_ALONE` inside `-rom1fs-`) |
| **Bootloader** | `GxLoader v1.9.6-x` |
| **Demodulator** | **AltoBeam ATBM78x** (DVB-T2 + DVB-C, I2C `0x80`) |
| **Tuner** | **Rafael Micro R850 / R836** (I2C `0xC0`) |
| **USB Wi-Fi Drivers** | **Ralink RT5370** and **MediaTek MT7601** (interface `ra0`) |
| **OSD Resolution** | `1024×576` 16-bit RGB565 with `#FF00FF` (`gui_trans`) and `#00FF00` (`osd_trans`) chroma keys |
| **Flash Partition Layout** | `BOOT` (64 KB), `TABLE` (512 B), `LOGO` (65 KB JPEG), `KERNEL` (2560 KB), `ROOT` (896 KB `cramfs`), `DATA` (512 KB `MINIFS`) |

## Compatibility — Which Boxes This *May* Fit

- **UI / Theme & Logo (`build_redesign.py`, `patch_logo.py`):** May be adapted to other **4 MB SPI NOR `GX6605S` / `GX3235S`** DVB-T2/C receivers using **GoXceed v1.9.x** (`cramfs` `ROOT` + `720×576` baseline JPEG `LOGO` + CRC32 partition table at `0x10000`), including various OEM clones based on **Huishengte** `gx3235s_T2_V1.8.1` / `gx6605s` SDKs (e.g., many budget `DVB-T2-125` style receivers).
- **Kernel Binary Patches (`build_kernel_patch.py`):** **Build-specific!** Hardcoded offsets in `ecos.bin` (Internet menu count, OSD language table `0x595040`, bounds checks `0x0567C2`/`0x0567E4`, USB/Wi-Fi icon coordinates, `SW Ver` and `Build Time`) match the exact firmware extracted from `DVB-T2-125 V2.1` (`2018-09-11` build). They are protected by `assert` checks so the script will abort safely if run on a different `ecos.bin`.

> **Warning:** Never flash someone else's binary directly onto a box with a different tuner, demodulator, front-panel controller, or IR remote keymap. Always dump your own SPI flash first for recovery.

## What the Mod Does

### 1. Clean (`mod_redesign_clean_final.bin` — UI + Logo only, untouched `KERNEL`)
- **Dark Graphite + Mint UI redesign** across all active XML widgets, 9-slice frames, icons, scrollbars, and media player controls.
- **Bundled open-source fonts** (`OpenSans-Medium.ttf` / `OpenSans-Bold.ttf`) calibrated so glyph metrics (`36 / 23 / 24 px`) never exceed stock Arial boxes.
- **Fixed compact 126px channel zap bar** (`wnd_channel_info.xml`): proper text box heights + native 16px `water` progress bars with centered 8px slim pill graphics.
- **Chroma-key halo fix**: 1x outer rounded borders on status badges (`USB`, `Wi-Fi`, `No Signal`) + automatic `[#FF00FF,#FF00FF,#FF00FF]` `<forecolor>` sync across single-mode image widgets.
- **Vector keyboard keycaps** (`s_kb_*`) and mini channel/status icons (`$`, lock, `HD`, `FAV`, timer) — no missing font glyphs.
- **Faster boot**: minified XMLs (246 KB of comments/whitespace removed), dead widgets/junk removed, `ROOT` reduced from `884 KB (98%)` to **`412 KB (45%)`**.
- **Sharper HDMI image**: disables CRT `<antiflicker>` blur filter in `theme.xml`.
- **Clean UA/EN/RU translations** with deduplicated IDs and fallback aliases for `Bulgarian`/`German`.
- **Preserves `DATA` partition** (`0x380000..0x400000`) so your tuned DVB-T2 channels remain intact.

### 2. Full Mod (`mod_redesign_no_junk_menu.bin` — Clean + patched `ecos.bin`)
- Internet submenu trimmed to **IPTV only** (`count = 1`).
- OSD Language cycling aligned to **Ukrainian / English / Russian** (`count = 3`) with safe `>=` Right/Left wrap/clamp fixes for stale `DATA` indices.
- USB `(890, 46)` and Wi-Fi `(936, 50)` status prompt badges moved to the top-right row next to Mute `(804, 40)` with zero overlap against `PAUSE / REC / TMS`.
- Custom `SW Ver` (`T2 DarkMint 1.1`) and dynamic `Build Time` in System Information.
- Recompressed with `LZMA_ALONE` (`preset=9 | PRESET_EXTREME`) to stay under the `2560 KB` `KERNEL` limit (`16 KB` headroom).

## Directory Structure

```text
T2box/
├── README.md                          # Project documentation & hardware compatibility
├── LICENSE                            # MIT License (for scripts and original code)
├── requirements.txt                   # Python dependencies (Pillow)
├── .gitignore                         # Excludes idk/, firmware/, rootfs/, docs/, original logo
├── assets/
│   ├── fonts/                         # Bundled open-source OpenSans fonts
│   ├── logos/                         # Custom 720x576 baseline JPEG boot splash images
│   └── previews/                      # Rendered PNG previews of menus, infobar, and icons
└── scripts/
    ├── build_all.py                   # Single-command build + CRC32 verification pipeline
    ├── build_redesign.py              # Build Dark Mint ROOT cramfs, logo & clean_final.bin
    ├── build_kernel_patch.py          # Apply surgical ecos.bin patches & build no_junk_menu.bin
    ├── theme_assets.py                # Vector/RGB565 bitmap generator for UI assets
    ├── cramfs_util.py                 # Little-endian cramfs builder, round-trip & CRC32 verifier
    ├── patch_logo.py                  # Standalone LOGO partition patcher
    └── preview_ui.py                  # Interactive desktop UI previewer (Tkinter + Pillow)
```

## Quick Start

### 1. Install Dependencies
```powershell
pip install -r requirements.txt
```

### 2. Provide Your Own Dump (Local Only)
Place your factory 4 MB SPI flash dump and extracted `ROOT` filesystem in:
- `firmware/original/1st.bin`
- `rootfs/original/`

*(Both directories are ignored by `.gitignore`. Output images are written to `firmware/builds/`.)*

### 3. Build & Verify Firmware Images
```powershell
python scripts/build_all.py
```

### 4. Preview UI on PC (Before Flashing)
```powershell
python scripts/preview_ui.py
```
- Switch between **Redesign (Dark Mint)** and **Stock 2018 (Original)**
- Switch OSD language (**Ukrainian / English / Russian**)
- Navigate tabs/rows with **Left/Right** and **Up/Down** arrow keys

### 5. Patch Only Boot Logo
```powershell
python scripts/patch_logo.py assets/logos/logo_3_retro_bars_sharp.jpg firmware/builds/mod_custom_logo.bin
```

## Updating Firmware on the Box

### Option A: Built-in USB Upgrade
1. Copy the generated `.bin` to a **FAT32** USB flash drive.
2. Open **Menu → System → Software Update → USB Upgrade**.
3. Select **All** mode, choose the `.bin`, and start the update.

### Option B: SPI Programmer (CH341A + AsProgrammer)
1. Select `W25Q32BV` / `W25Q32FV` (4 MB SPI NOR) and click **Unprotect**.
2. Open the target `.bin` and run **Erase → Program → Verify**.
3. Always keep your untouched original dump (`1st.bin`) for recovery.
