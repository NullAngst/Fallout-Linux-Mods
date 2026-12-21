"""FOMOD installers: the fomod/ModuleConfig.xml wizard most Nexus mods ship.

This reads the XML into steps, groups and options, works out which options
are required, recommended or unusable, evaluates the conditions (flags set by
earlier choices, which plugins are active), and turns a set of choices into
the list of files to copy. The GUI draws the wizard; the CLI takes defaults.

Authors write these files on Windows, so paths use backslashes, case is
loose and the XML is often UTF-16. All three are handled here.
"""

from __future__ import annotations

import os
import re
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

FileState = Callable[[str], str]   # "Active", "Inactive" or "Missing"


class FomodError(Exception):
    pass


# -- model --

@dataclass
class FileItem:
    source: str          # relative to the folder holding fomod/, backslashes as written
    destination: str     # relative to Data
    is_folder: bool
    priority: int = 0


@dataclass
class Dependency:
    kind: str                          # file, flag, game, se, composite
    operator: str = "And"
    name: str = ""
    value: str = ""
    children: list["Dependency"] = field(default_factory=list)


@dataclass
class Pattern:
    deps: Dependency
    type: str = ""
    files: list[FileItem] = field(default_factory=list)


@dataclass
class Option:
    name: str
    description: str = ""
    image: str = ""
    files: list[FileItem] = field(default_factory=list)
    flags: dict[str, str] = field(default_factory=dict)
    default_type: str = "Optional"
    type_patterns: list[Pattern] = field(default_factory=list)


@dataclass
class Group:
    name: str
    type: str          # SelectAtLeastOne, SelectAtMostOne, SelectExactlyOne, SelectAll, SelectAny
    options: list[Option] = field(default_factory=list)


@dataclass
class Step:
    name: str
    visible: Dependency | None = None
    groups: list[Group] = field(default_factory=list)


@dataclass
class Installer:
    root: Path                     # folder holding fomod/
    name: str = ""
    image: str = ""
    module_deps: Dependency | None = None
    required: list[FileItem] = field(default_factory=list)
    steps: list[Step] = field(default_factory=list)
    conditional: list[Pattern] = field(default_factory=list)
    info: dict[str, str] = field(default_factory=dict)


# -- reading --

def _local(tag: str) -> str:
    return tag.split("}", 1)[-1].lower()


def _children(el: ET.Element, name: str) -> list[ET.Element]:
    return [c for c in el if _local(c.tag) == name]


def _child(el: ET.Element | None, name: str) -> ET.Element | None:
    if el is None:
        return None
    for c in el:
        if _local(c.tag) == name:
            return c
    return None


EMPTY = ET.Element("empty")


def _or_empty(el: ET.Element | None) -> ET.Element:
    return EMPTY if el is None else el


def _attr(el: ET.Element, name: str, default: str | None = "") -> str | None:
    for k, v in el.attrib.items():
        if k.split("}", 1)[-1].lower() == name.lower():
            return v
    return default


def _parse_xml(path: Path) -> ET.Element:
    raw = path.read_bytes()
    for attempt in (raw, None):
        try:
            if attempt is not None:
                return ET.fromstring(attempt)
        except ET.ParseError:
            pass
        # Declared one encoding, saved in another: decode by BOM and drop the declaration
        for enc in ("utf-16", "utf-8-sig", "cp1252"):
            try:
                text = raw.decode(enc)
            except UnicodeDecodeError:
                continue
            text = re.sub(r"^\s*<\?xml[^>]*\?>", "", text)
            try:
                return ET.fromstring(text)
            except ET.ParseError:
                continue
    raise FomodError(f"{path.name} is not readable XML")


def _files(el: ET.Element | None) -> list[FileItem]:
    out = []
    if el is None:
        return out
    for c in el:
        kind = _local(c.tag)
        if kind not in ("file", "folder"):
            continue
        source = _attr(c, "source") or ""
        dest = _attr(c, "destination", None)
        if dest is None:
            dest = source if kind == "file" else ""
        try:
            priority = int(_attr(c, "priority") or 0)
        except ValueError:
            priority = 0
        out.append(FileItem(source, dest, kind == "folder", priority))
    return out


def _deps(el: ET.Element | None) -> Dependency | None:
    if el is None:
        return None
    d = Dependency("composite", operator=_attr(el, "operator") or "And")
    for c in el:
        kind = _local(c.tag)
        if kind == "filedependency":
            d.children.append(Dependency("file", name=_attr(c, "file") or "", value=_attr(c, "state") or "Active"))
        elif kind == "flagdependency":
            d.children.append(Dependency("flag", name=_attr(c, "flag") or "", value=_attr(c, "value") or ""))
        elif kind == "gamedependency":
            d.children.append(Dependency("game", value=_attr(c, "version") or ""))
        elif kind in ("fosedependency", "nvsedependency", "fommdependency"):
            d.children.append(Dependency("se", value=_attr(c, "version") or ""))
        elif kind == "dependencies":
            sub = _deps(c)
            if sub:
                d.children.append(sub)
    return d


def _patterns(el: ET.Element | None, with_files: bool) -> list[Pattern]:
    out = []
    if el is None:
        return out
    holder = _child(el, "patterns")
    for p in _children(el if holder is None else holder, "pattern"):
        deps = _deps(_child(p, "dependencies")) or Dependency("composite")
        t = _child(p, "type")
        out.append(Pattern(deps, _attr(t, "name") if t is not None else "", _files(_child(p, "files")) if with_files else []))
    return out


def _option(el: ET.Element) -> Option:
    o = Option(_attr(el, "name") or "")
    desc = _child(el, "description")
    o.description = (desc.text or "").strip() if desc is not None else ""
    img = _child(el, "image")
    o.image = _attr(img, "path") or "" if img is not None else ""
    o.files = _files(_child(el, "files"))
    for flag in _children(_or_empty(_child(el, "conditionflags")), "flag"):
        o.flags[_attr(flag, "name") or ""] = (flag.text or "").strip()
    td = _child(el, "typedescriptor")
    if td is not None:
        simple = _child(td, "type")
        if simple is not None:
            o.default_type = _attr(simple, "name") or "Optional"
        dep = _child(td, "dependencytype")
        if dep is not None:
            default = _child(dep, "defaulttype")
            o.default_type = _attr(default, "name") or "Optional" if default is not None else "Optional"
            o.type_patterns = _patterns(dep, with_files=False)
    return o


def find_root(folder: Path) -> Path | None:
    """The folder holding fomod/ModuleConfig.xml: folder itself or one level down."""
    for candidate in [folder, *[p for p in sorted(folder.iterdir()) if p.is_dir()]] if folder.is_dir() else []:
        fomod_dir = next((p for p in candidate.iterdir() if p.is_dir() and p.name.lower() == "fomod"), None) if candidate.is_dir() else None
        if fomod_dir and any(p.name.lower() == "moduleconfig.xml" for p in fomod_dir.iterdir()):
            return candidate
    return None


def load(root: Path) -> Installer:
    fomod_dir = next(p for p in root.iterdir() if p.is_dir() and p.name.lower() == "fomod")
    config = next(p for p in fomod_dir.iterdir() if p.name.lower() == "moduleconfig.xml")
    xml = _parse_xml(config)
    inst = Installer(root)
    name = _child(xml, "modulename")
    inst.name = (name.text or "").strip() if name is not None else ""
    img = _child(xml, "moduleimage")
    inst.image = _attr(img, "path") or "" if img is not None else ""
    inst.module_deps = _deps(_child(xml, "moduledependencies"))
    inst.required = _files(_child(xml, "requiredinstallfiles"))
    steps_el = _child(xml, "installsteps")
    if steps_el is not None:
        for s in _children(steps_el, "installstep"):
            step = Step(_attr(s, "name") or "", _deps(_child(s, "visible")))
            for g in _children(_or_empty(_child(s, "optionalfilegroups")), "group"):
                group = Group(_attr(g, "name") or "", _attr(g, "type") or "SelectAny")
                # The authors' order is kept as written; sorting by name
                # surprises more people than it helps
                for p in _children(_or_empty(_child(g, "plugins")), "plugin"):
                    group.options.append(_option(p))
                step.groups.append(group)
            inst.steps.append(step)
    inst.conditional = _patterns(_child(xml, "conditionalfileinstalls"), with_files=True)
    info = next((p for p in fomod_dir.iterdir() if p.name.lower() == "info.xml"), None)
    if info:
        try:
            ix = _parse_xml(info)
            for c in ix:
                if c.text and c.text.strip():
                    inst.info[_local(c.tag)] = c.text.strip()
        except FomodError:
            pass
    return inst


# -- evaluating --

def check(dep: Dependency | None, flags: dict[str, str], file_state: FileState) -> bool:
    if dep is None:
        return True
    if dep.kind == "file":
        return file_state(dep.name).lower() == dep.value.lower()
    if dep.kind == "flag":
        return flags.get(dep.name, "") == dep.value
    if dep.kind in ("game", "se"):
        return True   # version checks: the base setup guarantees the versions these mods ask for
    results = [check(c, flags, file_state) for c in dep.children]
    if not results:
        return True
    return any(results) if dep.operator.lower() == "or" else all(results)


def option_type(o: Option, flags: dict[str, str], file_state: FileState) -> str:
    for p in o.type_patterns:
        if check(p.deps, flags, file_state):
            return p.type or o.default_type
    return o.default_type


def default_choice(group: Group, flags: dict[str, str], file_state: FileState) -> list[int]:
    """Indexes of the options selected before the user touches anything."""
    types = [option_type(o, flags, file_state) for o in group.options]
    usable = [i for i, t in enumerate(types) if t != "NotUsable"]
    if group.type == "SelectAll":
        return list(range(len(group.options)))
    chosen = [i for i, t in enumerate(types) if t in ("Required", "Recommended")]
    if group.type in ("SelectExactlyOne", "SelectAtMostOne"):
        chosen = chosen[:1]
        if not chosen and group.type == "SelectExactlyOne" and usable:
            chosen = [usable[0]]
    if group.type == "SelectAtLeastOne" and not chosen and usable:
        chosen = [usable[0]]
    return chosen


def validate(group: Group, chosen: list[int]) -> str | None:
    """A message when chosen breaks the group's rule, else None."""
    n = len(chosen)
    if group.type == "SelectExactlyOne" and n != 1:
        return f"Pick exactly one in {group.name}"
    if group.type == "SelectAtMostOne" and n > 1:
        return f"Pick at most one in {group.name}"
    if group.type == "SelectAtLeastOne" and n < 1:
        return f"Pick at least one in {group.name}"
    return None


Choices = dict[tuple[int, int], list[int]]   # (step index, group index) -> option indexes


def flags_after(inst: Installer, choices: Choices, upto_step: int | None = None) -> dict[str, str]:
    flags: dict[str, str] = {}
    for si, step in enumerate(inst.steps):
        if upto_step is not None and si >= upto_step:
            break
        for gi, group in enumerate(step.groups):
            for oi in choices.get((si, gi), []):
                flags.update(group.options[oi].flags)
    return flags


def visible_steps(inst: Installer, choices: Choices, file_state: FileState) -> list[int]:
    return [si for si, step in enumerate(inst.steps) if check(step.visible, flags_after(inst, choices, si), file_state)]


def default_choices(inst: Installer, file_state: FileState) -> Choices:
    """Every visible step answered with its defaults, as the CLI installs."""
    choices: Choices = {}
    for si, step in enumerate(inst.steps):
        flags = flags_after(inst, choices, si)
        if not check(step.visible, flags, file_state):
            continue
        for gi, group in enumerate(step.groups):
            choices[(si, gi)] = default_choice(group, flags, file_state)
    return choices


def plan(inst: Installer, choices: Choices, file_state: FileState) -> list[FileItem]:
    """Every file and folder to install, lowest priority first, so later entries overwrite earlier ones."""
    items = list(inst.required)
    shown = set(visible_steps(inst, choices, file_state))
    for (si, gi), picked in sorted(choices.items()):
        if si not in shown:
            continue
        group = inst.steps[si].groups[gi]
        for oi in picked:
            items += group.options[oi].files
    flags = flags_after(inst, {k: v for k, v in choices.items() if k[0] in shown})
    for p in inst.conditional:
        if check(p.deps, flags, file_state):
            items += p.files
    # Stable: equal priorities keep document order
    return sorted(items, key=lambda it: it.priority)


def resolve_ci(base: Path, rel: str) -> Path | None:
    """base/rel where rel was written on Windows: backslashes, any case."""
    here = base
    for part in [p for p in re.split(r"[\\/]+", rel) if p and p != "."]:
        if part == "..":
            return None
        nxt = here / part
        if not nxt.exists():
            try:
                nxt = next((c for c in here.iterdir() if c.name.lower() == part.lower()), None)
            except OSError:
                nxt = None
            if nxt is None:
                return None
        here = nxt
    return here


def files_to_copy(inst: Installer, items: list[FileItem]) -> list[tuple[Path, str]]:
    """(source file, Data-relative destination with forward slashes) pairs, later ones winning."""
    out: list[tuple[Path, str]] = []
    for it in items:
        src = resolve_ci(inst.root, it.source)
        if src is None:
            raise FomodError(f"the installer lists {it.source}, which is not in the archive")
        dest = it.destination.replace("\\", "/").strip("/")
        if it.is_folder or src.is_dir():
            for dirpath, _, files in os.walk(src):
                for f in files:
                    full = Path(dirpath) / f
                    rel = full.relative_to(src).as_posix()
                    out.append((full, f"{dest}/{rel}" if dest else rel))
        else:
            out.append((src, dest or src.name))
    return out
