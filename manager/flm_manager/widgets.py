"""Small pieces every page of the window uses: marking a widget for the stylesheet, help text, and a list whose rows can be dragged."""

from __future__ import annotations

from PyQt6.QtCore import Qt, QTimer, QUrl, pyqtSignal
from PyQt6.QtGui import QDesktopServices, QDropEvent
from PyQt6.QtWidgets import QAbstractItemView, QFrame, QHeaderView, QLabel, QTreeWidget, QTreeWidgetItem, QVBoxLayout, QWidget


def _value(v):
    return "true" if v is True else "false" if v is False else v


def mark(widget, **properties):
    """Sets the properties the stylesheet picks widgets by, and returns the widget."""
    for name, value in properties.items():
        widget.setProperty(name, _value(value))
    return widget


def restyle(widget: QWidget, **properties) -> None:
    """The same for a widget already on screen: Qt only looks at the stylesheet again when told to."""
    if all(widget.property(n) == _value(v) for n, v in properties.items()):
        return
    mark(widget, **properties)
    widget.style().unpolish(widget)
    widget.style().polish(widget)
    widget.update()


def help_text(text: str = "") -> QLabel:
    label = mark(QLabel(text), role="help")
    label.setWordWrap(True)
    return label


class Section(QWidget):
    """A heading with a line under it, and inner for what belongs to it."""

    def __init__(self, title: str):
        super().__init__()
        col = QVBoxLayout(self)
        col.setContentsMargins(0, 16, 0, 4)
        col.setSpacing(8)
        self.heading = mark(QLabel(title), role="heading")
        self.inner = QWidget()
        col.addWidget(self.heading)
        col.addWidget(mark(QFrame(), role="line"))
        col.addWidget(self.inner)

    def column(self) -> QVBoxLayout:
        col = QVBoxLayout(self.inner)
        col.setContentsMargins(0, 0, 0, 0)
        return col


def open_url(url: str) -> None:
    QDesktopServices.openUrl(QUrl(url))


class Table(QTreeWidget):
    """A flat list with columns. With draggable, rows can be moved, and reordered says so."""

    reordered = pyqtSignal()

    def __init__(self, headers: list[str], widths: list[int], stretch: int, draggable: bool = False, parent=None):
        super().__init__(parent)
        self.setHeaderLabels(headers)
        self.setRootIsDecorated(False)
        self.setUniformRowHeights(True)
        self.setAllColumnsShowFocus(True)
        self.setIndentation(0)
        self.setVerticalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
        head = self.header()
        head.setStretchLastSection(False)
        head.setSectionsMovable(False)
        for i, w in enumerate(widths):
            self.setColumnWidth(i, w)
        head.setSectionResizeMode(stretch, QHeaderView.ResizeMode.Stretch)
        if draggable:
            self.setDragDropMode(QAbstractItemView.DragDropMode.InternalMove)
            self.setDefaultDropAction(Qt.DropAction.MoveAction)

    def add(self, cells: list[str], key: str, checked: bool | None = None, can_check: bool = True, column: int = 0) -> QTreeWidgetItem:
        """Adds a row. checked None leaves the box out; can_check False shows it but does not let it change."""
        item = QTreeWidgetItem(cells)
        item.setData(0, Qt.ItemDataRole.UserRole, key)
        # Not a place to drop on: a row dropped there would end up inside another
        flags = item.flags() & ~Qt.ItemFlag.ItemIsDropEnabled & ~Qt.ItemFlag.ItemIsUserCheckable
        if checked is not None:
            item.setCheckState(column, Qt.CheckState.Checked if checked else Qt.CheckState.Unchecked)
            if can_check:
                flags |= Qt.ItemFlag.ItemIsUserCheckable
        item.setFlags(flags)
        self.addTopLevelItem(item)
        return item

    def key(self) -> str | None:
        """The key of the row that is selected."""
        item = self.currentItem()
        return item.data(0, Qt.ItemDataRole.UserRole) if item else None

    def keys(self) -> list[str]:
        return [self.topLevelItem(i).data(0, Qt.ItemDataRole.UserRole) for i in range(self.topLevelItemCount())]

    def checked(self, column: int = 0) -> list[str]:
        out = []
        for i in range(self.topLevelItemCount()):
            item = self.topLevelItem(i)
            if item.checkState(column) == Qt.CheckState.Checked:
                out.append(item.data(0, Qt.ItemDataRole.UserRole))
        return out

    def select(self, key: str | None) -> None:
        for i in range(self.topLevelItemCount()):
            if self.topLevelItem(i).data(0, Qt.ItemDataRole.UserRole) == key:
                self.setCurrentItem(self.topLevelItem(i))
                return

    def place(self) -> tuple[str | None, int]:
        """What is selected and how far down the list is, to go back to after filling it again."""
        return self.key(), self.verticalScrollBar().value()

    def go_back(self, place: tuple[str | None, int]) -> None:
        self.select(place[0])
        self.doItemsLayout()
        self.verticalScrollBar().setValue(place[1])

    def dropEvent(self, e: QDropEvent) -> None:
        super().dropEvent(e)
        # Once the drag is over: whoever listens may fill the list again, which Qt does not expect in the middle of one
        QTimer.singleShot(0, self.reordered.emit)
