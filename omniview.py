#!/usr/bin/env python3
import locale, os, sys, urllib.request
os.environ.setdefault("QT_QPA_PLATFORM", "xcb")  # necessário para embutir o mpv
from PyQt6.QtCore import Qt, QThread, QTimer, pyqtSignal
from PyQt6.QtGui import QImageReader, QKeySequence, QPixmap, QShortcut
from PyQt6.QtWidgets import *
import m3u

IMAGES = {"." + bytes(f).decode().lower() for f in QImageReader.supportedImageFormats()} | {".jpg"}
IMAGES -= {".pdf"}
LISTS = (".m3u", ".m3u8")

class Download(QThread):
    done = pyqtSignal(str, str, str)  # texto, url final, erro
    def __init__(self, url, parent):
        super().__init__(parent); self.url = url
    def run(self):
        try:
            req = urllib.request.Request(self.url, headers={"User-Agent": "OmniView/0.1"})
            with urllib.request.urlopen(req, timeout=20) as r:
                data = r.read(30_000_000)
                self.done.emit(data.decode("utf-8", "replace"), r.geturl(), "")
        except Exception as e:
            self.done.emit("", self.url, str(e))

class Photo(QLabel):
    def __init__(self):
        super().__init__(alignment=Qt.AlignmentFlag.AlignCenter)
        self.pix = QPixmap(); self.setMinimumSize(1, 1)
        self.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Ignored)
    def load(self, path):
        reader = QImageReader(path); reader.setAutoTransform(True)
        self.pix = QPixmap.fromImage(reader.read()); self.fit()
        return not self.pix.isNull()
    def fit(self):
        if not self.pix.isNull():
            self.setPixmap(self.pix.scaled(self.size(), Qt.AspectRatioMode.KeepAspectRatio,
                           Qt.TransformationMode.SmoothTransformation))
    def resizeEvent(self, e):
        self.fit()

class Window(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("OmniView"); self.resize(1100, 650); self.setAcceptDrops(True)
        self.items = []; self.player = None

        self.search = QLineEdit(placeholderText="Buscar nome ou grupo…")
        self.list = QListWidget()
        side = QWidget(); s = QVBoxLayout(side)
        for text, fn in (("Abrir arquivos", self.open_files), ("Abrir URL / M3U", self.open_url)):
            b = QPushButton(text); b.clicked.connect(fn); s.addWidget(b)
        s.addWidget(self.search); s.addWidget(self.list)

        self.video = QWidget(); self.video.setAttribute(Qt.WidgetAttribute.WA_NativeWindow)
        self.photo = Photo()
        self.stack = QStackedWidget(); self.stack.addWidget(self.photo); self.stack.addWidget(self.video)
        self.seek = QSlider(Qt.Orientation.Horizontal); self.seek.setRange(0, 1000)
        self.vol = QSlider(Qt.Orientation.Horizontal); self.vol.setRange(0, 100)
        self.vol.setValue(80); self.vol.setFixedWidth(120)
        bar = QHBoxLayout()
        for text, fn in (("⏮", lambda: self.step(-1)), ("⏯", self.pause), ("⏭", lambda: self.step(1))):
            b = QPushButton(text); b.clicked.connect(fn); bar.addWidget(b)
        bar.addWidget(self.seek); bar.addWidget(self.vol)
        self.controls = QWidget(); self.controls.setLayout(bar)
        right = QWidget(); r = QVBoxLayout(right); r.setContentsMargins(0, 0, 0, 0)
        r.addWidget(self.stack, 1); r.addWidget(self.controls)
        split = QSplitter(); split.addWidget(side); split.addWidget(right); split.setSizes([280, 820])
        self.side = side; self.setCentralWidget(split)

        self.search.textChanged.connect(self.filter)
        self.list.itemActivated.connect(lambda i: self.play(self.list.row(i)))
        self.seek.sliderReleased.connect(self.do_seek)
        self.vol.valueChanged.connect(lambda v: self.player and setattr(self.player, "volume", v))
        for key, fn in (("Space", self.pause), ("PgDown", lambda: self.step(1)),
                        ("PgUp", lambda: self.step(-1)), ("F11", self.fullscreen),
                        ("Escape", lambda: self.isFullScreen() and self.fullscreen())):
            QShortcut(QKeySequence(key), self, fn)
        self.timer = QTimer(self); self.timer.timeout.connect(self.tick); self.timer.start(500)

    def mpv(self):
        if self.player is None:
            try:
                import mpv
                locale.setlocale(locale.LC_NUMERIC, "C")
                self.player = mpv.MPV(wid=str(int(self.video.winId())), keep_open=True,
                                      force_window=True, hwdec="auto-safe")
                self.player.volume = self.vol.value()
            except (ImportError, OSError) as e:
                QMessageBox.critical(self, "OmniView", f"libmpv não disponível. Rode o instalador.\n{e}")
        return self.player

    def add(self, items):
        first = len(self.items)
        for name, group, src in items:
            self.items.append((name, group, src))
            self.list.addItem(f"{name}  [{group}]" if group else name)
        self.filter(self.search.text())
        return first

    def load(self, sources):
        new = []
        for src in sources:
            low = src.split("?")[0].lower()
            if "://" in src and low.endswith(LISTS):
                d = Download(src, self); d.done.connect(self.downloaded); d.start()
            elif low.endswith(LISTS):
                try:
                    with open(src, encoding="utf-8", errors="replace") as f:
                        new += m3u.parse(f.read(), os.path.dirname(os.path.abspath(src)))
                except OSError as e:
                    QMessageBox.warning(self, "OmniView", str(e))
            else:
                new.append((os.path.basename(src) or src, "", src))
        if new:
            self.play(self.add(new))

    def downloaded(self, text, url, error):
        if error:
            QMessageBox.warning(self, "OmniView", f"Falha ao baixar a lista:\n{error}"); return
        if "#EXT-X-" in text:  # é um stream HLS, não uma lista de canais
            self.play(self.add([(url.rsplit("/", 1)[-1], "", url)])); return
        items = m3u.parse(text, url)
        if items:
            self.add(items); self.statusBar().showMessage(f"{len(items)} itens carregados", 5000)
        else:
            QMessageBox.warning(self, "OmniView", "Nenhum item encontrado na lista.")

    def play(self, row):
        if not 0 <= row < len(self.items): return
        name, _, src = self.items[row]
        self.list.setCurrentRow(row); self.setWindowTitle(f"{name} — OmniView")
        is_photo = "://" not in src and os.path.splitext(src)[1].lower() in IMAGES
        self.controls.setEnabled(True); self.seek.setEnabled(not is_photo)
        if is_photo:
            if self.player: self.player.command("stop")
            self.stack.setCurrentWidget(self.photo)
            if not self.photo.load(src): self.statusBar().showMessage("Não foi possível abrir a imagem", 5000)
        else:
            self.stack.setCurrentWidget(self.video)
            if self.mpv():
                self.player.play(src); self.player.pause = False

    def step(self, n):
        row = self.list.currentRow() + n
        while 0 <= row < self.list.count() and self.list.item(row).isHidden():
            row += n
        self.play(row)

    def pause(self):
        if self.player: self.player.pause = not self.player.pause
    def do_seek(self):
        if self.player and self.player.duration:
            self.player.seek(self.seek.value() / 1000 * self.player.duration, "absolute")
    def tick(self):
        p = self.player
        if p and p.duration and p.time_pos is not None and not self.seek.isSliderDown():
            self.seek.setValue(int(p.time_pos / p.duration * 1000))
    def filter(self, text):
        t = text.lower()
        for i, (name, group, _) in enumerate(self.items):
            self.list.item(i).setHidden(t not in f"{name} {group}".lower())
    def fullscreen(self):
        full = not self.isFullScreen()
        self.side.setVisible(not full)
        self.showFullScreen() if full else self.showNormal()
    def open_files(self):
        files, _ = QFileDialog.getOpenFileNames(self, "Abrir")
        self.load(files)
    def open_url(self):
        url, ok = QInputDialog.getText(self, "Abrir URL", "Endereço (http, rtsp, m3u):")
        if ok and url.strip(): self.load([url.strip()])
    def dragEnterEvent(self, e):
        if e.mimeData().hasUrls(): e.acceptProposedAction()
    def dropEvent(self, e):
        self.load([u.toLocalFile() or u.toString() for u in e.mimeData().urls()])
    def closeEvent(self, e):
        if self.player: self.player.terminate()

if __name__ == "__main__":
    app = QApplication(sys.argv)
    w = Window(); w.show(); w.load(sys.argv[1:])
    sys.exit(app.exec())
