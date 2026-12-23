"""The right pane: details of whatever is selected, and what can be done with it.

With nothing selected it describes the build that is open. Under a Forever
build it always says how the build is locked in and how to take it out.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Callable

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtWidgets import QFrame, QHBoxLayout, QLabel, QPushButton, QScrollArea, QVBoxLayout, QWidget

from flm_manager.widgets import help_text, mark


@dataclass
class Action:
    label: str
    run: Callable[[], object]
    enabled: bool = True
    tip: str = ""


@dataclass
class Details:
    title: str
    text: str = ""
    rows: list[tuple[str, str] | tuple[str, str, str]] = field(default_factory=list)   # name, value and maybe good, warn or bad
    actions: list[Action] = field(default_factory=list)


class Inspector(QWidget):
    remove_requested = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("inspector")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground)
        self.setMinimumWidth(300)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        outer.addWidget(self.scroll, 1)
        self.foot = QWidget()
        self.foot.setObjectName("foot")
        col = QVBoxLayout(self.foot)
        col.setContentsMargins(20, 0, 20, 14)
        col.addWidget(mark(QFrame(), role="line"))
        self.foot_title = mark(QLabel(""), role="heading")
        self.foot_title.setWordWrap(True)
        self.foot_text = help_text()
        back = QPushButton("Remove and go back to the original")
        back.clicked.connect(self.remove_requested)
        col.addWidget(self.foot_title)
        col.addWidget(self.foot_text)
        col.addWidget(back)
        self.back = back
        outer.addWidget(self.foot)
        self.foot.hide()
        self.buttons: list[QPushButton] = []
        self.busy = False
        self.show_details(Details(""))

    def show_details(self, d: Details) -> None:
        body = QWidget()
        body.setObjectName("inspectorBody")
        col = QVBoxLayout(body)
        col.setContentsMargins(20, 18, 20, 18)
        col.setSpacing(10)
        title = mark(QLabel(d.title), role="inspector")
        title.setWordWrap(True)
        col.addWidget(title)
        if d.text:
            col.addWidget(help_text(d.text))
        for name, value, *status in d.rows:
            col.addWidget(mark(QFrame(), role="line"))
            line = QHBoxLayout()
            key = mark(QLabel(name), role="key")
            key.setAlignment(Qt.AlignmentFlag.AlignTop)
            line.addWidget(key)
            # A file's name has no spaces to break at, and without a break would push the pane wider
            shown = QLabel(value if "/" in value else re.sub(r"([-_.])(?=\w)", "\\1\u200b", value))
            shown.setWordWrap(True)
            shown.setMinimumWidth(1)
            shown.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignTop)
            if "/" in value:
                shown.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
            if status:
                mark(shown, status=status[0])
            line.addWidget(shown, 1)
            col.addLayout(line)
        if d.actions:
            col.addSpacing(8)
        self.buttons = []
        for a in d.actions:
            b = QPushButton(a.label)
            b.setToolTip(a.tip)
            b.clicked.connect(lambda _c, run=a.run: run())
            b.setProperty("allowed", a.enabled)
            b.setEnabled(a.enabled and not self.busy)
            col.addWidget(b)
            self.buttons.append(b)
        col.addStretch(1)
        # Not left to setWidget, which deletes the old one at once: this may be running from a click on a button in it
        old = self.scroll.takeWidget()
        if old:
            old.hide()
            old.deleteLater()
        self.scroll.setWidget(body)

    def show_foot(self, title: str = "", text: str = "") -> None:
        self.foot.setVisible(bool(title))
        self.foot_title.setText(title)
        self.foot_text.setText(text)

    def set_busy(self, busy: bool) -> None:
        self.busy = busy
        self.back.setEnabled(not busy)
        for b in self.buttons:
            b.setEnabled(bool(b.property("allowed")) and not busy)
