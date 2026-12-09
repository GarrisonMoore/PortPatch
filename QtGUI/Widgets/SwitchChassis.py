import math
from PySide6.QtCore import Signal
from PySide6.QtWidgets import QFrame, QGridLayout
from Networking.Objects import RouterUnit
from QtGUI.Widgets.CRTScreenLabel import CRTScreenLabel
from QtGUI.Colors import ACCENT_LAN
from QtGUI.Port.PortWidget import PortWidget
from Utils.Tools import truncate_text

class SwitchChassis(QFrame):

    drag_started = Signal(object)
    drag_moved = Signal(object)
    drag_released = Signal(object, object)
    config_changed = Signal(object)
    unplug_requested = Signal(object)

    def __init__(self, router: RouterUnit):
        super().__init__()

        status = "[UP]" if router.interface.is_up else "[DOWN]"
        iface = router.interface
        mac_addr = iface.mac_addr.upper() if iface.mac_addr else None

        self.setFixedHeight(100)
        self.setObjectName("ChassisBox")
        self.setStyleSheet("""
                    QFrame#ChassisBox {
                        background: qlineargradient(
                            x1:0, y1:0, x2:0, y2:1,
                            stop:0   rgb(58, 64, 74),
                            stop:0.12 rgb(72, 79, 92),
                            stop:0.5  rgb(42, 46, 54),
                            stop:1   rgb(26, 29, 35)
                        );
                        border-top: 1px solid silver;
                        border-left: 2px solid slategray;
                        border-right: 2px solid slategray;
                        border-bottom: 2px solid black;
                        border-radius: 5px;
                    }
                """)

        is_up = router.interface.is_up
        phosphor = "rgb(65, 255, 105)" if is_up else "rgb(217, 119, 6)"
        glow_center = "rgb(14, 46, 22)" if is_up else "rgb(38, 22, 8)"
        glow_mid = "rgb(7, 26, 12)" if is_up else "rgb(22, 13, 5)"

        # 2. Give the box a layout so it holds items inside it
        grid = QGridLayout(self)

        self.label = CRTScreenLabel(
            f"{status}"
            f"{iface.name}\n"
            f"{iface.ip_addr}\n"
            f"{mac_addr}\n"
            f"{truncate_text(iface.mac_vendor)}"
        )
        self.label.setStyleSheet(f"""
                            QLabel {{
                                background: qradialgradient(
                                    cx:0.5, cy:0.5, radius:0.85, fx:0.5, fy:0.5,
                                    stop:0   {glow_center},
                                    stop:0.7 {glow_mid},
                                    stop:1   rgb(3, 10, 5)
                                );
                                color: {phosphor};
                                font-family: monospace;
                                font-weight: bold;
                                font-size: 11px;
                                border: 2px solid black;
                                border-radius: 8px;
                                padding: 5px;
                            }}
                        """)

        self.label.setFixedWidth(150)
        grid.addWidget(self.label, 0, 0, 2, 1)

        columns = math.ceil(len(router.jacks) / 2)

        for idx, jack in enumerate(router.jacks):
            row, col = divmod(idx, columns)
            port_w = PortWidget(router.jacks[idx], ACCENT_LAN)
            port_w.drag_started.connect(self.drag_started.emit)
            port_w.drag_moved.connect(self.drag_moved.emit)
            port_w.drag_released.connect(self.drag_released.emit)
            port_w.config_changed.connect(self.config_changed.emit)
            port_w.unplug_requested.connect(self.unplug_requested.emit)
            grid.addWidget(port_w, row, col + 1)

        grid.setColumnStretch(columns + 1, 1)