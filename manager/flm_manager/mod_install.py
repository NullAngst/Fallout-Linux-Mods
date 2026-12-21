"""Adding a mod from an archive or an extracted folder: unpack, run its FOMOD installer if it has one, stage it.

Shared by the Mods page, the nxm handler and the CLI.
"""

from __future__ import annotations

import tempfile
from pathlib import Path

from flm_manager import fomod, mod_folder, plugins
from flm_manager.library import plan_plain, unpack
from flm_manager.session import Session


def file_state(s: Session):
    """What FOMOD conditions ask about a file: Active, Inactive or Missing."""
    active = {a.lower() for a in plugins.read_active(s.folders.plugins_txt)}
    data = plugins.data_dir(s.game_dir)

    def state(name: str) -> str:
        exists = data.is_dir() and ((data / name).exists() or any(c.name.lower() == name.lower() for c in data.iterdir()))
        if not exists:
            return "Missing"
        return "Active" if name.lower() in active or not name.lower().endswith((".esp", ".esm")) else "Inactive"
    return state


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
    mod = s.library.add_folder(title, files, source=archive.name, enabled=enabled, choices=stored, nexus_id=nexus_id)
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
