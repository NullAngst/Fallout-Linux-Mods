"""The Plugins page: which .esm and .esp files are active and the order they load in.

Drag to reorder, tick to activate, Save to write plugins.txt and the file
dates the game orders by. Problems that would crash the game at the menu
(missing or late masters) and notes about known mods are listed underneath.
"""

from __future__ import annotations

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QAbstractItemView, QHBoxLayout, QLabel, QListWidget, QListWidgetItem, QPushButton, QVBoxLayout, QWidget,
)

from flm_manager import known_mods, plugins
from flm_manager.session import Session


class PluginsPage(QWidget):
    def __init__(self, log, parent=None):
        super().__init__(parent)
        self.log = log
        self.session: Session | None = None
        self.found: dict[str, plugins.Plugin] = {}
        col = QVBoxLayout(self)
        hint = QLabel("Masters (.esm) always load before plugins (.esp). Save writes the active list and the order.")
        hint.setProperty("role", "help")
        hint.setWordWrap(True)
        col.addWidget(hint)
        self.list = QListWidget()
        self.list.setDragDropMode(QAbstractItemView.DragDropMode.InternalMove)
        self.list.model().rowsMoved.connect(lambda *_: self.check())
        self.list.itemChanged.connect(lambda *_: self.check())
        col.addWidget(self.list, 1)
        self.problems = QLabel("")
        self.problems.setWordWrap(True)
        self.problems.setProperty("status", "bad")
        col.addWidget(self.problems)
        self.notes = QLabel("")
        self.notes.setWordWrap(True)
        self.notes.setProperty("status", "warn")
        col.addWidget(self.notes)
        row = QHBoxLayout()
        sort = QPushButton("Sort")
        sort.setToolTip("The game's own masters first, then other masters, then the rest; anything that needs a master moves after it.")
        sort.clicked.connect(self.sort)
        reload = QPushButton("Reload")
        reload.clicked.connect(self.fill)
        save = QPushButton("Save")
        save.setProperty("primary", True)
        save.clicked.connect(self.save)
        row.addWidget(sort)
        row.addWidget(reload)
        row.addStretch(1)
        row.addWidget(save)
        col.addLayout(row)

    def show_session(self, s: Session | None) -> None:
        self.session = s
        self.fill()

    def fill(self, order: list[plugins.Plugin] | None = None, active: set[str] | None = None) -> None:
        self.list.blockSignals(True)
        self.list.clear()
        if not self.session:
            self.list.blockSignals(False)
            return
        found = plugins.scan(self.session.game_dir)
        self.found = {p.name.lower(): p for p in found}
        order = order or plugins.current_order(found)
        if active is None:
            active = {a.lower() for a in self.session.active_plugins()}
        forced = plugins.forced_active(self.session.game_dir, self.session.game)
        vanilla = {m.lower() for m in self.session.game.masters}
        for p in order:
            label = p.name + ("    [master]" if p.is_master else "")
            item = QListWidgetItem(label)
            item.setData(Qt.ItemDataRole.UserRole, p.name)
            always = p.name.lower() in forced
            if always:
                item.setFlags(item.flags() & ~Qt.ItemFlag.ItemIsUserCheckable)
            else:
                item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            item.setCheckState(Qt.CheckState.Checked if always or p.name.lower() in active else Qt.CheckState.Unchecked)
            tip = [f"Author: {p.author}" if p.author else "", "Masters: " + ", ".join(p.masters) if p.masters else "",
                   "Always on: the game loads it whatever the list says" if always else "", p.error]
            item.setToolTip("\n".join(t for t in tip if t))
            if p.name.lower() in vanilla:
                item.setFlags(item.flags() & ~Qt.ItemFlag.ItemIsDragEnabled)
            self.list.addItem(item)
        self.list.blockSignals(False)
        self.check()

    def _state(self) -> tuple[list[plugins.Plugin], list[str]]:
        order, active = [], []
        for i in range(self.list.count()):
            item = self.list.item(i)
            p = self.found.get(item.data(Qt.ItemDataRole.UserRole).lower())
            if p:
                order.append(p)
                if item.checkState() == Qt.CheckState.Checked:
                    active.append(p.name)
        # Masters load first whatever the list says
        order = [p for p in order if p.is_master] + [p for p in order if not p.is_master]
        return order, active

    def check(self) -> None:
        if not self.session:
            return
        order, active = self._state()
        probs = plugins.check(order, active)
        self.problems.setText("\n".join(f"{p.plugin}: {p.text}" for p in probs))
        notes = known_mods.check(self.session.game, self.session.game_dir, list(self.found.values()), active)
        self.notes.setText("\n".join(notes))

    def sort(self) -> None:
        if not self.session:
            return
        order, active = self._state()
        self.fill(plugins.sort(order, self.session.game), {a.lower() for a in active})

    def save(self) -> None:
        if not self.session:
            return
        order, active = self._state()
        try:
            self.session.save_plugins(order, active)
        except (RuntimeError, OSError) as e:
            self.log(f"Load order not saved: {e}")
            return
        self.log(f"Saved the load order: {len(active)} of {len(order)} plugins active")
        self.fill()
