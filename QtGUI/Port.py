from PySide6.QtGui import QColor, QPainter, QLinearGradient
from PySide6.QtWidgets import QFrame, QDialog, QLineEdit, QLabel, QCheckBox, QComboBox, QFormLayout, QListWidget, QPushButton
from PySide6.QtCore import Qt, Signal
from Networking.Objects import PortJack

ACCENT_WAN = "#d97706"  # Amber / orange WAN stripe
ACCENT_LAN = "#f3f4f6"  # Crisp off-white LAN stripe
LED_ACTIVE = "#00ff00"  # Bright green traffic LED
LED_ACTIVITY = "#fbbf24"  # Amber packet-activity LED
CABLE_STANDBY = "#38bdf8"  # Cyan connected-but-disabled wire

class PortWidget(QFrame):
    drag_started = Signal(object)
    drag_moved = Signal(object)
    drag_released = Signal(object, object)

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
            return QColor(LED_ACTIVE if self.jack.enabled else CABLE_STANDBY)
        if self.jack.interface.is_local and self.jack.enabled:
            return QColor(LED_ACTIVE)
        if not self.jack.interface.is_local and self.jack.port:
            return QColor("#a855f7")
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
                    self.window().cable_overlay.update()

        elif event.button() == Qt.MouseButton.MiddleButton and self.jack.connected_cable is not None:
            self.window().disconnect_cable(self.jack.connected_cable)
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

class PortConfigWindow(QDialog):
    def __init__(self, jack: PortJack, parent=None):
        super().__init__()

        self.jack = jack
        is_local = self.jack.interface.is_local

        self.setWindowTitle("Port Configuration")
        layout = QFormLayout(self)

        if is_local:
            # Enable / Disable Checkbox
            self.enabled_cb = QCheckBox("Enable / Disable Rule")
            self.enabled_cb.setChecked(self.jack.enabled)
            layout.addRow(self.enabled_cb)

            # Allow / Deny Selection
            self.allow_deny_box = QComboBox()
            self.allow_deny_box.addItems(["Allow", "Deny"])
            self.allow_deny_box.setCurrentText(self.jack.allow_deny)
            layout.addRow(self.allow_deny_box)
        else:
            # if portjack is on a remote interface only allow configuring port, default target ip to the interface IP
            self.target_ip = QLabel(f"{jack.interface.ip_addr}")
            layout.addRow("Target: ", self.target_ip)

        # Port Selection
        self.port_entry = QLineEdit()
        self.port_entry.setText(str(jack.port))
        layout.addRow("Listen Port:" if is_local else "Port:", self.port_entry)

        if is_local:
            # Whitelist Entries
            self.whitelist_entry = QLineEdit()
            self.whitelist_entry.setPlaceholderText("IP/CIDR + Enter")
            self.whitelist_entry.returnPressed.connect(self.add_whitelist_entry)
            layout.addRow("Sources:", self.whitelist_entry)

            self.whitelist = QListWidget()
            self.whitelist.addItems(jack.target_ips)
            self.whitelist.itemDoubleClicked.connect(self.remove_whitelist_entry)
            layout.addRow(self.whitelist)

        save_btn = QPushButton("Save")
        save_btn.setAutoDefault(False)
        save_btn.setDefault(False)
        save_btn.clicked.connect(self.save_config)
        layout.addRow(save_btn)

    def add_whitelist_entry(self):
        """
        Adds a whitelist entry to the list widget.

        TODO: Implement validation and error handling. Should check the entered format and ensure it's a valid IP/CIDR.
        """
        entry = self.whitelist_entry.text()
        if entry:
            existing = [self.whitelist.item(i).text() for i in range(self.whitelist.count())]
            if entry not in existing:
                self.whitelist.addItem(entry)
                print(f"'{entry}' whitelist entry added on {self.jack.jack_id}.")
            self.whitelist_entry.clear()

    def remove_whitelist_entry(self, item):
        """
        Removes a whitelist entry from the list widget.
        """
        self.whitelist.takeItem(self.whitelist.row(item))
        print(f"'{item.text()}' whitelist entry removed from {self.jack.jack_id}.")

    def save_config(self):
        """
        Saves the current configuration to the Jack instance.
        """
        onoff_str = "ENABLED" if self.jack.enabled else "DISABLED"

        if self.jack.interface.is_local:
            self.add_whitelist_entry()
            self.jack.enabled = self.enabled_cb.isChecked()
            self.jack.port = self.port_entry.text().strip()
            self.jack.allow_deny = self.allow_deny_box.currentText()
            self.jack.target_ips = [self.whitelist.item(i).text() for i in range(self.whitelist.count())]


            print(f"{self.jack.jack_id} config saved:\n"
                f"[{onoff_str}]\n"
                f"[Port: {self.jack.port}]")
            if not self.jack.target_ips:
                empty_list_str = "None"
                print(f"[{self.jack.allow_deny}: {empty_list_str}]\n")
            else:
                print(f"[{self.jack.allow_deny}: {self.jack.target_ips}]\n")

        else:
            self.jack.port = self.port_entry.text().strip()
            print(f"{self.jack.jack_id} config saved:\n"
                  f"[Port: {self.jack.port}]\n")
        self.accept()

        print(f"{self.jack.jack_id} config saved.")