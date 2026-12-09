import math
import time

from PySide6.QtWidgets import QWidget, QApplication
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPen, Qt
from PySide6.QtCore import QPoint, QPointF, QEvent, QTimer
from QtGUI.Port.PortWidget import PortWidget
from QtGUI.Colors import ACCENT_WAN, CABLE_OUTLINE, GOLD_PIN
from QtGUI.Cable.RopeSim import RopeSimulation

class CableOverlay(QWidget):
    """
    Creates a transparent overlay that handles cable rendering
    """
    def __init__(self, parent_container: QWidget, cables_ref: list):
        super().__init__(parent_container)
        self.cables = cables_ref
        self.drag_start_widget: PortWidget | None = None
        self.drag_cursor_pos: QPoint | None = None
        self.hover_pos: QPoint | None = None

        self._ropes: dict[int, RopeSimulation] = {}
        self._drag_rope: RopeSimulation | None = None

        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)

        # Listen to mouse movement across the whole window even though this overlay is click-through
        app = QApplication.instance()
        if app is not None:
            app.installEventFilter(self)

        # 60 FPS physics loop (only steps when cables or a live drag exist)
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick_physics)
        self._timer.start(16)

    def eventFilter(self, watched, event):
        """
        Captures global mouse movement to push hanging cables away from the cursor,
        clears hover repulsion when the cursor leaves the window
        """
        if (
                event.type() == QEvent.Type.MouseMove
                and self.isVisible()
                and self.cables
                and self.drag_start_widget is None
        ):
            global_pos = event.globalPosition().toPoint()
            self.hover_pos = self.parentWidget().mapFromGlobal(global_pos)
        elif event.type() == QEvent.Type.Leave:
            self.hover_pos = None
        return super().eventFilter(watched, event)

    def _tick_physics(self):
        """
        Advances rop simulation for all active and dragged cables
        and toggles port activity LED's when packets are detected
        """
        now = time.monotonic()

        if not self.cables and not self.drag_start_widget:
            if self._ropes or self._drag_rope:
                self._ropes.clear()
                self._drag_rope = None
                self.update()
            return

        # Prune simulations for unplugged cables
        active_ids = {id(cable) for _, _, cable in self.cables}
        for stale_id in list(self._ropes.keys()):
            if stale_id not in active_ids:
                del self._ropes[stale_id]

        # Step connected cables
        for src_widget, dst_widget, cable in self.cables:
            p1 = QPointF(src_widget.mapTo(self.parentWidget(), src_widget.rect().center()))
            p2 = QPointF(dst_widget.mapTo(self.parentWidget(), dst_widget.rect().center()))
            cid = id(cable)
            if cid not in self._ropes:
                self._ropes[cid] = RopeSimulation(p1, p2)
            self._ropes[cid].step(p1, p2, self.hover_pos)

            recent_io = (now - cable.last_traffic_time) < 0.88
            blink_on = recent_io and (int(now * 20) % 2 == 0)

            if src_widget.activity_lit != blink_on:
                src_widget.activity_lit = blink_on
                dst_widget.activity_lit = blink_on
                src_widget.update()
                dst_widget.update()

        # Step live drag cable
        if self.drag_start_widget and self.drag_cursor_pos:
            p1 = QPointF(self.drag_start_widget.mapTo(self.parentWidget(), self.drag_start_widget.rect().center()))
            p2 = QPointF(self.parentWidget().mapFromGlobal(self.drag_cursor_pos))
            if self._drag_rope is None:
                self._drag_rope = RopeSimulation(p1, p2)
            self._drag_rope.step(p1, p2, None)
        else:
            self._drag_rope = None

        self.update()

    def _stroke_path(self, painter: QPainter, path: QPainterPath, color: QColor):
        """
        Draws a cable jacket
        """
        painter.setPen(QPen(QColor(CABLE_OUTLINE), 15, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        painter.drawPath(path)
        painter.setPen(QPen(color, 13, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        painter.drawPath(path)

    def _draw_rj45_plug(self, painter: QPainter, tip: QPointF, toward_cable: QPointF, boot_color: QColor):
        """
        Draws an RJ45 plug
        """
        dx = toward_cable.x() - tip.x()
        dy = toward_cable.y() - tip.y()
        angle_deg = math.degrees(math.atan2(dy, dx)) if (dx or dy) else 0.0

        painter.save()
        painter.translate(tip)
        painter.rotate(angle_deg)

        # 1. Clear polycarbonate RJ45 plug head seated into the jack
        painter.setPen(QPen(QColor(CABLE_OUTLINE), 1.5))
        painter.setBrush(QColor(210, 225, 240, 210))
        painter.drawRoundedRect(-6, -8, 16, 16, 2, 2)

        # 2. Gold contact pins inside the clear plug nose
        painter.setPen(QPen(QColor(GOLD_PIN), 1.2))
        for y_off in (-5, -2.5, 0, 2.5, 5):
            painter.drawLine(-5, y_off, 1, y_off)

        # 3. Snagless strain-relief boot matching the cable color
        painter.setPen(QPen(QColor(CABLE_OUTLINE), 1.5))
        painter.setBrush(boot_color)
        painter.drawRoundedRect(8, -9, 13, 18, 3, 3)

        # Ribbed flex grooves on the boot
        painter.setPen(QPen(QColor(CABLE_OUTLINE), 1.2))
        painter.drawLine(13, -7, 13, 7)
        painter.drawLine(17, -7, 17, 7)

        painter.restore()

    def paintEvent(self, event):
        """
        Renders all connected patch cables, the live drag cable, and their RJ45 plugs.
        """
        if not self._ropes and self._drag_rope is None:
            return

        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        for _, _, cable in self.cables:
            rope = self._ropes.get(id(cable))
            if rope is not None:
                color = QColor(ACCENT_WAN)
                self._stroke_path(painter, rope.build_smooth_path(), color)
                self._draw_rj45_plug(painter, rope.nodes[0], rope.nodes[1], color)
                self._draw_rj45_plug(painter, rope.nodes[-1], rope.nodes[-2], color)

        if self._drag_rope is not None:
            drag_color = QColor(ACCENT_WAN)
            self._stroke_path(painter, self._drag_rope.build_smooth_path(), drag_color)
            self._draw_rj45_plug(painter, self._drag_rope.nodes[0], self._drag_rope.nodes[1], drag_color)
            self._draw_rj45_plug(painter, self._drag_rope.nodes[-1], self._drag_rope.nodes[-2], drag_color)
