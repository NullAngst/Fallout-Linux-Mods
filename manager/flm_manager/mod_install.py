"""Adding a mod from an archive: unpack, run its FOMOD installer if it has one, stage it.

Shared by the Mods page, the nxm handler and the CLI.
"""

from __future__ import annotations

import tempfile
from pathlib import Path

from flm_manager import fomod, plugins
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


def install_archive(s: Session, archive: Path, name: str | None, enabled: bool, log=print, choose=None) -> str:
    """Stages an archive as a mod. choose(installer, file_state) returns FOMOD choices, or None to cancel."""
    with tempfile.TemporaryDirectory(prefix="flm-unpack-") as tmp:
        folder, installer = unpack(archive, Path(tmp))
        if installer:
            state = file_state(s)
            choices = choose(installer, state) if choose else fomod.default_choices(installer, state)
            if choices is None:
                raise RuntimeError("Install cancelled")
            items = fomod.plan(installer, choices, state)
            files = fomod.files_to_copy(installer, items)
            title = name or installer.info.get("name") or installer.name or archive.stem
            stored = {f"{k[0]},{k[1]}": v for k, v in choices.items()}
        else:
            files = plan_plain(folder)
            title = name or archive.stem
            stored = {}
        if not files:
            raise RuntimeError(f"{archive.name} holds nothing to install")
        mod = s.library.add_folder(title, files, source=archive.name, enabled=enabled, choices=stored)
    log(f"Installed {mod.name} ({len(files)} files){' with its FOMOD installer' if installer else ''}")
    return mod.id
