#!/usr/bin/env python3
"""NIIT-OS Simulator - desktop GUI.

Every number shown here comes from the C++ simulator (./niit_os). This file
only writes the job list, runs the program and draws its output.
"""
import os
import re
import sys
import tempfile

from PyQt5.QtCore import Qt, QProcess, QRectF, QPointF, QTimer, QSize
from PyQt5.QtGui import QColor, QPainter, QPen, QFont, QPixmap, QPolygonF, QIcon
from PyQt5.QtWidgets import (
    QApplication, QMainWindow, QWidget, QLabel, QPushButton, QFrame, QHBoxLayout,
    QVBoxLayout, QGridLayout, QStackedWidget, QTableWidget, QTableWidgetItem,
    QHeaderView, QScrollArea, QPlainTextEdit, QFileDialog, QMessageBox,
    QTabWidget, QAbstractItemView, QSizePolicy, QProgressBar)

import ui

HERE = os.path.dirname(os.path.abspath(__file__))
BINARY = os.path.join(HERE, "niit_os")

# Palette sampled from the institute logo.
NAVY, BLUE, BLUE_DARK = "#0a2a4a", "#1565a8", "#0a2a4a"
SKY, GOLD, ORANGE = "#3ca1d4", "#d4af37", "#db842e"
TINT, BG = "#ddeef8", "#f3f7fa"
TEXT, MUTED, LINE = "#0f172a", "#5b6b7c", "#dde6ee"
GREEN, RED, AMBER = "#15803d", "#b91c1c", "#b45309"
JOB_COLOURS = ["#04365b", "#1d7fb3", "#b8641a", "#0f766e", "#6d28d9",
               "#a3274f", "#4d7c0f", "#475569"]

STYLE = f"""
* {{ font-family: 'Inter','Segoe UI','Ubuntu','DejaVu Sans'; font-size: 13px; color: {TEXT}; }}
QMainWindow, #page, QScrollArea, #scrollBody {{ background: {BG}; border: none; }}
#header {{ background: white;
    border-bottom: 3px solid {GOLD}; }}
#header QLabel {{ color: {NAVY}; background: transparent; }}
#sidebar {{ background: {NAVY}; }}
#sidebar QPushButton {{ color: #cfe3f2; background: transparent; border: none;
    border-left: 4px solid transparent; text-align: left; padding: 13px 18px; font-size: 14px; }}
#sidebar QPushButton:hover {{ background: #0a4a78; color: white; }}
#sidebar QPushButton:checked {{ background: {BLUE}; color: white;
    border-left: 4px solid {GOLD}; font-weight: bold; }}
#card {{ background: white; border: 1px solid {LINE}; border-radius: 10px; }}
#h1 {{ font-size: 21px; font-weight: bold; color: {NAVY}; }}
#h2 {{ font-size: 14px; font-weight: bold; color: {NAVY}; }}
#muted {{ color: {MUTED}; }}
QPushButton#primary {{ background: {BLUE}; color: white; border: none; border-radius: 7px;
    padding: 9px 20px; font-weight: bold; }}
QPushButton#primary:hover {{ background: {BLUE_DARK}; }}
QPushButton#primary:disabled {{ background: #93b0c6; }}
QPushButton#ghost {{ background: white; color: {BLUE}; border: 1px solid {BLUE};
    border-radius: 7px; padding: 8px 14px; }}
QPushButton#ghost:hover {{ background: {TINT}; }}
QTableWidget {{ background: white; border: none; gridline-color: {LINE};
    alternate-background-color: #f7fafc; selection-background-color: {TINT};
    selection-color: {TEXT}; }}
QHeaderView::section {{ background: {TINT}; color: {NAVY}; border: none;
    padding: 8px; font-weight: bold; }}
QPlainTextEdit {{ background: {NAVY}; color: #e3f0fa; border: none; border-radius: 8px;
    font-family: 'JetBrains Mono','Consolas','DejaVu Sans Mono'; padding: 8px; }}
QTabWidget::pane {{ border: none; }}
#stat {{ background: white; border: 1px solid {LINE}; border-top: 3px solid {GOLD}; border-radius: 10px; }}
#statValue {{ font-size: 24px; font-weight: bold; color: {NAVY}; }}
QPushButton#gold {{ background: {GOLD}; color: {NAVY}; border: none; border-radius: 8px; padding: 13px 28px; font-size: 15px; font-weight: bold; }}
QPushButton#gold:hover {{ background: #e6c353; }}
QPushButton:focus {{ outline: none; border: 2px solid {SKY}; }}
QToolTip {{ background: {NAVY}; color: white; border: 1px solid {GOLD}; padding: 5px; }}
QProgressBar {{ border: none; background: {TINT}; max-height: 4px; }}
QProgressBar::chunk {{ background: {GOLD}; }}
QMessageBox, QDialog {{ background: white; }}
QTabBar::tab {{ background: transparent; color: {MUTED}; padding: 8px 16px;
    border-bottom: 3px solid transparent; }}
QTabBar::tab:selected {{ color: {BLUE}; border-bottom: 3px solid {ORANGE}; font-weight: bold; }}
"""


def label(text, name=None, wrap=False):
    w = QLabel(text)
    if name:
        w.setObjectName(name)
    w.setWordWrap(wrap)
    return w


def button(text, slot, name="primary"):
    b = QPushButton(text)
    b.setObjectName(name)
    b.setCursor(Qt.PointingHandCursor)
    b.clicked.connect(slot)
    return b


def card(title=None):
    frame = QFrame()
    frame.setObjectName("card")
    frame.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Maximum)
    lay = QVBoxLayout(frame)
    lay.setContentsMargins(16, 14, 16, 14)
    lay.setSpacing(10)
    if title:
        lay.addWidget(label(title, "h2"))
    return frame, lay


def table(headers, rows, editable=False, fit=True):
    t = QTableWidget(len(rows), len(headers))
    t.setHorizontalHeaderLabels(headers)
    t.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
    t.verticalHeader().setVisible(False)
    t.setAlternatingRowColors(True)
    if not editable:
        t.setEditTriggers(QAbstractItemView.NoEditTriggers)
    for r, row in enumerate(rows):
        for c, value in enumerate(row):
            item = QTableWidgetItem(str(value))
            item.setTextAlignment(Qt.AlignCenter)
            t.setItem(r, c, item)
    if fit:
        t.setFixedHeight(40 + 31 * max(len(rows), 1))
        t.verticalHeader().setDefaultSectionSize(31)
    return t


def pid_colour(pid):
    digits = re.sub(r"\D", "", pid) or "0"
    return QColor(JOB_COLOURS[(int(digits) - 1) % len(JOB_COLOURS)])


class Gantt(QWidget):
    def __init__(self, segments):
        super().__init__()
        self.segments = segments  # (pid, start, end)
        end = segments[-1][2] if segments else 1
        self.setFixedHeight(84)
        self.setMinimumWidth(min(max(600, len(segments) * 34, end * 8), 30000))

    def paintEvent(self, _):
        if not self.segments:
            return
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        end = self.segments[-1][2]
        scale = (self.width() - 30) / end
        small = QFont(self.font())
        small.setPointSize(8)
        last_tick = -100
        for pid, a, b in self.segments:
            rect = QRectF(10 + a * scale, 8, (b - a) * scale, 40)
            p.setPen(QPen(Qt.white, 1.5))
            p.setBrush(pid_colour(pid))
            p.drawRoundedRect(rect, 4, 4)
            p.setPen(Qt.white)
            p.setFont(small)
            if rect.width() >= 18:
                p.drawText(rect, Qt.AlignCenter, pid)
        for t in [s[1] for s in self.segments] + [end]:
            x = 10 + t * scale
            if x - last_tick >= 22:
                p.setPen(QColor(MUTED))
                p.drawText(QRectF(x - 20, 54, 40, 18), Qt.AlignCenter, str(t))
                last_tick = x


class Bars(QWidget):
    """Horizontal bars; the best entry is highlighted."""

    def __init__(self, data, unit="", best=None):
        super().__init__()
        self.data, self.unit, self.best = data, unit, best
        self.setFixedHeight(30 * len(data) + 4)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        top = max([v for _, v in self.data] + [1])
        left, right = 170, 120
        room = max(self.width() - left - right, 50)
        for i, (name, value) in enumerate(self.data):
            y = i * 30 + 4
            p.setPen(QColor(TEXT))
            p.drawText(QRectF(0, y, left - 10, 22), Qt.AlignRight | Qt.AlignVCenter, name)
            w = room * value / top
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(ORANGE if name == self.best else "#a9c6da"))
            p.drawRoundedRect(QRectF(left, y + 2, max(w, 2), 18), 4, 4)
            p.setPen(QColor(TEXT))
            p.drawText(QRectF(left + w + 8, y, right, 22), Qt.AlignVCenter,
                       f"{value:g}{self.unit}")


class HeadChart(QWidget):
    """Disk head position, service order top to bottom."""

    def __init__(self, path):
        super().__init__()
        self.path = path
        self.setFixedHeight(46 + 30 * len(path))

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w = self.width() - 60
        x = lambda track: 30 + w * track / 199
        p.setPen(QColor(MUTED))
        for t in range(0, 200, 40):
            p.drawText(QRectF(x(t) - 20, 0, 40, 18), Qt.AlignCenter, str(t))
        p.drawText(QRectF(x(199) - 20, 0, 40, 18), Qt.AlignCenter, "199")
        p.setPen(QPen(QColor(LINE), 1))
        for t in list(range(0, 200, 40)) + [199]:
            p.drawLine(QPointF(x(t), 22), QPointF(x(t), self.height()))
        pts = [QPointF(x(t), 34 + 30 * i) for i, t in enumerate(self.path)]
        p.setPen(QPen(QColor(BLUE), 2.5))
        p.drawPolyline(QPolygonF(pts))
        for i, (pt, t) in enumerate(zip(pts, self.path)):
            p.setPen(QPen(Qt.white, 2))
            p.setBrush(QColor(NAVY if i == 0 else BLUE))
            p.drawEllipse(pt, 6, 6)
            p.setPen(QColor(TEXT))
            dx = 10 if pt.x() < self.width() - 110 else -90
            p.drawText(QRectF(pt.x() + dx, pt.y() - 20, 80, 18),
                       Qt.AlignLeft if dx > 0 else Qt.AlignRight,
                       f"start {t}" if i == 0 else str(t))


# ---------- output parsers ----------

def parse_scheduling(out):
    results = []
    pattern = re.compile(
        r"\n([^\n]+)\nGantt: (.*?)\|\nPID[^\n]*\n(.*?)"
        r"Average Waiting Time: ([\d.]+) \| Context switches: (\d+)", re.S)
    for name, gantt, rows, avg, switches in pattern.findall(out):
        results.append(dict(
            name=name,
            gantt=[(a, int(b), int(c)) for a, b, c in
                   re.findall(r"(\S+)\((\d+)-(\d+)\)", gantt)],
            rows=[line.split() for line in rows.strip().splitlines()],
            avg=float(avg), switches=int(switches)))
    children = re.findall(r"(\S+)\s+OS-PID=(\d+)\s+exit=(-?\d+)", out)
    best = re.search(r"Recommended: (.*?) \(", out)
    return results, children, best.group(1) if best else None


class Page(QWidget):
    """Title, run button and a scrollable result area."""
    choice = None

    def __init__(self, app, title, subtitle):
        super().__init__()
        self.app = app
        self.setObjectName("page")
        outer = QVBoxLayout(self)
        outer.setContentsMargins(24, 18, 24, 12)
        head = QHBoxLayout()
        titles = QVBoxLayout()
        titles.addWidget(label(title, "h1"))
        titles.addWidget(label(subtitle, "muted", True))
        head.addLayout(titles, 1)
        self.run_button = button("▶  Run simulation", self.run)
        head.addWidget(self.run_button)
        outer.addLayout(head)
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        outer.addWidget(self.scroll, 1)
        self.clear()

    def clear(self):
        body = QWidget()
        body.setObjectName("scrollBody")
        self.body = QVBoxLayout(body)
        self.body.setContentsMargins(0, 8, 6, 8)
        self.body.setSpacing(14)
        self.body.setAlignment(Qt.AlignTop)
        self.scroll.setWidget(body)

    def placeholder(self):
        self.clear()
        frame, lay = card()
        hint = label("Press “Run simulation” to see the results.", "muted")
        hint.setAlignment(Qt.AlignCenter)
        hint.setMinimumHeight(160)
        lay.addWidget(hint)
        self.body.addWidget(frame)

    def run(self):
        self.app.run_module(self)

    def show_output(self, out):
        self.clear()
        self.render(out)

    def add(self, title):
        frame, lay = card(title)
        self.body.addWidget(frame)
        return lay


class Scheduling(Page):
    choice = 1

    def render(self, out):
        results, children, best = parse_scheduling(out)
        if not results:
            raise ValueError("no scheduler results in the output")
        turn = [(r["name"], round(sum(int(x[2]) for x in r["rows"]) / len(r["rows"]), 2)) for r in results]
        calm = min(results, key=lambda r: r["switches"])
        self.body.addWidget(ui.stats([("Recommended algorithm", best),
            ("Lowest average waiting time", f"{min(r['avg'] for r in results):.2f}"),
            ("Fewest context switches: " + calm["name"], calm["switches"])]))
        self.add("Average turnaround time").addWidget(
            Bars(turn, "", min(turn, key=lambda t: t[1])[0]))
        self.add(f"Recommended: {best} (lowest average waiting time)").addWidget(
            Bars([(r["name"], r["avg"]) for r in results], " avg WT", best))
        lay = self.add("Schedules")
        tabs = QTabWidget()
        for r in results:
            tab = QWidget()
            v = QVBoxLayout(tab)
            v.addWidget(label(f"Average waiting time <b>{r['avg']:.2f}</b> &nbsp;·&nbsp; "
                              f"Context switches <b>{r['switches']}</b>"))
            gs = QScrollArea()
            gs.setWidget(Gantt(r["gantt"]))
            gs.setWidgetResizable(True)
            gs.setFixedHeight(104)
            v.addWidget(gs)
            v.addWidget(table(["PID", "Completion", "Turnaround", "Waiting"], r["rows"]))
            v.addStretch()
            tabs.addTab(tab, r["name"])
        tabs.setMinimumHeight(220 + 31 * len(results[0]["rows"]))
        lay.addWidget(tabs)
        note = re.search(r"Starvation risk: [^\n]+", out)
        if note:
            lay.addWidget(label(note.group(0), "muted", True))
        self.add("fork() / waitpid(): reaped child processes").addWidget(
            table(["Job", "OS PID", "Exit status"], children))


class Threads(Page):
    choice = 2

    def render(self, out):
        race = re.findall(r"(Without|With) mutex: expected (\d+), actual (\d+)", out)
        lay = self.add("Race condition: 4 threads × 100,000 increments")
        row = QHBoxLayout()
        for kind, expected, actual in race:
            colour = GREEN if expected == actual else RED
            row.addWidget(label(
                f"{kind} mutex<br><span style='font-size:28px;color:{colour}'><b>{int(actual):,}</b>"
                f"</span><br><span style='color:{MUTED}'>expected {int(expected):,}</span>"))
        lay.addLayout(row)
        lay.addWidget(label("The unprotected run can vary between runs, and may "
                            "occasionally match by chance.", "muted", True))
        pc = [(0 if w == "Producer submitted" else 1, p, pid_colour(p), "")
              for w, p in re.findall(r"(Producer submitted|Dispatcher processed) (\S+)", out)]
        self.add("Producer–consumer: events in print order").addWidget(
            ui.scroller(ui.Lanes(["Producers", "Consumers"], pc), 108))
        rw = [(int(m) if m else 3, f"v{v}", BLUE if m else "#8a6d12", "")
              for m, v in re.findall(r"(?:Monitor (\d+) reads table|Kernel updates table to) version (\d+)", out)]
        self.add("Reader–writer: table version seen by each thread").addWidget(
            ui.scroller(ui.Lanes(["Monitor 0", "Monitor 1", "Monitor 2", "Kernel (writer)"], rw), 184))
        out = out.split("\n--- Banker")[0]
        sections = re.split(r"\n--- (.*?) ---\n", out)
        for title, text in zip(sections[1::2], sections[2::2]):
            text = text.split("\n=====")[0].strip()
            if title == "Race condition":
                continue
            box = QPlainTextEdit(text)
            box.setReadOnly(True)
            box.setFixedHeight(130)
            self.add(title).addWidget(box)


class Deadlock(Page):
    choice = 3

    def render(self, out):
        seq = re.search(r"Safe sequence: ([^\n]+)", out)
        lay = self.add("Banker's algorithm")
        lay.addWidget(label(
            f"<span style='font-size:20px;color:{GREEN}'><b>SAFE</b></span> &nbsp; "
            + " → ".join(seq.group(1).split()) if seq else
            f"<span style='color:{RED}'><b>Unsafe initial state</b></span>"))
        row = QHBoxLayout()
        for name, data in re.findall(r"Matrix (\w+): ([\d ;]+)", out):
            cells = [x.split() for x in data.split(";") if x.strip()]
            box = QVBoxLayout()
            box.addWidget(label(name, "h2"))
            rows = [[f"P{i}"] + c for i, c in enumerate(cells)] if len(cells) > 1 else [["Free"] + cells[0]]
            box.addWidget(table(["", "A", "B", "C"], rows))
            box.addStretch()
            row.addLayout(box)
            if row.count() == 3:
                self.add("Banker input (initial state)" if name == "Need" else "Deadlock detection input").addLayout(row)
                row = QHBoxLayout()
        if row.count():
            self.add("Deadlock detection input").addLayout(row)
        reqs = re.findall(r"(P\d+) (GRANTED|DENIED): ([^\n]+)", out)
        t = table(["Process", "Decision", "Reason"], reqs)
        for r, (_, decision, _) in enumerate(reqs):
            t.item(r, 1).setForeground(QColor(GREEN if decision == "GRANTED" else RED))
        lay.addWidget(t)
        lay = self.add("Detection and recovery")
        for line in out.split("--- Detection and recovery ---")[1].split("\n=====")[0].split("\n--- Dynamic")[0].strip().splitlines():
            if line.startswith("Matrix"):
                continue
            key, sep, value = line.partition(":")
            if line.startswith("Remaining") and not value.strip():
                line = f"<span style='color:{GREEN}'>No processes remain deadlocked</span>"
            elif key == "Deadlocked":
                line = f"<span style='color:{RED}'><b>Deadlocked:</b> {value}</span>"
            elif sep:
                line = f"<b>{key}:</b>{value}"
            lay.addWidget(label(line))


class Memory(Page):
    choice = 4

    def render(self, out):
        mem = out.split("--- Dynamic partition allocation ---")[1].split("FCFS order")[0]
        parts = re.split(r"\n(Best Fit|Worst Fit|Next Fit)\n", mem)
        lay = self.add("Dynamic partition allocation (holes: 100, 500, 200, 300, 600 KB)")
        tabs = QTabWidget()
        height = 0
        for name, text in zip(parts[1::2], parts[2::2]):
            lines = text.strip().splitlines()
            rows = []
            for event, holes in zip(lines, lines[1:]):
                if not holes.startswith("Holes:"):
                    continue
                ok = re.match(r"(\S+) allocated (\d+) KB in hole (\d+)", event)
                no = re.match(r"(\S+) NOT allocated;.*fragmentation=(\w+)", event)
                state = holes.split()[1:]
                if ok:
                    rows.append([ok[1], f"{ok[2]} KB → hole {ok[3]}"] + state)
                elif no:
                    rows.append([no[1], f"Failed (ext. frag: {no[2]})"] + state)
            used = [(p, int(k), int(h)) for p, k, h in
                    re.findall(r"(\S+) allocated (\d+) KB in hole (\d+)", text)]
            t = table(["Job", "Result", "H1", "H2", "H3", "H4", "H5"], rows)
            t.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeToContents)
            for r, row in enumerate(rows):
                t.item(r, 1).setForeground(QColor(RED if row[1].startswith("Failed") else GREEN))
            tab = QWidget()
            v = QVBoxLayout(tab)
            v.addWidget(ui.MemoryMap([100, 500, 200, 300, 600], used, pid_colour))
            v.addWidget(t)
            total = re.search(r"Total free memory: [^\n]+", text)
            v.addWidget(label(total.group(0) if total else "", "muted"))
            v.addStretch()
            tabs.addTab(tab, name)
            height = max(height, 350 + 31 * len(rows))
        tabs.setMinimumHeight(height)
        lay.addWidget(tabs)


class Disk(Page):
    choice = 4

    def render(self, out):
        found = re.findall(r"(FCFS|SCAN|C-SCAN|LOOK) order: ([\d ]+?)\s+\| total movement=(\d+)", out)
        best = min(found, key=lambda f: int(f[2]))[0]
        worst = max(int(f[2]) for f in found)
        low = min(int(f[2]) for f in found)
        self.body.addWidget(ui.stats([("Shortest path", best), ("Tracks moved", low),
                                      ("Tracks saved against the longest", worst - low)]))
        self.add(f"Total head movement: {best} is lowest").addWidget(
            Bars([(n, int(m)) for n, _, m in found], " tracks", best))
        lay = self.add("Head path (initial head at track 53)")
        tabs = QTabWidget()
        for name, order, total in found:
            path = [53] + [int(x) for x in order.split()]
            tab = QWidget()
            v = QVBoxLayout(tab)
            v.addWidget(label(f"Total movement: <b>{total}</b> tracks"))
            v.addWidget(HeadChart(path))
            v.addStretch()
            tabs.addTab(tab, name)
        tabs.setMinimumHeight(140 + 30 * max(len(f[1].split()) + 1 for f in found))
        lay.addWidget(tabs)


class Jobs(QWidget):
    COLUMNS = ["PID", "Arrival", "Burst", "Priority", "Memory (KB)", "Disk track"]

    def __init__(self, app):
        super().__init__()
        self.app = app
        self.setObjectName("page")
        lay = QVBoxLayout(self)
        lay.setContentsMargins(24, 18, 24, 16)
        top = QHBoxLayout()
        top.addWidget(label("Dashboard", "h1"), 1)
        go = button("▶  Run Simulation", lambda: app.run_all(), "gold")
        go.setToolTip("Run all five modules on this workload (F5)")
        go.setShortcut("F5")
        top.addWidget(go)
        lay.addLayout(top)
        self.cards = QVBoxLayout()
        lay.addLayout(self.cards)
        lay.addWidget(label("Double-click a cell to edit. All modules except Deadlock use "
                            "these jobs (its matrices are fixed in the C++ code).", "muted", True))
        frame, inner = card()
        frame.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Expanding)
        self.table = table(self.COLUMNS, [], editable=True, fit=False)
        self.table.verticalHeader().setDefaultSectionSize(34)
        self.table.itemChanged.connect(lambda _: self.changed())
        inner.addWidget(self.table)
        lay.addWidget(frame, 1)
        row = QHBoxLayout()
        for text, slot in [("+ Add job", self.add_job), ("− Remove selected", self.remove),
                           ("Open file…", self.open), ("Save as…", self.save)]:
            row.addWidget(button(text, slot, "ghost"))
        row.addStretch()
        lay.addLayout(row)
        path = os.path.join(HERE, "jobs.txt")
        if os.path.exists(path):
            self.load(path)

    def changed(self):
        rows = self.table.rowCount()
        def column(c):
            cells = (self.table.item(r, c) for r in range(rows))
            return [int(i.text()) for i in cells if i and i.text().strip().isdecimal()]
        burst = column(2)
        while self.cards.count():
            self.cards.takeAt(0).widget().deleteLater()
        self.cards.addWidget(ui.stats([("Jobs", rows), ("Total CPU burst", sum(burst)),
            ("Average burst", f"{sum(burst) / max(len(burst), 1):.1f}"),
            ("Memory requested (KB)", sum(column(4)))]))
        self.app.invalidate()

    def set_row(self, r, values):
        for c, value in enumerate(values):
            item = QTableWidgetItem(str(value))
            item.setTextAlignment(Qt.AlignCenter)
            self.table.setItem(r, c, item)

    def load(self, path):
        try:
            with open(path, encoding="utf-8") as f:
                rows = [line.replace(",", " ").split() for line in f
                        if line.strip() and not line.startswith("#")]
            rows = [r[:6] for r in rows if len(r) >= 6]
            if not rows:
                raise ValueError("No job rows found.")
        except (OSError, UnicodeError, ValueError) as e:
            QMessageBox.warning(self, "Cannot open file", str(e))
            return
        self.table.setRowCount(len(rows))
        for r, row in enumerate(rows):
            self.set_row(r, row)
        self.changed()

    def text(self):
        """Validated file contents; raises ValueError with a readable message."""
        lines, seen = ["# PID arrival burst priority memory_KB disk_track"], set()
        limits = [(0, 10000), (1, 1000), (0, 1000), (1, 1000000), (0, 199)]
        for r in range(self.table.rowCount()):
            cells = [self.table.item(r, c).text().strip() if self.table.item(r, c) else ""
                     for c in range(6)]
            if not re.fullmatch(r"P\d{1,6}", cells[0]) or cells[0] in seen:
                raise ValueError(f"Row {r + 1}: PID must be unique, like P7.")
            seen.add(cells[0])
            for name, value, (low, high) in zip(self.COLUMNS[1:], cells[1:], limits):
                if not re.fullmatch(r"\d{1,7}", value) or not low <= int(value) <= high:
                    raise ValueError(f"Row {r + 1}: {name} must be a whole number {low}–{high}.")
            lines.append(" ".join(cells))
        if not seen:
            raise ValueError("Add at least one job.")
        return "\n".join(lines) + "\n"

    def add_job(self):
        r = self.table.rowCount()
        used = [int(re.sub(r"\D", "", self.table.item(i, 0).text()) or 0)
                for i in range(r) if self.table.item(i, 0)]
        self.table.insertRow(r)
        self.set_row(r, [f"P{max(used + [0]) + 1}", 0, 5, 1, 100, 50])
        self.changed()

    def remove(self):
        for r in sorted({i.row() for i in self.table.selectedIndexes()}, reverse=True):
            self.table.removeRow(r)
        self.changed()

    def open(self):
        path, _ = QFileDialog.getOpenFileName(self, "Open jobs file", HERE, "Text (*.txt);;All (*)")
        if path:
            self.load(path)

    def save(self):
        try:
            text = self.text()
            path, _ = QFileDialog.getSaveFileName(self, "Save jobs file", HERE, "Text (*.txt)")
            if path:
                with open(path, "w", encoding="utf-8") as f:
                    f.write(text)
        except (OSError, ValueError) as e:
            QMessageBox.warning(self, "Cannot save", str(e))


class Main(QMainWindow):
    def __init__(self):
        super().__init__()
        self.process = None
        self.pages = []
        self.setWindowTitle("NIIT-OS Simulator")
        self.resize(1180, 780)
        self.setMinimumSize(820, 600)

        root = QWidget()
        self.setCentralWidget(root)
        outer = QVBoxLayout(root)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        header = QFrame()
        header.setObjectName("header")
        header.setFixedHeight(78)
        h = QHBoxLayout(header)
        h.setContentsMargins(20, 0, 20, 0)
        logo = label("<b style='font-size:26px'>NIIT</b>")
        pix = QPixmap(os.path.join(HERE, "logo.png"))  # institute logo
        if not pix.isNull():
            logo.setPixmap(pix.scaledToHeight(62, Qt.SmoothTransformation))
        h.addWidget(logo)
        h.addSpacing(14)
        h.addWidget(label("<b style='font-size:19px'>NIIT OS Simulator</b><br>"
                          "<span style='color:#8a6d12'>NASTP Institute of Information Technology</span>"))
        h.addStretch()
        outer.addWidget(header)
        self.busy = QProgressBar()
        self.busy.setRange(0, 0)
        self.busy.setTextVisible(False)
        self.busy.hide()
        outer.addWidget(self.busy)
        if not pix.isNull():
            self.setWindowIcon(QIcon(pix))

        body = QHBoxLayout()
        body.setSpacing(0)
        outer.addLayout(body, 1)
        side = QFrame()
        side.setObjectName("sidebar")
        side.setFixedWidth(220)
        self.side = side
        s = QVBoxLayout(side)
        s.setContentsMargins(0, 14, 0, 14)
        s.setSpacing(2)
        body.addWidget(side)
        self.stack = QStackedWidget()
        body.addWidget(self.stack, 1)

        self.jobs = Jobs(self)
        self.pages = [
            Scheduling(self, "CPU Scheduling", "FCFS, SJF, Priority, Round Robin (q=3), LJF and LRTF."),
            Threads(self, "Threads & Synchronisation", "Producer–consumer, reader–writer and a race condition."),
            Deadlock(self, "Deadlock", "Banker's avoidance, detection and recovery."),
            Memory(self, "Memory Management", "Best Fit, Worst Fit and Next Fit."),
            Disk(self, "Disk Scheduling", "FCFS, SCAN, C-SCAN and LOOK.")]
        self.nav = []
        self.names = names = ["Dashboard", "CPU Scheduling", "Threads && Sync", "Deadlock", "Memory", "Disk"]
        for i, (name, page) in enumerate(zip(names, [self.jobs] + self.pages)):
            self.stack.addWidget(page)
            b = QPushButton(name)
            b.setCheckable(True)
            b.setIcon(ui.icon(name))
            b.setIconSize(QSize(20, 20))
            b.setToolTip(name.replace("&&", "&"))
            b.setCursor(Qt.PointingHandCursor)
            b.clicked.connect(lambda _, i=i: self.go(i))
            s.addWidget(b)
            self.nav.append(b)
        s.addStretch()
        for p in self.pages:
            p.placeholder()
        self.go(0)
        self.statusBar().showMessage("Ready")

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if hasattr(self, "nav") and len(self.nav) == 6:
            small = self.width() < 1060
            self.side.setFixedWidth(64 if small else 220)
            for b, name in zip(self.nav, self.names):
                b.setText("" if small else name)

    def run_all(self):
        self.run_module(None)

    def go(self, index):
        self.stack.setCurrentIndex(index)
        for i, b in enumerate(self.nav):
            b.setChecked(i == index)

    def invalidate(self):
        for p in self.pages:  # old results no longer match the workload
            p.placeholder()

    def run_module(self, page):
        if self.process:
            return
        try:
            text = self.jobs.text()
        except ValueError as e:
            QMessageBox.warning(self, "Check the workload", str(e))
            return
        if not os.access(BINARY, os.X_OK):
            QMessageBox.critical(self, "Simulator not built", "Run “make” in this folder first.")
            return
        handle, path = tempfile.mkstemp(suffix=".txt", prefix="niit_jobs_")
        with os.fdopen(handle, "w") as f:
            f.write(text)
        for p in self.pages:
            p.run_button.setEnabled(False)
        self.busy.show()
        self.jobs.setEnabled(False)
        self.statusBar().showMessage("Running…")

        proc = self.process = QProcess(self)
        timer = QTimer(proc)
        timer.setSingleShot(True)
        timer.timeout.connect(proc.kill)

        def done(*_):
            if self.process is not proc:
                return
            self.process = None
            timer.stop()
            self.busy.hide()
            out = bytes(proc.readAllStandardOutput()).decode(errors="replace")
            ok = proc.exitStatus() == QProcess.NormalExit and proc.exitCode() == 0
            os.unlink(path)
            for p in self.pages:
                p.run_button.setEnabled(True)
            self.jobs.setEnabled(True)
            try:
                if not ok:
                    err = bytes(proc.readAllStandardError()).decode(errors="replace")
                    raise ValueError(err or "the simulator crashed or timed out")
                for p in ([page] if page else self.pages):
                    p.show_output(out)
                self.statusBar().showMessage("Done" if page else "All five modules updated. Open any section in the sidebar.", 6000)
            except (ValueError, IndexError, AttributeError) as e:
                for p in ([page] if page else self.pages):
                    p.placeholder()
                self.statusBar().showMessage("Failed")
                QMessageBox.critical(self, "Simulation failed", str(e))
            proc.deleteLater()

        proc.finished.connect(done)
        # A process that fails to start never emits finished.
        proc.errorOccurred.connect(lambda e: e == QProcess.FailedToStart and done())
        proc.start(BINARY, [path])
        proc.write(f"{page.choice if page else 5}\n0\n".encode())
        proc.closeWriteChannel()
        timer.start(20000)


if __name__ == "__main__":
    QApplication.setAttribute(Qt.AA_EnableHighDpiScaling)
    QApplication.setAttribute(Qt.AA_UseHighDpiPixmaps)
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    app.setStyleSheet(STYLE)
    window = Main()
    window.show()
    sys.exit(app.exec_())
