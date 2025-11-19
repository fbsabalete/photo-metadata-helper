import json
import os
import shutil
import sys
import time
from datetime import datetime

import piexif
from PyQt6.QtCore import Qt, QDateTime, QTime, QEvent
from PyQt6.QtGui import QPixmap
from PyQt6.QtWidgets import (
    QApplication, QLabel, QPushButton, QVBoxLayout, QWidget, QLineEdit,
    QFileDialog, QStackedWidget, QSpinBox, QTimeEdit
)


class MenuScreen(QWidget):
    def __init__(self, start_cb):
        super().__init__()
        self.start_cb = start_cb
        self.src = QLineEdit()
        self.dest = QLineEdit()
        b1 = QPushButton("Selecionar Pasta de Fotos")
        b2 = QPushButton("Selecionar pasta destino")
        b3 = QPushButton("Iniciar")
        b1.clicked.connect(lambda: self.src.setText(QFileDialog.getExistingDirectory(self)))
        b2.clicked.connect(lambda: self.dest.setText(QFileDialog.getExistingDirectory(self)))
        b3.clicked.connect(self.start)
        l = QVBoxLayout(self)
        l.addWidget(self.src)
        l.addWidget(b1)
        l.addWidget(self.dest)
        l.addWidget(b2)
        l.addWidget(b3)

    def start(self):
        if self.src.text() and self.dest.text():
            self.start_cb(self.src.text(), self.dest.text())


class EditorScreen(QWidget):
    def __init__(self, src, dest, back_cb):
        super().__init__()
        self.src = src
        self.dest = dest
        self.back_cb = back_cb
        os.makedirs(dest, exist_ok=True)

        def extract_number(name):
            base = os.path.splitext(name)[0]
            digits = "".join(c for c in base if c.isdigit())
            return int(digits) if digits else float("inf")

        self.files = sorted(
            [f for f in os.listdir(src) if f.lower().endswith((".jpg", ".jpeg"))],
            key=extract_number
        )

        self.state_file = ".last_state.json"
        self.history = []
        self.last_enter_time = 0
        self.i = 0
        self.load_state()

        self.last_dt = None
        self.img = QLabel()

        self.year = QSpinBox()
        self.year.setRange(1900, 2100)

        self.month = QSpinBox()
        self.month.setRange(1, 12)

        self.day = QSpinBox()
        self.day.setRange(1, 31)

        self.time = QTimeEdit()
        self.time.setDisplayFormat("HH:mm:ss")
        self.time.setTime(QTime.currentTime())

        self.btn = QPushButton("Salvar e ir pra proxima")
        self.btn.clicked.connect(self.next)

        self.backBtn = QPushButton("Anterior")
        self.backBtn.clicked.connect(self.go_back)

        l = QVBoxLayout(self)
        l.addWidget(self.img)
        l.addWidget(self.year)
        l.addWidget(self.month)
        l.addWidget(self.day)
        l.addWidget(self.time)
        l.addWidget(self.backBtn)
        l.addWidget(self.btn)

        self.installEventFilter(self)

        self.load()

    def go_back(self):
        if self.i <= 0:
            return

        prev_index = self.i - 1

        if prev_index < len(self.history):
            h = self.history[prev_index]
            if os.path.exists(h["output"]):
                os.remove(h["output"])

        self.i = prev_index
        self.load()

    def eventFilter(self, obj, event):
        if event.type() == QEvent.Type.KeyPress and event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            now = time.time()
            if now - self.last_enter_time < 0.25:
                return True
            self.last_enter_time = now
            self.next()
            return True
        return super().eventFilter(obj, event)

    def load(self):
        f = os.path.join(self.src, self.files[self.i])
        pix = QPixmap(f)
        pix = pix.scaled(self.img.width(), self.img.height(),
                         Qt.AspectRatioMode.KeepAspectRatio,
                         Qt.TransformationMode.SmoothTransformation)
        self.img.setAlignment(Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignTop)
        self.img.setPixmap(pix)

        if self.last_dt is None:
            now = QDateTime.currentDateTime()
            self.year.setValue(now.date().year())
            self.month.setValue(now.date().month())
            self.day.setValue(now.date().day())
            self.time.setTime(now.time())
        else:
            base = QDateTime(
                self.last_dt.year, self.last_dt.month, self.last_dt.day,
                self.last_dt.hour, self.last_dt.minute, self.last_dt.second
            ).addSecs(60)
            self.year.setValue(base.date().year())
            self.month.setValue(base.date().month())
            self.day.setValue(base.date().day())
            self.time.setTime(base.time())

    def next(self):
        t = f"{self.year.value():04d}:{self.month.value():02d}:{self.day.value():02d} {self.time.time().toString('HH:mm:ss')}"
        self.last_dt = datetime.strptime(t, "%Y:%m:%d %H:%M:%S")
        if t:
            self.last_dt = datetime.strptime(t, "%Y:%m:%d %H:%M:%S")
            ts = self.last_dt.strftime("%Y-%m-%d_%H-%M-%S")
            orig = self.files[self.i]
            name = f"{ts}_{orig}"
            src_f = os.path.join(self.src, orig)
            dst_f = os.path.join(self.dest, name)
            shutil.copy2(src_f, dst_f)
            exif = piexif.load(dst_f)
            exif["Exif"][piexif.ExifIFD.DateTimeOriginal] = t.encode()
            exif["0th"][piexif.ImageIFD.DateTime] = t.encode()
            piexif.insert(piexif.dump(exif), dst_f)
            self.history.append({
                "input": src_f,
                "output": dst_f
            })
            self.save_state()
        self.i += 1
        if self.i < len(self.files):
            self.load()
        else:
            self.clear_state()
            self.back_cb()

    def load_state(self):
        if not os.path.exists(self.state_file):
            return
        try:
            with open(self.state_file, "r") as f:
                state = json.load(f)
            print(state.get("folder"))
            print(self.src)
            print(state.get("folder") == self.src)
            if state.get("folder") == self.src:
                self.i = state.get("last_index", 0) + 1
        except:
            pass

    def save_state(self):
        try:
            with open(self.state_file, "w") as f:
                json.dump({
                    "folder": self.src,
                    "last_index": self.i
                }, f)
        except:
            pass

    def clear_state(self):
        if os.path.exists(self.state_file):
            os.remove(self.state_file)


class MainWindow(QWidget):
    def __init__(self):
        super().__init__()
        self.stack = QStackedWidget(self)
        self.menu = MenuScreen(self.start_editor)
        self.stack.addWidget(self.menu)
        l = QVBoxLayout(self)
        l.addWidget(self.stack)

    def start_editor(self, src, dest):
        editor = EditorScreen(src, dest, self.show_menu)
        self.stack.addWidget(editor)
        self.stack.setCurrentWidget(editor)

    def show_menu(self):
        self.stack.setCurrentWidget(self.menu)


if __name__ == "__main__":
    app = QApplication([])
    w = MainWindow()
    w.show()
    sys.exit(app.exec())
