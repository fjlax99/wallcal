"""WallCal screen app: `python -m wallcal.app` (options: --demo, --windowed WxH, --screenshot FILE)."""
import argparse
import logging
import os
import signal
import sys
from pathlib import Path

if sys.platform.startswith("linux"):
    os.environ.setdefault("QT_QPA_PLATFORM", "wayland;xcb")
# Skip client-side window decorations on Wayland (we're fullscreen anyway)
os.environ.setdefault("QT_WAYLAND_DISABLE_WINDOWDECORATION", "1")

from PySide6.QtCore import Q_ARG, QMetaObject, QTimer, Qt, QUrl  # noqa: E402
from PySide6.QtGui import QFont, QFontDatabase, QGuiApplication  # noqa: E402
from PySide6.QtQml import QQmlApplicationEngine  # noqa: E402

from . import paths  # noqa: E402
from .backend import Backend  # noqa: E402

QML_DIR = Path(__file__).resolve().parent / "qml"
PREFERRED_FONTS = ["Nunito", "Inter", "Noto Sans", "DejaVu Sans"]


def pick_font():
    families = set(QFontDatabase.families())
    for f in PREFERRED_FONTS:
        if f in families:
            return f
    return QGuiApplication.font().family()


def main():
    ap = argparse.ArgumentParser(description="WallCal wall calendar screen")
    ap.add_argument("--demo", action="store_true", help="show sample data")
    ap.add_argument("--windowed", metavar="WxH", help="run in a window instead of fullscreen")
    ap.add_argument("--screenshot", metavar="FILE", help="save a screenshot after a few seconds and quit")
    args = ap.parse_args()

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    paths.ensure_dirs()

    app = QGuiApplication(sys.argv)
    app.setApplicationName("WallCal")
    app.setOverrideCursor(Qt.BlankCursor)  # no mouse pointer on the wall
    signal.signal(signal.SIGTERM, lambda *_: app.quit())
    signal.signal(signal.SIGINT, lambda *_: app.quit())
    # Let Python see signals while Qt's loop runs
    tick = QTimer()
    tick.start(500)
    tick.timeout.connect(lambda: None)

    family = pick_font()
    app.setFont(QFont(family))
    backend = Backend(family, demo=args.demo)
    engine = QQmlApplicationEngine()
    engine.quit.connect(app.quit)
    engine.rootContext().setContextProperty("backend", backend)
    w, h = 1080, 1920
    fullscreen = not args.windowed and not args.screenshot
    if args.windowed:
        w, h = (int(x) for x in args.windowed.lower().split("x"))
    engine.rootContext().setContextProperty("startFullScreen", fullscreen)
    engine.rootContext().setContextProperty("startWidth", w)
    engine.rootContext().setContextProperty("startHeight", h)
    engine.load(QUrl.fromLocalFile(str(QML_DIR / "Main.qml")))
    if not engine.rootObjects():
        logging.error("Failed to load the screen layout (QML)")
        return 1
    window = engine.rootObjects()[0]

    def reshow():
        if fullscreen:
            window.showNormal()
            window.showFullScreen()
    backend.reshowWindow.connect(reshow)

    if args.screenshot:
        def grab():
            QMetaObject.invokeMethod(window, "saveScreenshot", Q_ARG("QVariant", args.screenshot))
        QTimer.singleShot(4000, grab)

    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
