from PySide6.QtGui import QColor, QPainter, QLinearGradient
from PySide6.QtWidgets import QFrame
from PySide6.QtCore import Qt, Signal
from Networking.Objects import PortJack
from QtGUI.Colors import ACCENT_WAN, ACCENT_LAN, LED_ACTIVE, LED_ACTIVITY, CABLE_STANDBY
from QtGUI.Port.PortConfigWindow import PortConfigWindow

class PortWidget(QFrame):
    drag_started = Signal(object)
    drag_moved = Signal(object)
    drag_released = Signal(object, object)
    config_changed = Signal(object)
    unplug_requested = Signal(object)

    def __init__(self, jack: PortJack, accent_color: str = ACCENT_LAN):
        super().__init__()
        self.jack = jack
        self.default_accent = accent_color
        self.is_selected = False
        self.dragging = False
        self.is_hovered = False
        self.activity_lit = False
        self.setFixedSize(35, 35)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.refresh_style()

    def __repr__(self) -> str:
        iface = getattr(self.jack, "interface", None)
        iface_label = getattr(iface, "name", None) or getattr(iface, "ip_addr", None) or "unknown"
        port = getattr(self.jack, "port", None)
        jack_id = getattr(self.jack, "jack_id", None)
        port_part = f":{port}" if port else ""
        id_part = f" ({jack_id})" if jack_id else ""
        return f"<PortWidget {iface_label}{port_part}{id_part}>"

    def enterEvent(self, event):
        self.is_hovered = True
        self.update()
        super().enterEvent(event)

    def leaveEvent(self, event):
        self.is_hovered = False
        self.update()
        super().leaveEvent(event)

    def refresh_style(self):
        port_info = f":{self.jack.port}" if self.jack.port else " (unconfigured)"
        self.setToolTip(f"{self.jack.jack_id}{port_info}")
        self.update()

    def _link_led_color(self) -> QColor:
        if self.is_selected:
            return QColor(ACCENT_WAN)
        if self.jack.connected_cable is not None:
            is_enabled = self.jack.connected_cable.source_jack.enabled
            return QColor(LED_ACTIVE if is_enabled else CABLE_STANDBY)
        if self.jack.port and (not self.jack.interface.is_local or self.jack.enabled):
            return QColor(ACCENT_WAN)
        return QColor("#22262e")

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, False)
        w, h = self.width(), self.height()

        # 1. Metallic shielded outer shell
        grad = QLinearGradient(0, 0, 0, h)
        if self.is_hovered:
            grad.setColorAt(0.0, QColor("#cbd5e1"))
            grad.setColorAt(1.0, QColor("#64748b"))
        else:
            grad.setColorAt(0.0, QColor("#94a3b8"))
            grad.setColorAt(0.5, QColor("#475569"))
            grad.setColorAt(1.0, QColor("#1e293b"))
        painter.fillRect(0, 0, w, h, grad)

        # Beveled metallic edge highlights
        painter.setPen(QColor("#e2e8f0" if self.is_hovered else "#cbd5e1"))
        painter.drawLine(0, 0, w - 1, 0)
        painter.drawLine(0, 0, 0, h - 1)
        painter.setPen(QColor("#0f172a"))
        painter.drawLine(0, h - 1, w - 1, h - 1)
        painter.drawLine(w - 1, 0, w - 1, h - 1)

        # 2. Recessed RJ45 black cavity + top latch cutout (lowered for LED clearance)
        painter.fillRect(5, 12, w - 10, h - 16, QColor("#090b0e"))
        painter.fillRect(11, 8, w - 22, 5, QColor("#090b0e"))

        # 3. Gold RJ45 contact pins along bottom of cavity
        painter.setPen(QColor("#d4af37"))
        for x in range(8, w - 8, 2):
            painter.drawLine(x, h - 7, x, h - 5)

        # 4. Top-left Link/Status LED (7x4 with dark bezel)
        painter.fillRect(3, 2, 9, 6, QColor("#090b0e"))
        painter.fillRect(4, 3, 7, 4, self._link_led_color())

        # 5. Top-right Activity LED (7x4 with dark bezel)
        act_color = QColor(LED_ACTIVITY) if self.activity_lit else QColor("#22262e")
        painter.fillRect(w - 12, 2, 9, 6, QColor("#090b0e"))
        painter.fillRect(w - 11, 3, 7, 4, act_color)

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            if (
                self.jack.interface.is_local
                and self.jack.port
                and self.jack.connected_cable is None
            ):
                self.dragging = True
                self.is_selected = True
                self.refresh_style()
                self.drag_started.emit(self)

        elif event.button() == Qt.MouseButton.RightButton:
            dialog = PortConfigWindow(self.jack, parent=self)
            print(f"\n{self.jack.jack_id} config window opened.")
            if dialog.exec():
                self.refresh_style()
                if self.jack.connected_cable is not None:
                    self.config_changed.emit(self)

        elif event.button() == Qt.MouseButton.MiddleButton and self.jack.connected_cable is not None:
            self.unplug_requested.emit(self.jack.connected_cable)
            print(f"{self.jack.jack_id} cable disconnected.")

        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if self.dragging:
            self.drag_moved.emit(event.globalPosition().toPoint())
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton and self.dragging:
            self.dragging = False
            self.is_selected = False
            self.refresh_style()
            self.drag_released.emit(self, event.globalPosition().toPoint())
        super().mouseReleaseEvent(event)