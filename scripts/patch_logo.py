import struct
import sys
import zlib
from pathlib import Path
from PIL import Image

BASE_DIR = Path(__file__).resolve().parent.parent
ORIG_BIN = BASE_DIR / "firmware" / "original" / "1st.bin"
DEFAULT_LOGO = BASE_DIR / "assets" / "logos" / "logo_3_retro_bars_sharp.jpg"
DEFAULT_OUT = BASE_DIR / "firmware" / "builds" / "mod_custom_logo.bin"

TABLE_OFF = 0x10000
TABLE_SIZE = 0x200
LOGO_IDX = 2
LOGO_ENTRY_OFF = TABLE_OFF + 5 + LOGO_IDX * 24
LOGO_CRC_OFF = TABLE_OFF + 0x19D + LOGO_IDX * 4
TABLE_CRC_OFF = TABLE_OFF + 0x1FC
LOGO_START = 0x10200
LOGO_MAX_SIZE = 0xFE00


def verify_firmware(data: bytes, label: str) -> None:
    assert len(data) == 4 * 1024 * 1024, f"{label}: unexpected size {len(data)}"
    pt = data[TABLE_OFF : TABLE_OFF + TABLE_SIZE]
    assert pt[:4] == b"\xAA\xBC\xDE\xFA", f"{label}: bad table magic"
    count = pt[4]
    assert count == 6, f"{label}: unexpected partition count {count}"

    print(f"\n=== Verification: {label} ===")
    for i in range(count):
        off = 5 + i * 24
        ent = pt[off : off + 24]
        name = ent[:8].rstrip(b"\x00").decode("ascii")
        size, used, start = struct.unpack(">III", ent[8:20])
        stored_crc = struct.unpack(">I", pt[0x19D + i * 4 : 0x19D + (i + 1) * 4])[0]
        if name in ("BOOT", "LOGO", "KERNEL", "ROOT"):
            calc_crc = zlib.crc32(data[start : start + used]) & 0xFFFFFFFF
            ok = "OK" if calc_crc == stored_crc else "MISMATCH!"
            print(
                f"  [{i}] {name:<6} start=0x{start:06X} size=0x{size:06X} "
                f"used=0x{used:06X} crc=0x{stored_crc:08X} ({ok})"
            )
            assert calc_crc == stored_crc, f"{label}: CRC mismatch on {name}"
        else:
            print(
                f"  [{i}] {name:<6} start=0x{start:06X} size=0x{size:06X} "
                f"used=0x{used:06X} stored=0x{stored_crc:08X} (skip)"
            )

    stored_tcrc = struct.unpack(">I", pt[0x1FC:0x200])[0]
    calc_tcrc = zlib.crc32(pt[:0x1FC]) & 0xFFFFFFFF
    assert calc_tcrc == stored_tcrc, f"{label}: Table CRC mismatch!"
    print(f"  Table CRC32 = 0x{stored_tcrc:08X} (OK)")


def main() -> None:
    logo_path = Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_LOGO
    out_path = Path(sys.argv[2]) if len(sys.argv) > 2 else DEFAULT_OUT

    orig = ORIG_BIN.read_bytes()
    logo = logo_path.read_bytes()

    # Validate JPEG
    assert logo[:3] == b"\xFF\xD8\xFF", "Not a JPEG (bad SOI)"
    assert logo[-2:] == b"\xFF\xD9", "JPEG missing EOI marker"
    assert len(logo) <= LOGO_MAX_SIZE, f"Logo too large: {len(logo)} > {LOGO_MAX_SIZE}"
    with Image.open(logo_path) as im:
        assert im.size == (720, 576), f"Expected 720x576, got {im.size}"
        assert im.mode == "RGB", f"Expected RGB, got {im.mode}"
        assert not im.info.get("progressive", False), "Progressive JPEG not supported"

    # Check original padding byte after original logo
    orig_used = struct.unpack(">I", orig[LOGO_ENTRY_OFF + 12 : LOGO_ENTRY_OFF + 16])[0]
    pad_sample = orig[LOGO_START + orig_used : LOGO_START + orig_used + 16]
    pad_byte = pad_sample[0:1] if len(set(pad_sample)) == 1 else b"\xFF"
    print(f"Original logo used=0x{orig_used:X}, padding byte=0x{pad_byte[0]:02X}")

    buf = bytearray(orig)

    # 1. Replace LOGO partition data + pad remainder
    buf[LOGO_START : LOGO_START + len(logo)] = logo
    buf[LOGO_START + len(logo) : LOGO_START + LOGO_MAX_SIZE] = pad_byte * (
        LOGO_MAX_SIZE - len(logo)
    )

    # 2. Update LOGO Used Size in partition table
    struct.pack_into(">I", buf, LOGO_ENTRY_OFF + 12, len(logo))

    # 3. Update LOGO CRC32
    logo_crc = zlib.crc32(logo) & 0xFFFFFFFF
    struct.pack_into(">I", buf, LOGO_CRC_OFF, logo_crc)

    # 4. Update Table CRC32 (0x10000..0x101FC)
    table_crc = zlib.crc32(buf[TABLE_OFF:TABLE_CRC_OFF]) & 0xFFFFFFFF
    struct.pack_into(">I", buf, TABLE_CRC_OFF, table_crc)

    out_bytes = bytes(buf)
    verify_firmware(orig, "orig_bin/1st.bin")
    verify_firmware(out_bytes, out_path.name)

    # Confirm nothing outside 0x10000..0x20000 changed
    assert out_bytes[:0x10000] == orig[:0x10000], "BOOT area changed!"
    assert out_bytes[0x20000:] == orig[0x20000:], "Area after LOGO changed!"

    out_path.write_bytes(out_bytes)
    print(f"\nSaved: {out_path} ({len(out_bytes)} bytes)")
    print(f"New LOGO size: {len(logo)} bytes (0x{len(logo):04X}), CRC32: 0x{logo_crc:08X}")
    print(f"New Table CRC32: 0x{table_crc:08X}")


if __name__ == "__main__":
    main()
