"""Adding a mod from an archive or an extracted folder: unpack, run its FOMOD installer if it has one, stage it.

A newer download of a mod that is already installed replaces it where it is
in the list. Shared by the Mods page, the nxm handler and the CLI.
"""

from __future__ import annotations

import filecmp
import shutil
import tempfile
from pathlib import Path

from flm_manager import fomod, mod_folder, plugins
from flm_manager.deploy import EDITABLE
from flm_manager.library import Mod, plan_plain, unpack
from flm_manager.session import Session


def file_state(s: Session):
    """What FOMOD conditions ask about a file: Active, Inactive or Missing."""
    active = {a.lower() for a in s.active_plugins()}
    data = plugins.data_dir(s.game_dir)

    def state(name: str) -> str:
        exists = data.is_dir() and ((data / name).exists() or any(c.name.lower() == name.lower() for c in data.iterdir()))
        if not exists:
            return "Missing"
        return "Active" if name.lower() in active or not name.lower().endswith((".esp", ".esm")) else "Inactive"
    return state


def installed_as(s: Session, archive: Path) -> Mod | None:
    """The installed mod this archive is another version of: the same Nexus mod and the same file title.

    One Nexus page can hold a main file, an ini preset and patches, so the
    page alone is not enough.
    """
    title, nexus_id = mod_folder.parse_name(archive)
    if not nexus_id:
        return None
    for m in s.library.mods:
        if m.nexus_id == nexus_id and mod_folder.parse_name(Path(m.source))[0].lower() == title.lower():
            return m
    return None


def _keep_settings(s: Session, mod: Mod, files: list[tuple[Path, str]], log) -> None:
    """Copies of settings files an update is about to replace with different ones."""
    base = s.library.path(mod)
    incoming = {d.replace("\\", "/").lower(): src for src, d in files}
    kept = s.library.dir / "old_settings" / mod.id
    count = 0
    for p in base.rglob("*"):
        rel = p.relative_to(base).as_posix()
        new = incoming.get(rel.lower())
        if p.is_file() and new and rel.lower().endswith(EDITABLE) and not filecmp.cmp(p, new, shallow=False):
            (kept / rel).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(p, kept / rel)
            count += 1
    if count:
        log(f"The new version comes with its own settings files. Your {count} old one(s) are in {kept}")


def stage(s: Session, archive: Path, folder: Path, installer: fomod.Installer | None, choices: fomod.Choices | None,
          name: str | None, enabled: bool, log=print) -> str:
    """Stages an unpacked archive as a mod. choices is ignored without a FOMOD installer."""
    if installer:
        state = file_state(s)
        if choices is None:
            choices = fomod.default_choices(installer, state)
        files = fomod.files_to_copy(installer, fomod.plan(installer, choices, state))
        title = name or installer.info.get("name") or installer.name or mod_folder.parse_name(archive)[0]
        stored = {f"{k[0]},{k[1]}": v for k, v in choices.items()}
    else:
        files = plan_plain(folder)
        title = name or mod_folder.parse_name(archive)[0]
        stored = {}
    if not files:
        raise RuntimeError(f"{archive.name} holds nothing to install")
    _, nexus_id = mod_folder.parse_name(archive)
    version = mod_folder.parse_version(archive)
    meta = dict(source=archive.name, enabled=enabled, choices=stored, nexus_id=nexus_id, version=version, file_id=None)
    old = installed_as(s, archive)
    if old:
        was = old.version
        _keep_settings(s, old, files, log)
        mod = s.library.add_folder(name or old.name, files, id=old.id, **{**meta, "enabled": old.enabled and enabled})
        log(f"Replaced {mod.name}" + (f" {was} with {version}" if was and version and was != version else ""))
    else:
        mod = s.library.add_folder(title, files, **meta)
    log(f"Installed {mod.name} ({len(files)} files){' with its FOMOD installer' if installer else ''}")
    return mod.id


def install_archive(s: Session, archive: Path, name: str | None, enabled: bool, log=print, choose=None) -> str:
    """Unpacks and stages an archive. choose(installer, file_state) returns FOMOD choices, or None to cancel."""
    with tempfile.TemporaryDirectory(prefix="flm-unpack-") as tmp:
        folder, installer = unpack(archive, Path(tmp))
        choices = None
        if installer and choose:
            choices = choose(installer, file_state(s))
            if choices is None:
                raise RuntimeError("Install cancelled")
        return stage(s, archive, folder, installer, choices, name, enabled, log)
