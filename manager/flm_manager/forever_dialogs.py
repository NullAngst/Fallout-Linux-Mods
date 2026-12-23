"""The two questions a Forever build asks: which version to install, and what to delete when it goes."""

from __future__ import annotations

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QCheckBox, QDialog, QHBoxLayout, QLabel, QListWidget, QListWidgetItem, QPushButton, QVBoxLayout, QWidget,
)

from flm_manager.forever.build import Build
from flm_manager.forever.releases import NIGHTLY, Release
from flm_manager.widgets import help_text, mark


def _frame(parent: QWidget, title: str, text: str) -> tuple[QDialog, QVBoxLayout]:
    box = QDialog(parent)
    box.setWindowTitle(title)
    box.setMinimumWidth(480)
    col = QVBoxLayout(box)
    col.setContentsMargins(24, 20, 24, 20)
    col.setSpacing(10)
    col.addWidget(mark(QLabel(title), role="inspector"))
    col.addWidget(help_text(text))
    return box, col


def _answers(box: QDialog, col: QVBoxLayout, yes: str, no: str, danger: bool = False) -> QPushButton:
    row = QHBoxLayout()
    ok = mark(QPushButton(yes), **({"danger": True} if danger else {"primary": True}))
    ok.clicked.connect(box.accept)
    cancel = QPushButton(no)
    cancel.clicked.connect(box.reject)
    cancel.setDefault(danger)
    row.addWidget(ok)
    row.addWidget(cancel)
    row.addStretch(1)
    col.addLayout(row)
    return ok


def choose_version(b: Build, found: list[Release], parent: QWidget) -> Release | None:
    box, col = _frame(parent, f"Another version of {b.title}",
                      "Stable and nightly versions keep their saves apart. An older version may not read saves made by a newer one.")
    versions = QListWidget()
    for r in found:
        text = r.label if r.channel == NIGHTLY else f"{r.label}, stable"
        item = QListWidgetItem(text[:1].upper() + text[1:] + ("   (installed)" if r.tag == b.tag else ""))
        item.setData(Qt.ItemDataRole.UserRole, r)
        versions.addItem(item)
    versions.setMinimumHeight(300)
    col.addWidget(versions)
    ok = _answers(box, col, "Install it", "Cancel")
    ok.setEnabled(False)

    def picked() -> None:
        item = versions.currentItem()
        ok.setEnabled(bool(item) and item.data(Qt.ItemDataRole.UserRole).tag != b.tag)
    versions.currentItemChanged.connect(lambda *_: picked())
    versions.itemDoubleClicked.connect(lambda *_: ok.isEnabled() and box.accept())
    if box.exec() != QDialog.DialogCode.Accepted or not versions.currentItem():
        return None
    return versions.currentItem().data(Qt.ItemDataRole.UserRole)


def confirm_remove(b: Build, parent: QWidget) -> tuple[bool, bool]:
    """(remove it, and its saves too)."""
    game = b.s.game.title
    box, col = _frame(parent, f"Remove {b.title} and go back",
                      f"{game} goes back to being the copy you set up. That copy was never changed, so there is nothing to repair.")
    col.addWidget(mark(QLabel("Deleted"), role="heading"))
    col.addWidget(help_text(f"The engine and its clone of the game, which mods were on in {b.title}, and its load order."))
    col.addWidget(mark(QLabel("Kept"), role="heading"))
    col.addWidget(help_text(f"Your original {game}, its setup, its deployed mods and its saves. Your mod folder and every installed mod."))
    saves = QCheckBox(f"Also delete {b.title}'s own saves and settings")
    note = help_text("")

    def say(on: bool) -> None:
        note.setText("They cannot be brought back." if on else f"Left in place, and used again if you reinstall {b.title}.")
    saves.toggled.connect(say)
    say(False)
    col.addWidget(saves)
    col.addWidget(note)
    _answers(box, col, f"Remove {b.title}", "Keep it", danger=True)
    return box.exec() == QDialog.DialogCode.Accepted, saves.isChecked()
