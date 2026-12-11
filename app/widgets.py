"""Custom painted widgets for the launcher."""

from typing import Optional

import math
import random

from PySide6.QtCore import Property, QEasingCurve, QElapsedTimer, QPointF, QPropertyAnimation, QRectF, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QFont, QLinearGradient, QPainter, QPainterPath, QPen, QPixmap, QRadialGradient
from PySide6.QtWidgets import QAbstractButton, QHBoxLayout, QLabel, QSizePolicy, QSlider, QVBoxLayout, QWidget

import theme as T


def _lerp(a: QColor, b: QColor, t: float) -> QColor:
    return QColor(
        round(a.red() + (b.red() - a.red()) * t),
        round(a.green() + (b.green() - a.green()) * t),
        round(a.blue() + (b.blue() - a.blue()) * t),
        round(a.alpha() + (b.alpha() - a.alpha()) * t),
    )


def _arch(r: QRectF) -> QPainterPath:
    """A tall window with a round arch on top."""
    path = QPainterPath()
    radius = r.width() / 2
    path.moveTo(r.left(), r.bottom())
    path.lineTo(r.left(), r.top() + radius)
    path.arcTo(QRectF(r.left(), r.top(), r.width(), r.width()), 180, -180)
    path.lineTo(r.right(), r.bottom())
    path.closeSubpath()
    return path


def paint_bar_windows(p: QPainter, area: QRectF, count: int, strength: float = 1.0, offset: float = 0.0) -> None:
    """Original drawing in the mood of the bar: glowing gothic windows with lead bars.
    Used when there is no artwork, so nothing from the game is needed."""
    p.save()
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    gap = area.width() / (count * 2.2)
    win_w = gap * 1.2
    win_h = area.height() * 0.62
    top = area.top() + area.height() * 0.12
    x = area.left() + gap * 0.5 + offset * gap
    for i in range(count):
        r = QRectF(x, top, win_w, win_h)
        glow = QRadialGradient(r.center(), win_h * 0.75)
        glow.setColorAt(0.0, QColor(255, 62, 142, round(70 * strength)))
        glow.setColorAt(1.0, QColor(255, 62, 142, 0))
        p.fillRect(r.adjusted(-win_w, -win_h * 0.3, win_w, win_h * 0.4), glow)

        fill = QLinearGradient(r.topLeft(), r.bottomLeft())
        fill.setColorAt(0.0, QColor(255, 120, 180, round(170 * strength)))
        fill.setColorAt(0.55, QColor(230, 40, 120, round(120 * strength)))
        fill.setColorAt(1.0, QColor(120, 10, 60, round(70 * strength)))
        path = _arch(r)
        p.fillPath(path, fill)

        bar = QColor(10, 4, 9, 220)
        p.setPen(QPen(bar, max(2.0, win_w * 0.07)))
        p.setClipPath(path)
        for k in (1, 2):
            bx = r.left() + r.width() * k / 3
            p.drawLine(QPointF(bx, r.top()), QPointF(bx, r.bottom()))
        for k in range(1, 5):
            by = r.top() + r.width() * 0.5 + (r.height() - r.width() * 0.5) * k / 5
            p.drawLine(QPointF(r.left(), by), QPointF(r.right(), by))
        p.setClipping(False)
        p.setPen(QPen(bar, max(3.0, win_w * 0.1)))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawPath(path)

        reflection = QRadialGradient(QPointF(r.center().x(), area.bottom() - area.height() * 0.08), win_w * 1.4)
        reflection.setColorAt(0.0, QColor(255, 62, 142, round(45 * strength)))
        reflection.setColorAt(1.0, QColor(255, 62, 142, 0))
        p.fillRect(QRectF(r.left() - win_w, area.bottom() - area.height() * 0.2, win_w * 3, area.height() * 0.2), reflection)
        x += gap * 2.2
    p.restore()


class ToggleSwitch(QAbstractButton):
    """Animated on/off switch."""

    def __init__(self, parent: Optional[QWidget] = None, large: bool = False) -> None:
        super().__init__(parent)
        self.setCheckable(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self._large = large
        self._offset = 0.0
        self._anim = QPropertyAnimation(self, b"offset", self)
        self._anim.setDuration(160)
        self._anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self.toggled.connect(self._animate)
        self.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)

    def sizeHint(self) -> QSize:
        return QSize(56, 30) if self._large else QSize(42, 22)

    def _animate(self, checked: bool) -> None:
        self._anim.stop()
        self._anim.setEndValue(1.0 if checked else 0.0)
        self._anim.start()

    def set_checked_silent(self, checked: bool) -> None:
        if self.isChecked() == checked:
            return
        self.blockSignals(True)
        self.setChecked(checked)
        self.blockSignals(False)
        self._anim.stop()
        self._offset = 1.0 if checked else 0.0
        self.update()

    def get_offset(self) -> float:
        return self._offset

    def set_offset(self, value: float) -> None:
        self._offset = value
        self.update()

    offset = Property(float, get_offset, set_offset)

    def paintEvent(self, _event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = QRectF(self.rect()).adjusted(1, 1, -1, -1)
        radius = r.height() / 2
        track = _lerp(QColor(255, 255, 255, 28), QColor(T.ACCENT), self._offset)
        if not self.isEnabled():
            track.setAlpha(60)
        p.setPen(QPen(QColor(255, 255, 255, round(45 * (1 - self._offset))), 1))
        p.setBrush(track)
        p.drawRoundedRect(r, radius, radius)
        knob = r.height() - 6
        x = r.left() + 3 + (r.width() - knob - 6) * self._offset
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(255, 255, 255) if self.isEnabled() else QColor(150, 130, 140))
        p.drawEllipse(QRectF(x, r.top() + 3, knob, knob))


class NavButton(QAbstractButton):
    """Sidebar entry with an item icon from the game."""

    def __init__(self, text: str, icon_name: str = "", parent: Optional[QWidget] = None, icon_path: str = "") -> None:
        super().__init__(parent)
        self.setText(text)
        self.setCheckable(True)
        self.setAutoExclusive(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        pm = QPixmap(icon_path or T.asset(f"{icon_name}.png"))
        self._icon = pm.scaled(64, 64, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation) if not pm.isNull() else pm
        self._hover = False
        self.setFixedHeight(48)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)

    def enterEvent(self, event) -> None:
        self._hover = True
        self.update()
        super().enterEvent(event)

    def leaveEvent(self, event) -> None:
        self._hover = False
        self.update()
        super().leaveEvent(event)

    def paintEvent(self, _event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        r = self.rect()
        if self.isChecked():
            grad = QLinearGradient(0, 0, r.width(), 0)
            grad.setColorAt(0, QColor(255, 62, 142, 60))
            grad.setColorAt(1, QColor(255, 62, 142, 0))
            p.fillRect(r, grad)
            p.fillRect(0, 8, 3, r.height() - 16, QColor(T.ACCENT))
        elif self._hover:
            p.fillRect(r, QColor(255, 255, 255, 10))

        if not self._icon.isNull():
            p.setOpacity(1.0 if (self.isChecked() or self._hover) else 0.6)
            p.drawPixmap(QRectF(22, (r.height() - 28) / 2, 28, 28), self._icon, QRectF(self._icon.rect()))
            p.setOpacity(1.0)

        p.setFont(T.font(T.FONT_LABEL, 10.5, QFont.Weight.Medium, 1.8))
        p.setPen(QColor(T.TEXT) if self.isChecked() else QColor(T.TEXT_DIM if self._hover else T.TEXT_MUTED))
        text_x = 64 if not self._icon.isNull() else 24
        p.drawText(r.adjusted(text_x, 0, -8, 0), Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, self.text().upper())


class ArtCard(QAbstractButton):
    """Room card framed like the game's rose-bordered trick cards."""

    def __init__(self, title: str, subtitle: str, image_name: str, badge: str = "", parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self._title = title
        self._subtitle = subtitle
        self._badge = badge
        self._pix = QPixmap(T.asset(image_name))
        self._hover = 0.0
        self._anim = QPropertyAnimation(self, b"hover", self)
        self._anim.setDuration(180)
        self._anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setMinimumSize(200, 132)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        self.setToolTip(subtitle)

    def get_hover(self) -> float:
        return self._hover

    def set_hover(self, v: float) -> None:
        self._hover = v
        self.update()

    hover = Property(float, get_hover, set_hover)

    def _run(self, end: float) -> None:
        self._anim.stop()
        self._anim.setEndValue(end)
        self._anim.start()

    def enterEvent(self, event) -> None:
        self._run(1.0)
        super().enterEvent(event)

    def leaveEvent(self, event) -> None:
        self._run(0.0)
        super().leaveEvent(event)

    def sizeHint(self) -> QSize:
        return QSize(260, 150)

    def paintEvent(self, _event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        r = QRectF(self.rect()).adjusted(1, 1, -1, -1)
        path = QPainterPath()
        path.addRoundedRect(r, 9, 9)
        p.setClipPath(path)

        if not self._pix.isNull():
            pw, ph = self._pix.width(), self._pix.height()
            s = max(r.width() / pw, r.height() / ph) * (1.0 + 0.045 * self._hover)
            w, h = pw * s, ph * s
            p.drawPixmap(QRectF(r.center().x() - w / 2, r.center().y() - h / 2, w, h), self._pix, QRectF(self._pix.rect()))
        else:
            fallback = QLinearGradient(r.topLeft(), r.bottomRight())
            fallback.setColorAt(0.0, QColor(46, 12, 28))
            fallback.setColorAt(1.0, QColor(14, 6, 11))
            p.fillRect(r, fallback)
            seed = sum(map(ord, self._title))
            paint_bar_windows(p, r.adjusted(0, -r.height() * 0.05, 0, 0), 2 + seed % 2, 0.85 + 0.25 * self._hover, offset=(seed % 5) / 5)

        shade = QLinearGradient(0, r.top(), 0, r.bottom())
        shade.setColorAt(0.0, QColor(8, 3, 7, 20))
        shade.setColorAt(0.5, QColor(8, 3, 7, 100))
        shade.setColorAt(1.0, QColor(8, 3, 7, 238))
        p.fillRect(r, shade)
        if self.isDown():
            p.fillRect(r, QColor(255, 62, 142, 40))
        p.setClipping(False)

        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(_lerp(QColor(T.ROSE_FRAME), QColor(T.ACCENT), self._hover), 1.4))
        p.drawRoundedRect(r, 9, 9)
        p.setPen(QPen(QColor(227, 185, 110, round(40 + 70 * self._hover)), 1))
        p.drawRoundedRect(r.adjusted(4, 4, -4, -4), 6, 6)

        pad = 16
        p.setPen(QColor(T.TEXT))
        p.setFont(T.font(T.FONT_HEADING, 15))
        p.drawText(QRectF(r.left() + pad, r.bottom() - 58, r.width() - pad * 2, 26), Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, self._title)
        p.setPen(QColor(T.TEXT_DIM))
        p.setFont(T.font(T.FONT_BODY, 8.6))
        sub_rect = QRectF(r.left() + pad, r.bottom() - 33, r.width() - pad * 2, 20)
        sub = p.fontMetrics().elidedText(self._subtitle, Qt.TextElideMode.ElideRight, int(sub_rect.width()))
        p.drawText(sub_rect, Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, sub)

        if self._badge:
            p.setFont(T.font(T.FONT_LABEL, 8.5, QFont.Weight.Medium, 0.6))
            bw = p.fontMetrics().horizontalAdvance(self._badge) + 14
            badge = QRectF(r.right() - bw - 12, r.top() + 12, bw, 20)
            p.setPen(QPen(QColor(255, 255, 255, 70), 1))
            p.setBrush(QColor(0, 0, 0, 160))
            p.drawRoundedRect(badge, 4, 4)
            p.setPen(QColor(T.TEXT))
            p.drawText(badge, Qt.AlignmentFlag.AlignCenter, self._badge)


class StatusDot(QWidget):
    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self._color = QColor(T.TEXT_MUTED)
        self.setFixedSize(12, 12)

    def set_color(self, color: str) -> None:
        self._color = QColor(color)
        self.update()

    def paintEvent(self, _event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        glow = QColor(self._color)
        glow.setAlpha(70)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(glow)
        p.drawEllipse(QRectF(0, 0, 12, 12))
        p.setBrush(self._color)
        p.drawEllipse(QRectF(3, 3, 6, 6))


class Backdrop(QWidget):
    """Cover-scaled artbook still behind the pages, crossfading between pages."""

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self._current = QPixmap()
        self._previous = QPixmap()
        self._fade = 1.0
        self._anim = QPropertyAnimation(self, b"fade", self)
        self._anim.setDuration(420)
        self._anim.setEasingCurve(QEasingCurve.Type.InOutQuad)
        self._cache: dict[str, QPixmap] = {}
        self._scene: Optional[QPixmap] = None
        rng = random.Random(7)
        # Soft neon specks drifting up, like dust in the bar's light.
        self._specks = [
            [rng.random(), rng.random(), rng.uniform(2.0, 7.0), rng.uniform(0.006, 0.02), rng.random() * math.tau]
            for _ in range(26)
        ]
        self._clock = QElapsedTimer()
        self._clock.start()
        self._tick = QTimer(self)
        self._tick.timeout.connect(self._advance)

    def _advance(self) -> None:
        dt = min(self._clock.restart() / 1000.0, 0.1)
        for speck in self._specks:
            speck[1] -= speck[3] * dt
            speck[4] += dt * 0.8
            if speck[1] < -0.05:
                speck[1] = 1.05
        self.update()

    def resizeEvent(self, event) -> None:
        self._scene = None
        super().resizeEvent(event)

    def _render_scene(self) -> QPixmap:
        pm = QPixmap(self.size())
        pm.fill(QColor(T.BG_0))
        p = QPainter(pm)
        r = QRectF(pm.rect())
        base = QLinearGradient(0, 0, 0, r.height())
        base.setColorAt(0.0, QColor(16, 6, 12))
        base.setColorAt(1.0, QColor(26, 8, 18))
        p.fillRect(r, base)
        paint_bar_windows(p, QRectF(r.width() * 0.42, 0, r.width() * 0.58, r.height()), 3, 0.55)
        floor = QLinearGradient(0, r.height() * 0.78, 0, r.height())
        floor.setColorAt(0.0, QColor(10, 4, 9, 0))
        floor.setColorAt(1.0, QColor(10, 4, 9, 230))
        p.fillRect(r, floor)
        p.end()
        return pm

    def get_fade(self) -> float:
        return self._fade

    def set_fade(self, v: float) -> None:
        self._fade = v
        self.update()

    fade = Property(float, get_fade, set_fade)

    def set_image(self, name: str) -> None:
        pix = self._cache.get(name)
        if pix is None:
            pix = QPixmap(T.asset(name))
            self._cache[name] = pix
        if not self._current.isNull() and pix.cacheKey() == self._current.cacheKey():
            return
        self._previous = self._current
        self._current = pix
        self._anim.stop()
        self._anim.setStartValue(0.0)
        self._anim.setEndValue(1.0)
        self._anim.start()

    def _draw_cover(self, p: QPainter, pix: QPixmap) -> None:
        if pix.isNull():
            return
        r = QRectF(self.rect())
        s = max(r.width() / pix.width(), r.height() / pix.height())
        w, h = pix.width() * s, pix.height() * s
        p.drawPixmap(QRectF(r.right() - w, r.center().y() - h / 2, w, h), pix, QRectF(pix.rect()))

    def paintEvent(self, _event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        r = self.rect()
        p.fillRect(r, QColor(T.BG_0))
        if self._current.isNull():
            if not self._tick.isActive():
                self._tick.start(40)
            if self._scene is None or self._scene.size() != self.size():
                self._scene = self._render_scene()
            p.drawPixmap(0, 0, self._scene)
            p.setRenderHint(QPainter.RenderHint.Antialiasing)
            p.setPen(Qt.PenStyle.NoPen)
            for x, y, radius, _speed, phase in self._specks:
                alpha = 30 + 40 * (0.5 + 0.5 * math.sin(phase))
                c = QPointF(r.width() * (0.35 + 0.65 * x), r.height() * y)
                speck = QRadialGradient(c, radius * 3)
                speck.setColorAt(0.0, QColor(255, 120, 180, round(alpha)))
                speck.setColorAt(1.0, QColor(255, 62, 142, 0))
                p.setBrush(speck)
                p.drawEllipse(c, radius * 3, radius * 3)
            veil = QLinearGradient(0, 0, r.width(), 0)
            veil.setColorAt(0.0, QColor(10, 5, 9, 220))
            veil.setColorAt(0.55, QColor(10, 5, 9, 150))
            veil.setColorAt(1.0, QColor(10, 5, 9, 95))
            p.fillRect(r, veil)
            return
        if self._tick.isActive():
            self._tick.stop()
        if self._fade < 1.0:
            self._draw_cover(p, self._previous)
        p.setOpacity(self._fade)
        self._draw_cover(p, self._current)
        p.setOpacity(1.0)
        veil = QLinearGradient(0, 0, r.width(), 0)
        veil.setColorAt(0.0, QColor(10, 5, 9, 200))
        veil.setColorAt(0.6, QColor(10, 5, 9, 150))
        veil.setColorAt(1.0, QColor(10, 5, 9, 60))
        p.fillRect(r, veil)


class ParamSlider(QWidget):
    """Labelled slider with a live value readout."""

    value_changed = Signal(str, float)

    def __init__(self, key: str, label: str, lo: float, hi: float, value: float, decimals: int = 0, suffix: str = "", parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.key = key
        self._scale = 10 ** decimals
        self._decimals = decimals
        self._suffix = suffix
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(4)
        top = QHBoxLayout()
        top.addWidget(T.make_label(label, "Body"))
        top.addStretch(1)
        self._value_lbl = T.make_label("", "ParamValue")
        top.addWidget(self._value_lbl)
        lay.addLayout(top)
        self.slider = QSlider(Qt.Orientation.Horizontal)
        self.slider.setRange(round(lo * self._scale), round(hi * self._scale))
        self.slider.setCursor(Qt.CursorShape.PointingHandCursor)
        lay.addWidget(self.slider)
        self.slider.valueChanged.connect(self._on_changed)
        self.set_value_silent(value)

    def value(self) -> float:
        return self.slider.value() / self._scale

    def _render(self) -> None:
        self._value_lbl.setText(f"{self.value():.{self._decimals}f}{self._suffix}")

    def _on_changed(self, _v: int) -> None:
        self._render()
        self.value_changed.emit(self.key, self.value())

    def set_value_silent(self, value: float) -> None:
        if self.slider.isSliderDown():
            return
        self.slider.blockSignals(True)
        self.slider.setValue(round(value * self._scale))
        self.slider.blockSignals(False)
        self._render()


class ElidedLabel(QLabel):
    """Single-line label that shortens long text with an ellipsis instead of widening the page."""

    def __init__(self, text: str = "", parent: Optional[QWidget] = None) -> None:
        super().__init__(text, parent)
        self._full = text
        self.setToolTip(text)
        self.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        self.setMinimumWidth(40)

    def paintEvent(self, _event) -> None:
        p = QPainter(self)
        p.setFont(self.font())
        p.setPen(self.palette().color(self.foregroundRole()))
        text = self.fontMetrics().elidedText(self._full, Qt.TextElideMode.ElideMiddle, self.width())
        p.drawText(self.rect(), int(Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft), text)
