from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QFrame, QVBoxLayout
from Networking.Objects import RouterUnit
from QtGUI.Widgets.CRTScreenLabel import CRTScreenLabel
from QtGUI.Widgets.SwitchChassis import SwitchChassis

class Rack(QFrame):
    """
    Represents a 19 inch switch rack
    """
    drag_started = Signal(object)
    drag_moved = Signal(object)
    drag_released = Signal(object, object)
    config_changed = Signal(object)
    unplug_requested = Signal(object)

    def __init__(self, title: str):
        super().__init__()

        self.rack_layout = QVBoxLayout(self)
        self.setStyleSheet("""
                    QFrame#RackFrame {
                        background-color: rgb(14, 16, 20);
                        border-top: 6px solid rgb(48, 53, 62);
                        border-bottom: 6px solid rgb(22, 25, 30);
                        border-left: 12px solid qlineargradient(
                            x1:0, y1:0, x2:1, y2:0,
                            stop:0   rgb(32, 36, 42),
                            stop:0.7 rgb(56, 62, 72),
                            stop:0.85 rgb(82, 90, 102),
                            stop:1   rgb(20, 22, 26)
                        );
                        border-right: 12px solid qlineargradient(
                            x1:0, y1:0, x2:1, y2:0,
                            stop:0   rgb(20, 22, 26),
                            stop:0.15 rgb(82, 90, 102),
                            stop:0.3 rgb(56, 62, 72),
                            stop:1   rgb(32, 36, 42)
                        );
                        border-radius: 4px;
                    }
                """)

        self.rack_layout.setAlignment(Qt.AlignmentFlag.AlignTop)
        self.setObjectName("RackFrame")

        self.header = CRTScreenLabel(title)
        self.header.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.header.setStyleSheet("""
                    QLabel {
                        background: qradialgradient(
                            cx:0.5, cy:0.5, radius:0.9, fx:0.5, fy:0.5,
                            stop:0   rgb(14, 46, 22),
                            stop:0.7 rgb(7, 26, 12),
                            stop:1   rgb(3, 10, 5)
                        );
                        color: rgb(65, 255, 105);
                        font-family: monospace;
                        font-weight: bold;
                        font-size: 14px;
                        border: 2px solid black;
                        border-radius: 6px;
                        padding: 6px;
                    }
                """)

        self.rack_layout.addWidget(self.header)

    def set_title(self, title: str):
        self.header.setText(title)

    def add_chassis(self, chassis: SwitchChassis):
        """
        Selects a SwitchChassis to add to the rack
        """
        chassis.drag_started.connect(self.drag_started.emit)
        chassis.drag_moved.connect(self.drag_moved.emit)
        chassis.drag_released.connect(self.drag_released.emit)
        chassis.config_changed.connect(self.config_changed.emit)
        chassis.unplug_requested.connect(self.unplug_requested.emit)
        self.rack_layout.addWidget(chassis)

    def populate_rack(self, hosts: list[RouterUnit]):
        """
        Builds a switch chassis for each host and mounts it in this rack
        """
        for host in hosts:
            self.add_chassis(SwitchChassis(host))