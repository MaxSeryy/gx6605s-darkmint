from datetime import datetime
import lzma
import struct
import zlib
from pathlib import Path

from cramfs_util import TABLE_OFF, verify_firmware_image

BASE_DIR = Path(__file__).resolve().parent.parent
IN_BIN = BASE_DIR / "firmware" / "builds" / "mod_redesign_clean_final.bin"
OUT_BIN = BASE_DIR / "firmware" / "builds" / "mod_redesign_no_junk_menu.bin"

KERNEL_IDX = 3
KERNEL_ENTRY_OFF = TABLE_OFF + 5 + KERNEL_IDX * 24
KERNEL_CRC_OFF = TABLE_OFF + 0x19D + KERNEL_IDX * 4
TABLE_CRC_OFF = TABLE_OFF + 0x1FC
KERNEL_START = 0x020000
KERNEL_MAX_SIZE = 0x280000

SW_VERSION_BYTES = b"T2 DarkMint 1.1\x00"


def romfs_checksum(data: bytes) -> int:
    """Standard Linux romfs 32-bit big-endian checksum (must sum to 0)."""
    total = 0
    for i in range(0, len(data), 4):
        total = (total + struct.unpack(">I", data[i : i + 4])[0]) & 0xFFFFFFFF
    return (-total) & 0xFFFFFFFF


def build_romfs_single(payload: bytes, orig_hdr: bytes) -> bytes:
    """Build exact 1-file -rom1fs- image matching GXLoader's stock header."""
    hdr = bytearray(orig_hdr[:0x80])
    pad_len = (16 - (len(payload) & 15)) & 15
    total_size = 0x80 + len(payload) + pad_len

    struct.pack_into(">I", hdr, 8, total_size)
    struct.pack_into(">I", hdr, 0x68, len(payload))

    struct.pack_into(">I", hdr, 0x6C, 0)
    struct.pack_into(">I", hdr, 0x6C, romfs_checksum(bytes(hdr[0x60:0x80])))

    img = bytearray(hdr) + payload + (b"\x00" * pad_len)
    struct.pack_into(">I", img, 0x0C, 0)
    struct.pack_into(">I", img, 0x0C, romfs_checksum(bytes(img[: min(512, len(img))])))

    assert romfs_checksum(bytes(img[: min(512, len(img))])) == 0, "romfs superblock checksum error"
    assert romfs_checksum(bytes(img[0x60:0x80])) == 0, "romfs file entry checksum error"
    return bytes(img)


def main() -> None:
    fw = IN_BIN.read_bytes()
    orig_k_used = struct.unpack(">I", fw[KERNEL_ENTRY_OFF + 12 : KERNEL_ENTRY_OFF + 16])[0]
    orig_kernel = fw[KERNEL_START : KERNEL_START + orig_k_used]

    assert romfs_checksum(orig_kernel[:512]) == 0, "orig romfs sb checksum mismatch!"
    assert romfs_checksum(orig_kernel[0x60:0x80]) == 0, "orig romfs entry checksum mismatch!"

    # 1. Decompress ecos.bin
    ecos = bytearray(
        lzma.LZMADecompressor(format=lzma.FORMAT_ALONE).decompress(orig_kernel[0x80:])
    )
    print(f"Decompressed ecos.bin: {len(ecos)} bytes")

    # 2a. Patch Internet submenu -> IPTV only (count=1)
    assert struct.unpack_from("<H", ecos, 0x03B54C)[0] == 0x6057, "Unexpected ins at 0x03B54C"
    assert struct.unpack_from("<I", ecos, 0x03B224)[0] == 0x904F7E20, "Unexpected ptr at 0x03B224"
    struct.pack_into("<H", ecos, 0x03B54C, 0x6017)      # movi r7, 1
    struct.pack_into("<I", ecos, 0x03B224, 0x904F7E3C)  # "IPTV"
    print("Patched Internet menu: IPTV only (count=1).")

    # 2b. Align language table (0x595040) & Option OSD language count (0x4DFBBC)
    #     Keep all 5 slots non-NULL so fixed-5 audio/subtitle strcpy loop (0x056B72) is 100% safe.
    orig_langs = struct.unpack_from("<5I", ecos, 0x595040)
    assert orig_langs == (
        0x904F32F4,  # Ukrainian
        0x904F32E8,  # Bulgarian
        0x904F1CB4,  # English
        0x904F32D0,  # German
        0x904F32A4,  # Russian
    ), f"Unexpected language table at 0x595040: {[hex(x) for x in orig_langs]}"
    struct.pack_into(
        "<5I",
        ecos,
        0x595040,
        0x904F32F4,  # [0] Ukrainian
        0x904F1CB4,  # [1] English
        0x904F32A4,  # [2] Russian
        0x904F32F4,  # [3] Ukrainian (maps stale DATA index 3 -> Ukrainian)
        0x904F32F4,  # [4] Ukrainian (maps stale DATA index 4 -> Ukrainian on first boot)
    )
    assert struct.unpack_from("<I", ecos, 0x4DFBBC)[0] == 5, "Unexpected OSD language count at 0x4DFBBC"
    struct.pack_into("<I", ecos, 0x4DFBBC, 3)

    # Fix Option menu Right/Left bounds check when DATA holds stale osd_lang >= 3 (e.g. 4):
    # - Right arrow (0x0567C2..0x0567C6): replace `subi r5,1; cmpne r7,r5` (0x2405, 0x0F57)
    #   with `subi r5,2; cmphs r5,r7` (0x2415, 0x0C75) so ANY r7 >= max_count-1 wraps to 0 (never hits NULL slot 5).
    assert struct.unpack_from("<2H", ecos, 0x0567C2) == (0x2405, 0x0F57), "Unexpected Option Right opcodes"
    struct.pack_into("<2H", ecos, 0x0567C2, 0x2415, 0x0C75)

    # - Left arrow (0x0567E4..0x0567EC): clamp stale r7 >= max_count directly to max_count-1 (2 = Russian)
    #   instead of stepping down 4->3->2->1->0 through safety slots.
    assert struct.unpack_from("<4H", ecos, 0x0567E4) == (0x2407, 0x9706, 0x8700, 0xF7CE), "Unexpected Option Left opcodes"
    struct.pack_into("<4H", ecos, 0x0567E4, 0x0C57, 0xE7CD, 0x1275, 0xF7CB)
    print("Patched OSD language table & Right/Left bounds clamping: [0=UA, 1=EN, 2=RU] (count=3).")

    # 2c. Patch System Info SW Ver (0x4F68A0) and dynamic Build Time (0x4F6844)
    assert ecos[0x4F68A0:0x4F68AD] == b"V%d.%d.%d.%d\x00", "Unexpected SW Ver format string"
    assert len(SW_VERSION_BYTES) <= 16
    ecos[0x4F68A0 : 0x4F68A0 + len(SW_VERSION_BYTES)] = SW_VERSION_BYTES

    assert ecos[0x4F6844:0x4F6856] == b"%02d-%02d-%04d %s\x00", "Unexpected Build Time format string"
    build_time_str = datetime.now().strftime("%d-%m-%Y %H:%M")
    build_time = build_time_str.encode("ascii") + b"\x00"
    assert len(build_time) <= 18
    ecos[0x4F6844 : 0x4F6844 + len(build_time)] = build_time
    print(f"Patched System Info: SW Ver='{SW_VERSION_BYTES[:-1].decode()}', Build Time='{build_time_str}'.")

    # 2d. Move USB & Wi-Fi status prompt icons to top-right next to Mute (804..879, 40..101)
    #     USB -> (890, 46) [36x49], Wi-Fi -> (936, 50) [30x41] (verified C-SKY v1 movi r3, N; nop)
    assert struct.unpack_from("<I", ecos, 0x082954)[0] == 0x38C, "Unexpected USB X"
    struct.pack_into("<I", ecos, 0x082954, 890)
    for y_off in (0x0828A2, 0x0828CA, 0x0828E8):
        assert ecos[y_off : y_off + 4] == b"\x93\x2C\xE3\x25", f"Unexpected USB Y @ 0x{y_off:X}"
        struct.pack_into("<HH", ecos, y_off, 0x62E3, 0x1200)  # movi r3, 46; nop

    assert struct.unpack_from("<I", ecos, 0x082AE0)[0] == 0x38C, "Unexpected Wi-Fi X"
    struct.pack_into("<I", ecos, 0x082AE0, 936)
    for y_off in (0x082A62, 0x082A88):
        assert ecos[y_off : y_off + 4] == b"\x73\x65\x33\x15", f"Unexpected Wi-Fi Y @ 0x{y_off:X}"
        struct.pack_into("<HH", ecos, y_off, 0x6323, 0x1200)  # movi r3, 50; nop
    print("Moved status icons to top-right row: Mute(804,40) | USB(890,46) | Wi-Fi(936,50).")

    # 3. Recompress with LZMA_ALONE extreme preset for maximum flash headroom
    filters = [
        {
            "id": lzma.FILTER_LZMA1,
            "lc": 3,
            "lp": 0,
            "pb": 2,
            "dict_size": 8 * 1024 * 1024,
            "preset": 9 | lzma.PRESET_EXTREME,
        }
    ]
    comp = bytearray(lzma.compress(bytes(ecos), format=lzma.FORMAT_ALONE, filters=filters))
    struct.pack_into("<Q", comp, 5, 0xFFFFFFFFFFFFFFFF)
    assert comp[0] == 0x5D, f"Unexpected LZMA props: 0x{comp[0]:02X}"

    rt = lzma.LZMADecompressor(format=lzma.FORMAT_ALONE).decompress(bytes(comp))
    assert rt == bytes(ecos), "LZMA round-trip mismatch!"
    print(f"Compressed ecos.bin.lzma (PRESET_EXTREME): {len(comp)} bytes (round-trip OK)")

    # 4. Pack -rom1fs- and pad to 1024-byte boundary
    romfs = bytearray(build_romfs_single(bytes(comp), orig_kernel[:0x80]))
    if len(romfs) & 0x3FF:
        romfs.extend(b"\x00" * (0x400 - (len(romfs) & 0x3FF)))
    assert len(romfs) <= KERNEL_MAX_SIZE, f"KERNEL too large: {len(romfs)} > {KERNEL_MAX_SIZE}"
    free_kb = (KERNEL_MAX_SIZE - len(romfs)) / 1024
    print(
        f"Packed KERNEL romfs: {len(romfs)} bytes (0x{len(romfs):X}, "
        f"{len(romfs)*100/KERNEL_MAX_SIZE:.1f}%, headroom={free_kb:.1f} KB)"
    )

    # 5. Assemble final firmware binary
    buf = bytearray(fw)
    buf[KERNEL_START : KERNEL_START + len(romfs)] = romfs
    buf[KERNEL_START + len(romfs) : KERNEL_START + KERNEL_MAX_SIZE] = b"\xFF" * (
        KERNEL_MAX_SIZE - len(romfs)
    )

    struct.pack_into(">I", buf, KERNEL_ENTRY_OFF + 12, len(romfs))
    struct.pack_into(">I", buf, KERNEL_CRC_OFF, zlib.crc32(romfs) & 0xFFFFFFFF)
    table_crc = zlib.crc32(buf[TABLE_OFF:TABLE_CRC_OFF]) & 0xFFFFFFFF
    struct.pack_into(">I", buf, TABLE_CRC_OFF, table_crc)

    out_bytes = bytes(buf)
    verify_firmware_image(out_bytes, OUT_BIN.name)
    OUT_BIN.write_bytes(out_bytes)
    print(f"Saved: {OUT_BIN} ({len(out_bytes)} bytes)")


if __name__ == "__main__":
    main()
