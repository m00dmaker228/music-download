"""Generate build/icon.png (256px) and build/icon.ico from a simple vector drawing.

Run once from the project root:  python build/make_icon.py
Requires PySide6 (already a dependency).
"""

from __future__ import annotations

import sys
from pathlib import Path

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QGuiApplication, QImage, QLinearGradient, QPainter, QPainterPath, QPen

OUT = Path(__file__).resolve().parent


def draw(size: int) -> QImage:
    img = QImage(size, size, QImage.Format.Format_ARGB32)
    img.fill(Qt.GlobalColor.transparent)
    p = QPainter(img)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    s = size
    # rounded tile
    grad = QLinearGradient(0, 0, s, s)
    grad.setColorAt(0, QColor("#2b5fd9"))
    grad.setColorAt(1, QColor("#7a2bd9"))
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(grad)
    p.drawRoundedRect(QRectF(0, 0, s, s), s * 0.22, s * 0.22)
    # note: stem + head + flag, white
    p.setBrush(QColor("white"))
    pen = QPen(QColor("white"))
    pen.setWidthF(s * 0.075)
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    p.setPen(pen)
    p.drawLine(QPointF(s * 0.62, s * 0.22), QPointF(s * 0.62, s * 0.66))
    p.setPen(Qt.PenStyle.NoPen)
    p.drawEllipse(QRectF(s * 0.33, s * 0.56, s * 0.34, s * 0.24))
    flag = QPainterPath(QPointF(s * 0.62, s * 0.22))
    flag.cubicTo(QPointF(s * 0.80, s * 0.26), QPointF(s * 0.84, s * 0.40), QPointF(s * 0.70, s * 0.50))
    flag.cubicTo(QPointF(s * 0.78, s * 0.40), QPointF(s * 0.74, s * 0.32), QPointF(s * 0.62, s * 0.30))
    flag.closeSubpath()
    p.drawPath(flag)
    # wrench hint: small bar bottom-left
    p.setBrush(QColor(255, 255, 255, 200))
    p.drawRoundedRect(QRectF(s * 0.16, s * 0.80, s * 0.30, s * 0.06), s * 0.03, s * 0.03)
    p.end()
    return img


def main() -> int:
    QGuiApplication(sys.argv)
    png = OUT / "icon.png"
    draw(256).save(str(png))
    ico = OUT / "icon.ico"
    # Qt's ico writer stores the single image; 256px is accepted by Windows/Inno Setup.
    if not draw(256).save(str(ico), "ICO"):
        print("ICO writer unavailable; icon.ico not written", file=sys.stderr)
    for sz in (16, 32, 48, 128):
        draw(sz).save(str(OUT / f"icon_{sz}.png"))
    print("written:", png, ico)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
