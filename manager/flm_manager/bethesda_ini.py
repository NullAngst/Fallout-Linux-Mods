"""Reads and edits the game's ini files without disturbing anything else in them.

Fallout.ini and its kin are plain [Section] key=value files, read by the game
without regard to case, in the Windows code page, with CRLF line ends. Only
the lines that change are touched; comments, order, blank lines and line ends
stay as they were.
"""

from __future__ import annotations

from pathlib import Path

ENCODING = "cp1252"


class BethesdaIni:
    def __init__(self, path: Path):
        self.path = path
        self.lines: list[str] = []
        self.newline = "\r\n"
        if path.is_file():
            raw = path.read_bytes().decode(ENCODING, errors="replace")
            if "\r\n" not in raw and "\n" in raw:
                self.newline = "\n"
            self.lines = raw.splitlines()

    # -- reading --

    def _section_span(self, section: str) -> tuple[int, int] | None:
        """(header line, end) of the first [section], end exclusive."""
        want = section.lower()
        start = None
        for i, line in enumerate(self.lines):
            s = line.strip()
            if s.startswith("[") and "]" in s:
                name = s[1:s.index("]")].strip().lower()
                if start is not None:
                    return start, i
                if name == want:
                    start = i
        return (start, len(self.lines)) if start is not None else None

    def _key_line(self, section: str, key: str) -> int | None:
        span = self._section_span(section)
        if not span:
            return None
        want = key.lower()
        for i in range(span[0] + 1, span[1]):
            s = self.lines[i].strip()
            if not s or s.startswith(";") or "=" not in s:
                continue
            if s.split("=", 1)[0].strip().lower() == want:
                return i
        return None

    def get(self, section: str, key: str, default: str | None = None) -> str | None:
        i = self._key_line(section, key)
        if i is None:
            return default
        return self.lines[i].split("=", 1)[1].strip()

    # -- writing --

    def set(self, section: str, key: str, value: str) -> bool:
        """Sets section/key to value. Returns True when the file changes."""
        i = self._key_line(section, key)
        if i is not None:
            old = self.lines[i]
            name = old.split("=", 1)[0]
            new = f"{name}={value}"
            if old.split("=", 1)[1].strip() == value:
                return False
            self.lines[i] = new
            return True
        span = self._section_span(section)
        if span is None:
            if self.lines and self.lines[-1].strip():
                self.lines.append("")
            self.lines += [f"[{section}]", f"{key}={value}"]
            return True
        # After the section's last key, before any trailing blank lines
        at = span[1]
        while at - 1 > span[0] and not self.lines[at - 1].strip():
            at -= 1
        self.lines.insert(at, f"{key}={value}")
        return True

    def remove(self, section: str, key: str) -> bool:
        """Removes section/key. Returns True when the file changes."""
        i = self._key_line(section, key)
        if i is None:
            return False
        del self.lines[i]
        return True

    def text(self) -> str:
        return self.newline.join(self.lines) + self.newline

    def save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_bytes(self.text().encode(ENCODING, errors="replace"))
