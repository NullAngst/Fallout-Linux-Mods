"""Ways to start a Forever build without opening this app: a menu entry, and a launch option for Steam.

The launch option makes Steam's own Play button start the Forever build. It
changes nothing in Steam's files: clear the option and Play starts the
original again. Steam puts the original's command where %command% stands; it
is passed along and ignored.
"""

from __future__ import annotations

import shutil

from flm_manager.forever.project import Project
from flm_manager.games import resource
from flm_manager.library import base_dir
from flm_manager.own_command import applications_folder, own_command


def steam_option(project: Project) -> str:
    # --wait: Steam shows the game as running for as long as its command runs
    return own_command("--cli", "play", "-t", project.game, "-b", "forever", "--wait", "--", "%command%")


def _file(project: Project):
    return applications_folder() / f"flm-{project.key}.desktop"


def has_menu_entry(project: Project) -> bool:
    return _file(project).is_file()


def add_menu_entry(project: Project, log) -> None:
    icon = base_dir() / "flm-manager.png"
    source = resource("manager/flm-manager.png")
    if source.is_file():
        icon.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, icon)
    file = _file(project)
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_text(
        "[Desktop Entry]\n"
        "Type=Application\n"
        f"Name={project.title}\n"
        f"Comment=Starts {project.title} through FLM-Manager, sandboxed\n"
        f"Exec={own_command('--cli', 'play', '-t', project.game, '-b', 'forever')}\n"
        f"Icon={icon}\n"
        "Categories=Game;\n"
        "Terminal=false\n")
    log(f"Added {project.title} to your application menu ({file})")


def remove_menu_entry(project: Project, log) -> None:
    if has_menu_entry(project):
        _file(project).unlink()
        log(f"Took {project.title} out of your application menu")
