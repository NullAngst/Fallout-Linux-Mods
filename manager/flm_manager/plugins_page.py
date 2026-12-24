"""The Load order page: which .esm and .esp files are active, and the order they load in.

For the original, Save writes plugins.txt and the file dates the game orders
by. A Forever build keeps an order of its own, so changes there are saved as
they are made and count from its next start. Problems that would crash the
game at the menu (missing or late masters) are listed underneath.
"""

from __future__ import annotations

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtGui import QBrush, QColor
from PyQt6.QtWidgets import QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

from flm_manager import known_mods, plugins, theme
from flm_manager.forever.build import Build
from flm_manager.inspector import Details
from flm_manager.session import Session
from flm_manager.widgets import Table, help_text, mark

ON, PLUGIN, KIND, STATE = range(4)


class PluginsPage(QWidget):
    selected = pyqtSignal(object)      # Details, or None

    def __init__(self, log, parent=None):
        super().__init__(parent)
        self.log = log
        self.session: Session | None = None
        self.build: Build | None = None
        self.found: dict[str, plugins.Plugin] = {}
        self.always: set[str] = set()
        self._filling = False
        col = QVBoxLayout(self)
        col.setContentsMargins(0, 0, 0, 10)
        self.table = Table(["On", "Plugin", "Kind", ""], [44, 300, 90, 200], PLUGIN, draggable=True)
        self.table.reordered.connect(self._reordered)
        self.table.itemChanged.connect(lambda _i, c: c == ON and self._changed())
        self.table.currentItemChanged.connect(lambda *_: self._select())
        col.addWidget(self.table, 1)
        self.empty = help_text()
        self.empty.setContentsMargins(16, 20, 16, 0)
        col.addWidget(self.empty)
        self.problems = mark(QLabel(""), status="bad")
        self.notes = mark(QLabel(""), status="warn")
        self.hint = help_text()
        for label in (self.problems, self.notes, self.hint):
            label.setWordWrap(True)
            label.setContentsMargins(16, 0, 16, 0)
            col.addWidget(label)
        row = QHBoxLayout()
        row.setContentsMargins(16, 4, 16, 0)
        sort = QPushButton("Sort")
        sort.setToolTip("The game's own masters first, then other masters, then the rest; anything that needs a master moves after it.")
        sort.clicked.connect(self.sort)
        self.reload_button = QPushButton("Reload")
        self.reload_button.setToolTip("Forget the changes and read the game's files again")
        self.reload_button.clicked.connect(lambda: self.fill())
        self.save_button = mark(QPushButton("Save"), primary=True)
        self.save_button.clicked.connect(self.save)
        row.addWidget(sort)
        row.addWidget(self.reload_button)
        row.addStretch(1)
        row.addWidget(self.save_button)
        col.addLayout(row)

    def show_build(self, s: Session | None, build: Build | None) -> None:
        self.session, self.build = s, build
        for b in (self.reload_button, self.save_button):
            b.setVisible(build is None)
        self.fill()

    def fill(self, order: list[plugins.Plugin] | None = None, active: set[str] | None = None) -> None:
        """Lists the plugins as they are on disk, or in an order and with an active set that are not saved yet."""
        s = self.session
        self._filling = True
        place = self.table.place()
        self.table.clear()
        if s:
            folder = self.build.clone.path if self.build and self.build.clone else s.game_dir
            if self.build:
                now, on = self.build.plugin_order()
            else:
                now, on = plugins.current_order(plugins.scan(folder)), s.active_plugins()
            order = order or now
            active = {a.lower() for a in on} if active is None else active
            self.found = {p.name.lower(): p for p in now}
            self.always = plugins.forced_active(folder, s.game)
            stock = {m.lower() for m in s.game.masters}
            for p in order:
                name = p.name.lower()
                forced = name in self.always
                item = self.table.add(["", p.name, "Master" if p.is_master else "Plugin", ""], p.name, forced or name in active, not forced)
                if name in stock:
                    item.setFlags(item.flags() & ~Qt.ItemFlag.ItemIsDragEnabled)
        self._filling = False
        self.table.setVisible(bool(self.table.topLevelItemCount()))
        self.empty.setVisible(not self.table.topLevelItemCount())
        self.empty.setText("No plugins found in this game's Data folder." if s else "Pick your game's folder on the Setup page first.")
        self.hint.setText("Masters load before plugins, whatever the list says. " + (
            f"This order is {self.build.title}'s own. It is saved as you change it and counts from its next start." if self.build
            else "Save writes the active list and the order into the game.") if s else "")
        self._check()
        self.table.go_back(place)
        self._select()

    def _state(self) -> tuple[list[plugins.Plugin], list[str]]:
        on = {k.lower() for k in self.table.checked()}
        order = [self.found[k.lower()] for k in self.table.keys() if k.lower() in self.found]
        order = [p for p in order if p.is_master] + [p for p in order if not p.is_master]
        return order, [p.name for p in order if p.name.lower() in on]

    def _check(self) -> None:
        s = self.session
        if not s:
            self.problems.hide()
            self.notes.hide()
            return
        order, active = self._state()
        probs = plugins.check(order, active)
        bad = {p.plugin.lower(): p.text for p in probs}
        colours = theme.colours(s.settings.look)
        self._filling = True
        for i in range(self.table.topLevelItemCount()):
            item = self.table.topLevelItem(i)
            name = item.data(0, Qt.ItemDataRole.UserRole).lower()
            item.setText(STATE, "Has a problem" if name in bad else "Always on" if name in self.always else "")
            item.setForeground(STATE, QBrush(QColor(colours["bad" if name in bad else "muted"])))
            item.setForeground(KIND, QBrush(QColor(colours["muted"])))
        self._filling = False
        place = self.build.clone.path if self.build and self.build.clone else s.game_dir
        for label, lines in ((self.problems, [f"{p.plugin}: {p.text}" for p in probs]),
                             (self.notes, known_mods.check(s.game, place, list(self.found.values()), active, bool(self.build)))):
            label.setText("\n".join(lines))
            label.setVisible(bool(lines))

    def _changed(self) -> None:
        if self._filling or not self.session:
            return
        if self.build:
            order, active = self._state()
            self.build.save_plugins(order, active)
        self._check()
        self._select()

    def _reordered(self) -> None:
        """Lists them again after a drag, so a plugin dropped among the masters is shown where it will load."""
        if not self.session:
            return
        order, active = self._state()
        if self.build:
            self.build.save_plugins(order, active)
        self.fill(order, {a.lower() for a in active})

    def _select(self) -> None:
        if self._filling:
            return
        key = self.table.key()
        p = self.found.get(key.lower()) if key else None
        self.selected.emit(self._details(p) if p else None)

    def _details(self, p: plugins.Plugin) -> Details:
        order, active = self._state()
        prob = "\n".join(x.text for x in plugins.check(order, active) if x.plugin == p.name)
        text = "Always on: the game loads it whatever the list says." if p.name.lower() in self.always else ""
        rows: list = [("Kind", "Master" if p.is_master else "Plugin"), ("Place", f"{[x.name for x in order].index(p.name) + 1} of {len(order)}"),
                      ("Needs", ", ".join(p.masters) or "Nothing")]
        if prob:
            rows.append(("Problem", prob[:1].upper() + prob[1:], "bad"))
        if p.error:
            rows.append(("Could not read", p.error, "bad"))
        if p.author:
            rows.append(("Author", p.author))
        if p.records:
            rows.append(("Records", str(p.records)))
        return Details(p.name, text or p.description[:400], rows)

    def sort(self) -> None:
        if not self.session:
            return
        order, active = self._state()
        order = plugins.sort(order, self.session.game)
        if self.build:
            self.build.save_plugins(order, active)
        self.fill(order, {a.lower() for a in active})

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
