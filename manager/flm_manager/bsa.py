"""Bethesda archives (.bsa, versions 103 and 104), read and written natively.

Fallout 3 and New Vegas use version 104; Oblivion-era tools also wrote 103,
which both games read. Layout, front to back:

    header           36 bytes
    folder records   16 bytes each: name hash, file count, offset
    folder blocks    per folder: its name (length byte, text, NUL) when flag 0x1,
                     then 16-byte file records: name hash, size, data offset
    file names       NUL-terminated, in record order, when flag 0x2
    file data        per file: with flag 0x100 (104 only) a length-prefixed
                     "folder\\name" first; then, if compressed, the original
                     size as 4 bytes and a zlib stream

A file is compressed when archive flag 0x4 is set, unless bit 30 of its size
is set, which flips that for the one file. Records stay in hash order, which
the game relies on for lookups, so rewriting never re-sorts an archive.

A few files in the vanilla archives were packed wrong by Bethesda's tool: the
zlib stream stops before its end marker. The game inflates exactly the
original size and never looks for the marker, so those files load fine. We
do the same. A file that cannot give its full original size is kept
compressed, byte for byte, with bit 30 flipping it back, so the game reads it
exactly as it did before.

The games cannot read an archive much past 2 GB (their file offsets are signed
32-bit numbers). New Vegas has archives that would grow past that once
uncompressed, so decompress() writes those as several.
"""

from __future__ import annotations

import os
import struct
import zlib
from dataclasses import dataclass, field
from pathlib import Path
from typing import BinaryIO, Callable

MAGIC = b"BSA\x00"
HEADER = struct.Struct("<4sIIIIIIIHH")
FOLDER_RECORD = struct.Struct("<QII")
FILE_RECORD = struct.Struct("<QII")

FLAG_DIR_NAMES = 0x1
FLAG_FILE_NAMES = 0x2
FLAG_COMPRESSED = 0x4
FLAG_EMBED_NAMES = 0x100   # version 104 only

SIZE_TOGGLE = 0x40000000
SIZE_MASK = 0x3FFFFFFF

# The most one archive may hold. A little under the engine's 2 GiB.
MAX_ARCHIVE = 2_000_000_000

# Content types for the header's file flags
CONTENT_MESHES = 0x1
CONTENT_TEXTURES = 0x2


class BsaError(Exception):
    pass


def name_hash(name: str, is_folder: bool = False) -> int:
    """The 64-bit name hash Bethesda's archives sort and look files up by."""
    name = name.lower().replace("/", "\\")
    if is_folder:
        root, ext = name, ""
    else:
        dot = name.rfind(".")
        root, ext = (name[:dot], name[dot:]) if dot > 0 else (name, "")
    b = root.encode("cp1252", errors="replace")
    e = ext.encode("cp1252", errors="replace")
    low = 0
    if b:
        low = b[-1] | ((b[-2] << 8) if len(b) > 2 else 0) | (len(b) << 16) | (b[0] << 24)
    if ext == ".kf":
        low |= 0x80
    elif ext == ".nif":
        low |= 0x8000
    elif ext == ".dds":
        low |= 0x8080
    elif ext == ".wav":
        low |= 0x80000000
    mid = 0
    for c in b[1:-2]:
        mid = (mid * 0x1003F + c) & 0xFFFFFFFF
    tail = 0
    for c in e:
        tail = (tail * 0x1003F + c) & 0xFFFFFFFF
    high = (mid + tail) & 0xFFFFFFFF
    return (high << 32) | (low & 0xFFFFFFFF)


@dataclass
class Entry:
    name: str
    hash: int
    size_field: int      # as stored, flags included
    offset: int

    @property
    def stored_size(self) -> int:
        return self.size_field & SIZE_MASK


@dataclass
class Folder:
    name: str
    hash: int
    files: list[Entry] = field(default_factory=list)


@dataclass
class Archive:
    path: Path
    version: int
    flags: int
    content: int
    folders: list[Folder]

    @property
    def embeds_names(self) -> bool:
        return self.version == 104 and bool(self.flags & FLAG_EMBED_NAMES)

    def compressed(self, e: Entry) -> bool:
        return bool(self.flags & FLAG_COMPRESSED) != bool(e.size_field & SIZE_TOGGLE)

    def entries(self):
        for folder in self.folders:
            for e in folder.files:
                yield folder, e

    def any_compressed(self) -> bool:
        return any(self.compressed(e) for _, e in self.entries())

    def needs_decompress(self) -> bool:
        """Compressed as a whole. Bethesda marks compression with the archive flag;
        decompress clears it and leaves only damaged files compressed, one by one."""
        return bool(self.flags & FLAG_COMPRESSED) and self.any_compressed()


def is_compressed(path: Path) -> bool:
    """Whether the archive is compressed as a whole, from its header alone (fast enough for a status check)."""
    with open(path, "rb") as f:
        head = f.read(HEADER.size)
    if len(head) < HEADER.size:
        raise BsaError(f"{path.name}: too short to be an archive")
    magic, version, _, flags, *_ = HEADER.unpack(head)
    if magic != MAGIC or version not in (103, 104):
        raise BsaError(f"{path.name}: not a version 103/104 archive")
    return bool(flags & FLAG_COMPRESSED)


def read(path: Path) -> Archive:
    """The archive's table of contents. Data is read on demand by read_file."""
    with open(path, "rb") as f:
        head = f.read(HEADER.size)
        if len(head) < HEADER.size:
            raise BsaError(f"{path.name}: too short to be an archive")
        magic, version, offset, flags, nfolders, nfiles, fold_len, name_len, content, _ = HEADER.unpack(head)
        if magic != MAGIC or version not in (103, 104):
            raise BsaError(f"{path.name}: not a version 103/104 archive")
        f.seek(offset)
        records = [FOLDER_RECORD.unpack(f.read(FOLDER_RECORD.size)) for _ in range(nfolders)]
        folders: list[Folder] = []
        for fhash, count, _ in records:
            name = ""
            if flags & FLAG_DIR_NAMES:
                length = f.read(1)[0]
                name = f.read(length).rstrip(b"\x00").decode("cp1252", errors="replace")
            folder = Folder(name, fhash)
            for _ in range(count):
                h, size, off = FILE_RECORD.unpack(f.read(FILE_RECORD.size))
                folder.files.append(Entry("", h, size, off))
            folders.append(folder)
        if flags & FLAG_FILE_NAMES:
            names = f.read(name_len).split(b"\x00")
            i = 0
            for folder in folders:
                for e in folder.files:
                    e.name = names[i].decode("cp1252", errors="replace") if i < len(names) else ""
                    i += 1
        if sum(len(fo.files) for fo in folders) != nfiles:
            raise BsaError(f"{path.name}: file count does not match its records")
    return Archive(path, version, flags, content, folders)


def _split_stored(archive: Archive, f: BinaryIO, e: Entry) -> tuple[bytes, bytes, int | None]:
    """(embedded name prefix, payload, original size if compressed) for one entry."""
    f.seek(e.offset)
    blob = f.read(e.stored_size)
    prefix = b""
    if archive.embeds_names:
        n = blob[0]
        prefix, blob = blob[: n + 1], blob[n + 1 :]
    if archive.compressed(e):
        (original,) = struct.unpack("<I", blob[:4])
        return prefix, blob[4:], original
    return prefix, blob, None


@dataclass
class Inflated:
    data: bytes | None   # None when the full original size could not be had
    complete_stream: bool


def inflate(payload: bytes, original: int) -> Inflated:
    """Inflates the way the game does: up to the original size, without requiring the end marker."""
    d = zlib.decompressobj()
    try:
        data = d.decompress(payload, original)
    except zlib.error:
        return Inflated(None, False)
    if len(data) != original:
        return Inflated(None, d.eof)
    return Inflated(data, d.eof)


def read_file(archive: Archive, f: BinaryIO, e: Entry) -> bytes:
    """One file's contents, uncompressed."""
    _, payload, original = _split_stored(archive, f, e)
    if original is None:
        return payload
    got = inflate(payload, original)
    if got.data is None:
        raise BsaError(f"{archive.path.name}: {e.name} is damaged: it does not inflate to its {original} bytes")
    return got.data


def _layout(flags: int, folders: list[Folder]) -> tuple[int, int, int, list[int]]:
    """Offsets for a rewrite: (folder name total, file name total, first data offset, per-folder block offsets)."""
    fold_len = sum(len(fo.name.encode("cp1252", errors="replace")) + 1 for fo in folders) if flags & FLAG_DIR_NAMES else 0
    name_len = sum(len(e.name.encode("cp1252", errors="replace")) + 1 for fo in folders for e in fo.files) if flags & FLAG_FILE_NAMES else 0
    at = HEADER.size + FOLDER_RECORD.size * len(folders)
    blocks = []
    for fo in folders:
        blocks.append(at)
        if flags & FLAG_DIR_NAMES:
            at += 1 + len(fo.name.encode("cp1252", errors="replace")) + 1
        at += FILE_RECORD.size * len(fo.files)
    at += name_len
    return fold_len, name_len, at, blocks


def _write(path: Path, version: int, flags: int, content: int, folders: list[Folder],
           payloads: Callable[[int, int], tuple[bytes, int]]) -> None:
    """Writes an archive whose file data comes from payloads(folder index, file index) -> (bytes, size field).

    Where the data starts depends only on names, so the data goes first and
    the records, which need each file's size, are written after it. That
    lets a size be decided while the file is being inflated.
    """
    fold_len, name_len, data_at, blocks = _layout(flags, folders)
    nfiles = sum(len(fo.files) for fo in folders)
    tmp = path.with_name(path.name + ".flm-tmp")
    try:
        with open(tmp, "wb") as out:
            out.seek(data_at)
            records: list[list[tuple[int, int]]] = []
            offset = data_at
            for fi, fo in enumerate(folders):
                row = []
                for ei in range(len(fo.files)):
                    blob, size_field = payloads(fi, ei)
                    if len(blob) != size_field & SIZE_MASK:
                        raise BsaError(f"{path.name}: size field does not match the data written")
                    out.write(blob)
                    row.append((size_field, offset))
                    offset += len(blob)
                records.append(row)
            out.seek(0)
            out.write(HEADER.pack(MAGIC, version, HEADER.size, flags, len(folders), nfiles, fold_len, name_len, content, 0))
            for fo, block in zip(folders, blocks):
                out.write(FOLDER_RECORD.pack(fo.hash, len(fo.files), block + name_len))
            for fo, row in zip(folders, records):
                if flags & FLAG_DIR_NAMES:
                    raw = fo.name.encode("cp1252", errors="replace") + b"\x00"
                    out.write(bytes([len(raw)]) + raw)
                for e, (size_field, at) in zip(fo.files, row):
                    out.write(FILE_RECORD.pack(e.hash, size_field, at))
            if flags & FLAG_FILE_NAMES:
                for fo in folders:
                    for e in fo.files:
                        out.write(e.name.encode("cp1252", errors="replace") + b"\x00")
            if out.tell() != data_at:
                raise BsaError(f"{path.name}: header and records ran past the data")
        os.replace(tmp, path)
    except BaseException:
        tmp.unlink(missing_ok=True)
        raise


Slice = tuple[int, int, int]   # folder index, first file, end file


def uncompressed_sizes(archive: Archive) -> list[list[int]]:
    """Per folder, what each file takes up once stored uncompressed (its embedded name included)."""
    out = []
    with open(archive.path, "rb") as f:
        for fo in archive.folders:
            row = []
            for e in fo.files:
                if not archive.compressed(e):
                    row.append(e.stored_size)
                    continue
                f.seek(e.offset)
                name = 0
                if archive.embeds_names:
                    name = f.read(1)[0] + 1
                    f.seek(e.offset + name)
                (original,) = struct.unpack("<I", f.read(4))
                # A damaged file is kept as stored, which may be the larger of the two
                row.append(max(name + original, e.stored_size))
            out.append(row)
    return out


def plan_parts(archive: Archive, sizes: list[list[int]], limit: int) -> list[list[Slice]]:
    """Splits the archive's files into parts of at most limit bytes, in order.

    Folders stay whole where they fit in one part. Order is kept, so every
    part is sorted by hash as the game needs.
    """
    parts: list[list[Slice]] = [[]]
    room = limit - HEADER.size
    for fi, fo in enumerate(archive.folders):
        head = FOLDER_RECORD.size + len(fo.name) + 2
        costs = [size + FILE_RECORD.size + len(e.name) + 1 for size, e in zip(sizes[fi], fo.files)]
        whole = head + sum(costs)
        if whole > room and whole <= limit - HEADER.size and parts[-1]:
            parts.append([])
            room = limit - HEADER.size
        if whole <= room:
            parts[-1].append((fi, 0, len(fo.files)))
            room -= whole
            continue
        # A folder bigger than a whole part: fill parts file by file
        start = 0
        room -= head
        for ei, cost in enumerate(costs):
            if cost > room and (ei > start or parts[-1]):
                if ei > start:
                    parts[-1].append((fi, start, ei))
                parts.append([])
                room = limit - HEADER.size - head
                start = ei
            room -= cost
        parts[-1].append((fi, start, len(fo.files)))
    return parts


@dataclass
class DecompressResult:
    inflated: int = 0
    kept: list[str] = field(default_factory=list)       # damaged, left compressed as they were
    no_end_marker: list[str] = field(default_factory=list)  # inflated fine, stream lacked its end


def decompress(src: Path, dest: Path, progress: Callable[[int, int], None] | None = None) -> DecompressResult:
    """Writes src to dest with every file stored uncompressed, where its data allows. dest may be src."""
    archive = read(src)
    return decompress_parts(archive, [[(i, 0, len(fo.files)) for i, fo in enumerate(archive.folders)]], [dest], progress)


def decompress_parts(archive: Archive, parts: list[list[Slice]], dests: list[Path],
                     progress: Callable[[int, int], None] | None = None) -> DecompressResult:
    """Writes the archive's files uncompressed into one archive per part.

    Records, names, hashes, order and flags other than compression stay as
    they were. A damaged file stays compressed, flagged per file.
    """
    flags = archive.flags & ~FLAG_COMPRESSED
    total = sum(len(fo.files) for fo in archive.folders)
    result = DecompressResult()
    done = 0
    with open(archive.path, "rb") as f:
        def payload(folders: list[Folder], fi: int, ei: int) -> tuple[bytes, int]:
            nonlocal done
            fo = folders[fi]
            e = fo.files[ei]
            prefix, data, original = _split_stored(archive, f, e)
            done += 1
            if progress and (done % 200 == 0 or done == total):
                progress(done, total)
            if original is None:
                blob = prefix + data
                return blob, len(blob)
            name = f"{fo.name}\\{e.name}"
            got = inflate(data, original)
            if got.data is None:
                # Keep it exactly as stored; bit 30 marks it compressed now
                # that the archive as a whole is not
                f.seek(e.offset)
                blob = f.read(e.stored_size)
                result.kept.append(name)
                return blob, len(blob) | SIZE_TOGGLE
            if not got.complete_stream:
                result.no_end_marker.append(name)
            result.inflated += 1
            blob = prefix + got.data
            return blob, len(blob)

        for part, dest in zip(parts, dests):
            folders = [Folder(archive.folders[fi].name, archive.folders[fi].hash, archive.folders[fi].files[a:b])
                       for fi, a, b in part]
            _write(dest, archive.version, flags, archive.content, folders,
                   lambda fi, ei, fs=folders: payload(fs, fi, ei))
    return result


def build(path: Path, files: dict[str, bytes], compress: bool = False, version: int = 104, content: int = 0, embed_names: bool = False) -> None:
    """Writes a new archive from {"folder\\name": data}. For tests and the invalidation archive."""
    by_folder: dict[str, list[tuple[str, bytes]]] = {}
    for full, data in files.items():
        full = full.lower().replace("/", "\\")
        folder, _, name = full.rpartition("\\")
        by_folder.setdefault(folder, []).append((name, data))
    folders = []
    blobs: list[list[bytes]] = []
    for fname in sorted(by_folder, key=lambda n: name_hash(n, True)):
        items = sorted(by_folder[fname], key=lambda it: name_hash(it[0]))
        fo = Folder(fname, name_hash(fname, True))
        row = []
        for name, data in items:
            stored = data
            if compress:
                stored = struct.pack("<I", len(data)) + zlib.compress(data)
            if embed_names:
                raw = f"{fname}\\{name}".encode("cp1252")
                stored = bytes([len(raw)]) + raw + stored
            fo.files.append(Entry(name, name_hash(name), len(stored), 0))
            row.append(stored)
        folders.append(fo)
        blobs.append(row)
    flags = FLAG_DIR_NAMES | FLAG_FILE_NAMES | (FLAG_COMPRESSED if compress else 0) | (FLAG_EMBED_NAMES if embed_names else 0)
    _write(path, version, flags, content, folders, lambda fi, ei: (blobs[fi][ei], len(blobs[fi][ei])))


def write_invalidation_archive(path: Path) -> None:
    """A tiny textures archive to put first in SArchiveList, as ArchiveInvalidation Invalidated did.

    Together with bInvalidateOlderFiles=1 this lets loose texture replacers
    win over Fallout - Textures.bsa without an ArchiveInvalidation.txt list.
    """
    build(path, {"flm\\invalidation.txt": b""}, content=CONTENT_TEXTURES)
