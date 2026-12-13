#!/usr/bin/env python3
"""Extract the client's FrameXML into .private: the hole finder and the linter
read the game's own names in it.

FrameXML is Blizzard's code: it is written only under the repository's ignored
.private directory (or another folder outside the repository and the client),
never committed. Only Data/*.MPQ archives are read. DLLs and executables are
never opened, and no client file is hashed.
"""
from __future__ import annotations

import sys
sys.dont_write_bytecode = True
import argparse
import bz2
import json
import re
import struct
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

# The base archives the client opens, lowest priority first (ENGINE_REFERENCE,
# Data archives); archive_order() puts the patches above them.
BASE_ARCHIVES = ['dbc.MPQ', 'speech.MPQ', 'fonts.MPQ', 'interface.MPQ', 'misc.MPQ',
                 'sound.MPQ', 'wmo.MPQ', 'terrain.MPQ', 'texture.MPQ', 'model.MPQ']

class MPQArchive:
    """Self-contained standard-library MPQ reader for WoW 1.12.1 archives."""

    def __init__(self, path: Path | str) -> None:
        self.file = open(path, "rb")
        try:
            self.header = self._read_header()
            self.hash_table = self._read_table("hash")
            self.block_table = self._read_table("block")
        except Exception:
            self.file.close()
            raise
        self.index = {}
        for entry in self.hash_table:
            block_idx, locale = entry[4], entry[2]
            if block_idx < len(self.block_table) and locale in (0, 1033):
                key = (entry[0], entry[1])
                if key not in self.index or locale == 0:
                    self.index[key] = entry

    def close(self) -> None:
        self.file.close()

    @staticmethod
    def _prepare_crypt_table() -> dict[int, int]:
        table = {}
        seed = 0x00100001
        for i in range(256):
            idx = i
            for _ in range(5):
                seed = (seed * 125 + 3) % 0x2AAAAB
                t1 = (seed & 0xFFFF) << 0x10
                seed = (seed * 125 + 3) % 0x2AAAAB
                t2 = (seed & 0xFFFF)
                table[idx] = t1 | t2
                idx += 0x100
        return table

    _CRYPT_TABLE = _prepare_crypt_table()

    @classmethod
    def _hash(cls, string: str, hash_type: str) -> int:
        types = {"TABLE_OFFSET": 0, "HASH_A": 1, "HASH_B": 2, "TABLE": 3}
        seed1 = 0x7FED7FED
        seed2 = 0xEEEEEEEE
        for ch in string.upper():
            c = ord(ch) if isinstance(ch, str) else ch
            val = cls._CRYPT_TABLE[(types[hash_type] << 8) + c]
            seed1 = (val ^ (seed1 + seed2)) & 0xFFFFFFFF
            seed2 = (c + seed1 + seed2 + (seed2 << 5) + 3) & 0xFFFFFFFF
        return seed1

    @classmethod
    def _decrypt(cls, data: bytes, key: int) -> bytes:
        seed1 = key & 0xFFFFFFFF
        seed2 = 0xEEEEEEEE
        count = len(data) // 4
        words = list(struct.unpack(f"<{count}I", data[:count * 4]))
        for i in range(count):
            seed2 = (seed2 + cls._CRYPT_TABLE[0x400 + (seed1 & 0xFF)]) & 0xFFFFFFFF
            val = (words[i] ^ (seed1 + seed2)) & 0xFFFFFFFF
            seed1 = (((~seed1 << 0x15) + 0x11111111) | (seed1 >> 0x0B)) & 0xFFFFFFFF
            seed2 = (val + seed2 + (seed2 << 5) + 3) & 0xFFFFFFFF
            words[i] = val
        res = struct.pack(f"<{count}I", *words)
        return res + data[count * 4:]

    def _read_header(self) -> dict:
        magic = self.file.read(4)
        if magic == b"MPQ\x1a":
            self.file.seek(0)
            data = self.file.read(32)
            fields = struct.unpack("<4s2I2H4I", data)
            return {
                "offset": 0,
                "header_size": fields[1],
                "archive_size": fields[2],
                "format_version": fields[3],
                "sector_size_shift": fields[4],
                "hash_table_offset": fields[5],
                "block_table_offset": fields[6],
                "hash_table_entries": fields[7],
                "block_table_entries": fields[8],
            }
        elif magic == b"MPQ\x1b":
            self.file.seek(0)
            ud_data = self.file.read(16)
            ud = struct.unpack("<4s3I", ud_data)
            header_offset = ud[2]
            self.file.seek(header_offset)
            data = self.file.read(32)
            fields = struct.unpack("<4s2I2H4I", data)
            return {
                "offset": header_offset,
                "header_size": fields[1],
                "archive_size": fields[2],
                "format_version": fields[3],
                "sector_size_shift": fields[4],
                "hash_table_offset": fields[5],
                "block_table_offset": fields[6],
                "hash_table_entries": fields[7],
                "block_table_entries": fields[8],
            }
        raise ValueError("Invalid MPQ magic")

    def _read_table(self, table_type: str) -> list:
        offset = self.header[f"{table_type}_table_offset"] + self.header["offset"]
        count = self.header[f"{table_type}_table_entries"]
        key = self._hash(f"({table_type} table)", "TABLE")
        self.file.seek(offset)
        raw = self.file.read(count * 16)
        dec = self._decrypt(raw, key)
        if table_type == "hash":
            return [struct.unpack("<2I2HI", dec[i*16:(i+1)*16]) for i in range(count)]
        else:
            return [struct.unpack("<4I", dec[i*16:(i+1)*16]) for i in range(count)]

    @staticmethod
    def _unpack_sector(data: bytes, expected: int, flags: int) -> bytes:
        if len(data) == expected:
            return data
        if not data:
            raise ValueError("Empty sector")
        mask = data[0]
        if mask == 2:
            decomp = zlib.decompress(data[1:])
        elif mask == 16:
            decomp = bz2.decompress(data[1:])
        else:
            raise ValueError(f"Unsupported compression mask: {mask}")
        return decomp

    def read_file(self, filename: str) -> bytes | None:
        ha = self._hash(filename, "HASH_A")
        hb = self._hash(filename, "HASH_B")
        entry = self.index.get((ha, hb))
        if entry is None:
            return None
        block = self.block_table[entry[4]]
        offset, arch_size, size, flags = block[0], block[1], block[2], block[3]
        if not (flags & 0x80000000) or (flags & 0x02000000):
            return None
        if size == 0 or arch_size == 0:
            return b""
        self.file.seek(offset + self.header["offset"])
        data = self.file.read(arch_size)
        if len(data) != arch_size:
            return None

        key = self._hash(filename.replace("/", "\\").split("\\")[-1], "TABLE")
        if flags & 0x00020000:
            key = ((key + offset) ^ size) & 0xFFFFFFFF
        encrypted = bool(flags & 0x00010000)

        if flags & 0x01000000:
            if encrypted:
                data = self._decrypt(data, key)
            return self._unpack_sector(data, size, flags)

        sector_size = 512 << self.header["sector_size_shift"]
        num_sectors = (size + sector_size - 1) // sector_size
        compressed = bool(flags & 0x00000200)

        if compressed:
            crc = bool(flags & 0x04000000)
            table_size = 4 * (num_sectors + 1 + (1 if crc else 0))
            pos_data = data[:table_size]
            if encrypted:
                pos_data = self._decrypt(pos_data, key - 1)
            positions = struct.unpack(f"<{len(pos_data)//4}I", pos_data)
        else:
            positions = tuple(range(0, size, sector_size)) + (size,)

        buf = bytearray()
        for idx in range(num_sectors):
            sec_data = data[positions[idx]:positions[idx+1]]
            if encrypted:
                sec_data = self._decrypt(sec_data, key + idx)
            expected = min(sector_size, size - len(buf))
            buf.extend(self._unpack_sector(sec_data, expected, flags))

        return bytes(buf)


def client_file(root: Path, filename: str) -> Path:
    """Match Windows file identity on case-sensitive fixture hosts as well."""
    expected = root / filename
    if expected.is_file() or not root.is_dir():
        return expected
    return next((path for path in root.iterdir() if path.name.casefold() == filename.casefold()), expected)


def archive_order(data_dir: Path) -> list[Path]:
    """The archives the client opens, lowest priority first, so a later one
    overrides an earlier one: the base archives, patch.MPQ, then every
    patch-?.MPQ by name with case ignored (ENGINE_REFERENCE, Data archives)."""
    if not data_dir.is_dir():
        return []
    patches = sorted((path for path in data_dir.iterdir() if re.fullmatch(r"patch-.\.mpq", path.name, re.I)),
                     key=lambda path: path.name.lower())
    named = [client_file(data_dir, name) for name in BASE_ARCHIVES + ["patch.MPQ"]]
    return [path for path in named + patches if path.is_file()]


DEFAULT_OUTPUT = ROOT / ".private" / "framexml"


def inside(path: Path, root: Path) -> bool:
    return path == root or root in path.parents


def checked_output(output: Path, client: Path) -> Path:
    output = output.resolve()
    if inside(output, client.resolve()):
        raise ValueError("Output must be outside the client directory")
    if inside(output, ROOT) and not inside(output, (ROOT / ".private").resolve()):
        raise ValueError("Blizzard FrameXML may only be written under .private, never into the repository")
    return output


def extract(client: Path, names: list[str], output: Path, prune: bool = False) -> dict:
    """Read each name from the archives in load order; the last archive wins.
    The record names what is new, changed and, with prune, removed since the
    last extraction into this folder: prune deletes the files the client no
    longer loads, unless an archive could not be read."""
    found: dict[str, tuple[str, bytes]] = {}
    errors = []
    for path in archive_order(client / "Data"):
        archive = None
        try:
            archive = MPQArchive(path)
            for name in names:
                blob = archive.read_file(name)
                if blob is not None:
                    found[name] = (path.name, blob)
        except Exception as error:  # A damaged archive must not hide the others.
            errors.append({"archive": path.name, "error": str(error)})
        finally:
            if archive is not None:
                archive.close()
    sources = output / "sources.json"
    before = list(json.loads(sources.read_text("utf-8"))["files"]) if sources.is_file() else []
    changes = {"new": [], "changed": [], "removed": []}
    files = {}
    for name, (archive_name, blob) in sorted(found.items()):
        destination = output / Path(*name.split("\\"))
        if destination.is_file():
            if destination.read_bytes() != blob:
                changes["changed"].append(name)
        elif before:
            changes["new"].append(name)
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes(blob)
        files[name] = {"archive": archive_name, "bytes": len(blob)}
    if prune and not errors:
        for name in sorted(set(before) - set(found)):
            (output / Path(*name.split("\\"))).unlink(missing_ok=True)
            changes["removed"].append(name)
    record = {"client": str(client.resolve()), "files": files,
              "missing": sorted(set(names) - set(found)), "archive_errors": errors, "changes": changes,
              "note": "Blizzard code for local tests only; never commit these files."}
    output.mkdir(parents=True, exist_ok=True)
    (output / "sources.json").write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")
    return record


def all_framexml(client: Path) -> list[str]:
    """Every file FrameXML.toc loads, following XML Script and Include files."""
    archives = []
    for path in archive_order(client / "Data"):
        try:
            archives.append(MPQArchive(path))
        except Exception:  # A damaged archive must not hide the others.
            pass

    def read_latest(name):
        blob = None
        for archive in archives:
            try:
                blob = archive.read_file(name) or blob
            except Exception:
                pass
        return blob

    # FrameXML, then each load-on-demand Blizzard addon the client has a folder for.
    tocs = ["Interface\\FrameXML\\FrameXML.toc"]
    addons = client / "Interface" / "AddOns"
    if addons.is_dir():
        tocs += ["Interface\\AddOns\\%s\\%s.toc" % (d.name, d.name)
                 for d in sorted(addons.iterdir()) if d.is_dir() and d.name.startswith("Blizzard_")]
    try:
        names, seen, queue = [], set(), []
        for toc in tocs:
            blob = read_latest(toc)
            if blob is None:
                continue
            names.append(toc)
            folder = toc.rsplit("\\", 1)[0]
            queue += [folder + "\\" + line.strip() for line in blob.decode("latin-1").splitlines()
                      if line.strip() and not line.startswith("#")]
        while queue:
            name = queue.pop(0)
            if name.lower() in seen:
                continue
            seen.add(name.lower())
            names.append(name)
            if name.lower().endswith(".xml"):
                data = read_latest(name)
                if data is None:
                    continue
                folder = name.rsplit("\\", 1)[0]
                for match in re.finditer(r'<(?:Script|Include)\s+file="([^"]+)"', data.decode("latin-1")):
                    queue.append(folder + "\\" + match.group(1).replace("/", "\\"))
        return names
    finally:
        for archive in archives:
            archive.close()


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--client", type=Path, required=True, help="Client root containing Data/*.MPQ")
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT, help="Destination; default .private/framexml")
    parser.add_argument("--file", action="append", default=[], metavar="NAME",
                        help="Extra archive path, e.g. Interface\\FrameXML\\BuffFrame.lua (repeatable)")
    parser.add_argument("--all", action="store_true",
                        help="Every file FrameXML.toc loads; find_holes.py reads them for Blizzard's globals. "
                             "Files of the last extraction that the client no longer loads are deleted")
    args = parser.parse_args(argv)
    try:
        if not (args.client / "Data").is_dir():
            raise ValueError(f"No Data directory under {args.client}")
        output = checked_output(args.output, args.client)
        names = list(dict.fromkeys([name.replace("/", "\\") for name in args.file]
                                   + (all_framexml(args.client) if args.all else [])))
        if not names:
            raise ValueError("nothing to extract: give --all, or --file")
        record = extract(args.client, names, output, prune=args.all)
    except (OSError, ValueError) as error:
        print(f"FrameXML extraction failed: {error}", file=sys.stderr)
        return 2
    print(f"FrameXML: {len(record['files'])} extracted, {len(record['missing'])} missing, "
          f"{len(record['archive_errors'])} archive errors -> {output}")
    for kind, changed in record["changes"].items():
        for name in changed:
            print(f"  {kind}: {name}")
    return int(bool(record["missing"] or record["archive_errors"]))


if __name__ == "__main__":
    raise SystemExit(main())
