"""Painted widgets: icons, stat cards, event lanes, memory map."""
from PyQt5.QtCore import Qt, QRectF, QPointF, QSize
from PyQt5.QtGui import QColor, QPainter, QPen, QPixmap, QIcon, QPolygonF, QBrush
from PyQt5.QtWidgets import QWidget, QFrame, QLabel, QHBoxLayout, QVBoxLayout, QScrollArea

NAVY, GOLD, SKY, MUTED = "#0a2a4a", "#d4af37", "#dbeefb", "#5b6b7c"
ICONS = {  # polylines on a 24 x 24 grid
    "Dashboard": ["3,3 10,3 10,10 3,10 3,3", "14,3 21,3 21,10 14,10 14,3", "3,14 10,14 10,21 3,21 3,14", "14,14 21,14 21,21 14,21 14,14"],
    "CPU Scheduling": ["6,6 18,6 18,18 6,18 6,6", "9,2 9,6", "15,2 15,6", "9,18 9,22", "15,18 15,22", "2,9 6,9", "2,15 6,15", "18,9 22,9", "18,15 22,15"],
    "Threads && Sync": ["3,8 18,8 14,4", "21,16 6,16 10,20"],
    "Deadlock": ["12,3 22,20 2,20 12,3", "12,9 12,14", "12,17 12,18"],
    "Memory": ["3,4 21,4 21,9 3,9 3,4", "3,11 21,11 21,15 3,15 3,11", "3,17 21,17 21,20 3,20 3,17"],
    "Disk": ["12,2 19,5 22,12 19,19 12,22 5,19 2,12 5,5 12,2", "12,10 14,12 12,14 10,12 12,10", "14,10 18,6"],
}


def icon(name):
    pix = QPixmap(48, 48)
    pix.fill(Qt.transparent)
    p = QPainter(pix)
    p.setRenderHint(QPainter.Antialiasing)
    p.scale(2, 2)
    p.setPen(QPen(QColor(GOLD), 1.8, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
    for line in ICONS[name]:
        p.drawPolyline(QPolygonF([QPointF(*map(float, pt.split(","))) for pt in line.split()]))
    p.end()
    return QIcon(pix)


def stats(items):
    """Row of summary cards from (caption, value) pairs."""
    box = QWidget()
    row = QHBoxLayout(box)
    row.setContentsMargins(0, 0, 0, 0)
    row.setSpacing(12)
    for caption, value in items:
        f = QFrame()
        f.setObjectName("stat")
        v = QVBoxLayout(f)
        for text, name in ((str(value), "statValue"), (caption, "muted")):
            w = QLabel(text)
            w.setObjectName(name)
            w.setWordWrap(True)
            v.addWidget(w)
        row.addWidget(f, 1)
    return box


def scroller(widget, height):
    s = QScrollArea()
    s.setWidgetResizable(True)
    s.setWidget(widget)
    s.setFixedHeight(height)
    return s


class Lanes(QWidget):
    """One column per output line, in print order: events = (lane, text, colour, tip)."""

    def __init__(self, lanes, events):
        super().__init__()
        self.lanes, self.events = lanes, events
        self.setFixedHeight(len(lanes) * 38 + 8)
        self.setMinimumWidth(150 + 46 * len(events))

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        for i, name in enumerate(self.lanes):
            p.setPen(Qt.NoPen)
            p.setBrush(QColor("#f1f7fc"))
            p.drawRoundedRect(QRectF(0, i * 38 + 3, self.width(), 32), 6, 6)
            p.setPen(QColor(NAVY))
            p.drawText(QRectF(10, i * 38 + 3, 135, 32), Qt.AlignVCenter, name)
        for x, (lane, text, colour, _) in enumerate(self.events):
            r = QRectF(150 + x * 46, lane * 38 + 7, 40, 24)
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(colour))
            p.drawRoundedRect(r, 6, 6)
            p.setPen(Qt.white)
            p.drawText(r, Qt.AlignCenter, text)


class MemoryMap(QWidget):
    """Final layout of the holes; block widths are proportional to KB."""

    def __init__(self, sizes, allocations, colour):
        super().__init__()  # allocations = [(pid, kb, hole_number)]
        self.sizes, self.allocations, self.colour = sizes, allocations, colour
        self.setFixedHeight(len(sizes) * 40)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        scale = (self.width() - 190) / max(self.sizes)
        for i, size in enumerate(self.sizes):
            y, x, free = i * 40 + 5, 100.0, size
            p.setPen(QColor(NAVY))
            p.drawText(QRectF(0, y, 95, 28), Qt.AlignVCenter, f"Hole {i + 1} · {size}")
            for pid, kb, hole in self.allocations:
                if hole == i + 1:
                    r = QRectF(x, y, kb * scale, 28)
                    p.setPen(QPen(Qt.white, 1))
                    p.setBrush(self.colour(pid))
                    p.drawRect(r)
                    p.setPen(Qt.white)
                    p.drawText(r, Qt.AlignCenter, f"{pid} {kb}" if r.width() > 55 else pid)
                    x, free = x + kb * scale, free - kb
            p.setPen(QPen(QColor("#7fb3d9"), 1, Qt.DashLine))
            p.setBrush(QBrush(QColor(SKY)))
            p.drawRect(QRectF(x, y, free * scale, 28))
            p.setPen(QColor(MUTED))
            p.drawText(QRectF(x + free * scale + 8, y, 90, 28), Qt.AlignVCenter, f"{free} KB free")
