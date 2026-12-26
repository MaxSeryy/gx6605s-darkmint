import struct
import zlib
from pathlib import Path

TABLE_OFF = 0x10000
TABLE_SIZE = 0x200


def build_cramfs(root_dir: Path) -> bytes:
    """Build a spec-compliant little-endian cramfs (flags=0x3, 4KB blocks, stock modes)."""
    class Node:
        def __init__(self, path: Path, name: bytes, is_dir: bool):
            self.path = path
            self.name = name
            self.is_dir = is_dir
            self.children = []
            self.size = 0
            self.data_offset = 0
            self.inode_pos = 0

    def scan(p: Path, name: bytes) -> Node:
        n = Node(p, name, p.is_dir())
        if n.is_dir:
            entries = sorted(p.iterdir(), key=lambda x: x.name.encode("utf-8"))
            n.children = [scan(c, c.name.encode("utf-8")) for c in entries]
        else:
            n.size = p.stat().st_size
        return n

    root = scan(root_dir, b"")

    def pad4(b: bytes) -> bytes:
        rem = len(b) & 3
        return b if rem == 0 else b + b"\x00" * (4 - rem)

    out = bytearray(64 + 12)
    total_files = 1
    file_nodes = []
    queue = [root]
    while queue:
        cur = queue.pop(0)
        if not cur.children:
            cur.size = 0
            cur.data_offset = 0
            continue
        cur.data_offset = len(out)
        for ch in cur.children:
            total_files += 1
            ch.inode_pos = len(out)
            out.extend(b"\x00" * 12)
            out.extend(pad4(ch.name))
            if ch.is_dir:
                queue.append(ch)
            else:
                file_nodes.append(ch)
        cur.size = len(out) - cur.data_offset

    total_blocks = 0
    for fn in file_nodes:
        raw = fn.path.read_bytes()
        fn.size = len(raw)
        if fn.size == 0:
            fn.data_offset = 0
            continue
        if len(out) & 3:
            out.extend(b"\x00" * (4 - (len(out) & 3)))
        fn.data_offset = len(out)
        nblocks = (fn.size + 4095) // 4096
        total_blocks += nblocks
        ptrs_pos = len(out)
        out.extend(b"\x00" * (4 * nblocks))
        ptrs = []
        for b_idx in range(nblocks):
            comp = zlib.compress(raw[b_idx * 4096 : (b_idx + 1) * 4096], 9)
            out.extend(comp)
            ptrs.append(len(out))
        for b_idx, ptr in enumerate(ptrs):
            struct.pack_into("<I", out, ptrs_pos + 4 * b_idx, ptr)
        if len(out) & 3:
            out.extend(b"\x00" * (4 - (len(out) & 3)))

    if len(out) & 4095:
        out.extend(b"\x00" * (4096 - (len(out) & 4095)))

    def write_inode(pos: int, node: Node) -> None:
        # Match stock eCos cramfs permissions (0755 dirs, 0744 files)
        mode = 0o040755 if node.is_dir else 0o100744
        padded_len = len(pad4(node.name))
        w1 = node.size & 0xFFFFFF
        w2 = ((padded_len // 4) & 0x3F) | ((node.data_offset // 4) << 6)
        struct.pack_into("<HHII", out, pos, mode, 0, w1, w2)

    write_inode(64, root)
    stack = list(root.children)
    while stack:
        n = stack.pop()
        write_inode(n.inode_pos, n)
        stack.extend(n.children)

    struct.pack_into(
        "<IIII16sIIII16s",
        out,
        0,
        0x28CD3D45,
        len(out),
        0x3,
        0,
        b"Compressed ROMFS",
        0,
        0,
        total_blocks,
        total_files,
        b"Compressed".ljust(16, b"\x00"),
    )
    crc = zlib.crc32(out) & 0xFFFFFFFF
    struct.pack_into("<I", out, 32, crc)
    return bytes(out)


def verify_cramfs_roundtrip(img: bytes, expected_dir: Path) -> None:
    magic, size, flags, _ = struct.unpack("<IIII", img[:16])
    assert magic == 0x28CD3D45 and size == len(img) and flags == 0x3
    stored_crc = struct.unpack("<I", img[32:36])[0]
    tmp = bytearray(img)
    tmp[32:36] = b"\x00\x00\x00\x00"
    assert (zlib.crc32(tmp) & 0xFFFFFFFF) == stored_crc, "cramfs CRC mismatch!"

    def parse_inode(off: int):
        mode, _ = struct.unpack("<HH", img[off : off + 4])
        w1, w2 = struct.unpack("<II", img[off + 4 : off + 12])
        return mode, w1 & 0xFFFFFF, (w2 & 0x3F) << 2, (w2 >> 6) << 2

    def read_file(offset: int, fsize: int) -> bytes:
        if fsize == 0:
            return b""
        nblocks = (fsize + 4095) // 4096
        ptrs = struct.unpack(f"<{nblocks}I", img[offset : offset + 4 * nblocks])
        out = bytearray()
        prev = offset + 4 * nblocks
        for p in ptrs:
            out.extend(zlib.decompress(img[prev:p]))
            prev = p
        return bytes(out[:fsize])

    checked = 0

    def walk(off: int, dsize: int, cur: Path) -> None:
        nonlocal checked
        pos = off
        end = off + dsize
        while pos < end:
            mode, fsize, namelen, offset = parse_inode(pos)
            name = img[pos + 12 : pos + 12 + namelen].rstrip(b"\x00").decode("utf-8")
            p = cur / name
            assert p.exists(), f"Missing path {p}"
            if ((mode >> 12) & 0xF) == 4:
                assert p.is_dir()
                if offset and fsize:
                    walk(offset, fsize, p)
            else:
                assert p.is_file()
                assert read_file(offset, fsize) == p.read_bytes(), f"Content mismatch: {p}"
                checked += 1
            pos += 12 + namelen

    _, rsize, _, roff = parse_inode(64)
    walk(roff, rsize, expected_dir)
    expected_files = sum(1 for f in expected_dir.rglob("*") if f.is_file())
    assert checked == expected_files, f"File count mismatch: {checked} != {expected_files}"


def verify_firmware_image(fw_bytes: bytes, label: str) -> None:
    assert len(fw_bytes) == 4 * 1024 * 1024, f"{label}: bad image size {len(fw_bytes)}"
    pt = fw_bytes[TABLE_OFF : TABLE_OFF + TABLE_SIZE]
    assert pt[:4] == b"\xAA\xBC\xDE\xFA", f"{label}: bad partition magic"
    print(f"\n=== Final Verification: {label} ===")
    for i in range(6):
        ent = pt[5 + i * 24 : 5 + (i + 1) * 24]
        name = ent[:8].rstrip(b"\x00").decode("ascii")
        size, used, start = struct.unpack(">III", ent[8:20])
        stored = struct.unpack(">I", pt[0x19D + i * 4 : 0x19D + (i + 1) * 4])[0]
        if name in ("BOOT", "LOGO", "KERNEL", "ROOT"):
            calc = zlib.crc32(fw_bytes[start : start + used]) & 0xFFFFFFFF
            assert calc == stored, f"{label}: CRC mismatch on {name}"
            print(
                f"  [{i}] {name:<6} used=0x{used:06X} ({used//1024:4d} KB, "
                f"{used*100//size:2d}%) crc=0x{stored:08X} OK"
            )
    table_crc = struct.unpack(">I", pt[0x1FC:0x200])[0]
    assert (zlib.crc32(pt[:0x1FC]) & 0xFFFFFFFF) == table_crc, f"{label}: Table CRC mismatch"
    print(f"  Table CRC32 = 0x{table_crc:08X} OK")
