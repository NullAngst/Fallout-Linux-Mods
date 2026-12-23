"""The FOMOD wizard: one page per visible step, the author's text and pictures beside each option."""

from __future__ import annotations

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QPixmap
from PyQt6.QtWidgets import (
    QAbstractButton, QButtonGroup, QCheckBox, QDialog, QGroupBox, QHBoxLayout, QLabel, QMessageBox, QPushButton,
    QRadioButton, QScrollArea, QSplitter, QTextBrowser, QVBoxLayout, QWidget,
)

from flm_manager import fomod
from flm_manager.widgets import mark


class FomodDialog(QDialog):
    def __init__(self, installer: fomod.Installer, file_state, parent=None):
        super().__init__(parent)
        self.inst = installer
        self.file_state = file_state
        self.choices: fomod.Choices = fomod.default_choices(installer, file_state)
        self.page = 0
        self.setWindowTitle(f"Install {installer.info.get('name') or installer.name or 'mod'}")
        self.resize(900, 620)

        layout = QVBoxLayout(self)
        self.step_title = QLabel()
        mark(self.step_title, role="heading")
        layout.addWidget(self.step_title)
        split = QSplitter()
        split.setHandleWidth(1)
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        split.addWidget(self.scroll)
        side = QWidget()
        side_layout = QVBoxLayout(side)
        self.image = QLabel()
        self.image.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.image.setMinimumHeight(200)
        self.text = QTextBrowser()
        side_layout.addWidget(self.image, 1)
        side_layout.addWidget(self.text, 1)
        split.addWidget(side)
        split.setSizes([480, 400])
        layout.addWidget(split, 1)

        buttons = QHBoxLayout()
        buttons.addStretch(1)
        self.back = QPushButton("Back")
        self.next = QPushButton("Next")
        mark(self.next, primary=True)
        cancel = QPushButton("Cancel")
        self.back.clicked.connect(lambda: self.go(-1))
        self.next.clicked.connect(lambda: self.go(1))
        cancel.clicked.connect(self.reject)
        for b in (self.back, self.next, cancel):
            buttons.addWidget(b)
        layout.addLayout(buttons)
        self.show_page()

    def pages(self) -> list[int]:
        return fomod.visible_steps(self.inst, self.choices, self.file_state)

    def show_page(self) -> None:
        pages = self.pages()
        if not pages:
            self.step_title.setText("Nothing to choose")
            self.scroll.setWidget(QLabel("This installer has no options. Press Install."))
            self.back.setEnabled(False)
            self.next.setText("Install")
            return
        self.page = max(0, min(self.page, len(pages) - 1))
        si = pages[self.page]
        step = self.inst.steps[si]
        self.step_title.setText(f"{step.name}  ({self.page + 1} of {len(pages)})")
        flags = fomod.flags_after(self.inst, self.choices, si)
        body = QWidget()
        col = QVBoxLayout(body)
        for gi, group in enumerate(step.groups):
            box = QGroupBox(group.name or "Options")
            box_layout = QVBoxLayout(box)
            single = group.type in ("SelectExactlyOne", "SelectAtMostOne")
            bgroup = QButtonGroup(box)
            bgroup.setExclusive(single)
            chosen = set(self.choices.get((si, gi), []))
            for oi, opt in enumerate(group.options):
                kind = fomod.option_type(opt, flags, self.file_state)
                b: QAbstractButton = QRadioButton(opt.name) if single else QCheckBox(opt.name)
                b.setChecked(oi in chosen or kind == "Required" or group.type == "SelectAll")
                b.setEnabled(kind not in ("Required", "NotUsable") and group.type != "SelectAll")
                if kind == "NotUsable":
                    b.setChecked(False)
                    b.setToolTip("Not usable with your setup")
                bgroup.addButton(b, oi)
                b.toggled.connect(lambda _on, s=si, g=gi, bg=bgroup: self.record(s, g, bg))
                b.installEventFilter(self)
                b.setProperty("option", (si, gi, oi))
                box_layout.addWidget(b)
            if group.type == "SelectAtMostOne":
                none = QRadioButton("None")
                none.setChecked(not chosen)
                bgroup.addButton(none, -1)
                none.toggled.connect(lambda _on, s=si, g=gi, bg=bgroup: self.record(s, g, bg))
                box_layout.addWidget(none)
            col.addWidget(box)
            self.record(si, gi, bgroup)
        col.addStretch(1)
        self.scroll.setWidget(body)
        self.back.setEnabled(self.page > 0)
        self.next.setText("Install" if self.page == len(pages) - 1 else "Next")
        first = step.groups[0].options[0] if step.groups and step.groups[0].options else None
        if first:
            self.describe(first)

    def record(self, si: int, gi: int, bgroup: QButtonGroup) -> None:
        self.choices[(si, gi)] = [bgroup.id(b) for b in bgroup.buttons() if b.isChecked() and bgroup.id(b) >= 0]

    def eventFilter(self, obj, event):
        if event.type() == event.Type.Enter and obj.property("option"):
            si, gi, oi = obj.property("option")
            self.describe(self.inst.steps[si].groups[gi].options[oi])
        return super().eventFilter(obj, event)

    def describe(self, opt: fomod.Option) -> None:
        self.text.setPlainText(opt.description or opt.name)
        pix = QPixmap()
        if opt.image:
            path = fomod.resolve_ci(self.inst.root, opt.image)
            if path:
                pix.load(str(path))
        if pix.isNull():
            self.image.clear()
        else:
            self.image.setPixmap(pix.scaled(380, 240, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation))

    def go(self, delta: int) -> None:
        pages = self.pages()
        if pages and delta > 0:
            si = pages[self.page]
            for gi, group in enumerate(self.inst.steps[si].groups):
                problem = fomod.validate(group, self.choices.get((si, gi), []))
                if problem:
                    QMessageBox.warning(self, "Pick an option", problem)
                    return
            if self.page == len(pages) - 1:
                self.accept()
                return
        if not pages and delta > 0:
            self.accept()
            return
        self.page += delta
        self.show_page()


def choose(installer: fomod.Installer, file_state, parent=None) -> fomod.Choices | None:
    dlg = FomodDialog(installer, file_state, parent)
    return dlg.choices if dlg.exec() == QDialog.DialogCode.Accepted else None
