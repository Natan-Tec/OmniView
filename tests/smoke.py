import os, sys, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import omniview, m3u
from PyQt6.QtGui import QImage

assert m3u.parse('#EXTINF:-1 group-title="A, B",Canal, 1\nx.ts', "http://h/p/l.m3u") == \
    [("Canal, 1", "A, B", "http://h/p/x.ts")]
app = omniview.QApplication(sys.argv)
w = omniview.Window(); w.show()
img = QImage(20, 20, QImage.Format.Format_RGB32); img.fill(0); img.save("/tmp/t.png")
w.load(["/tmp/t.png"])
assert not w.photo.pix.isNull(), "foto não abriu"
w.load([sys.argv[1]])
end = time.time() + 20
while time.time() < end and not (w.player and (w.player.time_pos or 0) > 0.5):
    app.processEvents(); time.sleep(0.05)
assert w.player and (w.player.time_pos or 0) > 0.5, "vídeo não tocou"
w.close()
print("OK")
