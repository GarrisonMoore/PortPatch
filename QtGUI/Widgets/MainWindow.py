import ipaddress
import sys
from ipaddress import ip_address

from PySide6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QHBoxLayout,
    QLabel, QScrollArea
)
from PySide6.QtCore import Qt, QTimer
from QtGUI.Cable.CableManager import CableManager
from QtGUI.Threading import AsyncRelayThread, ScanWorker
from Networking.Backend import RouterUnit, NetworkBackend, NetworkInterface
from QtGUI.Widgets.Rack import Rack

# change if u want more ports, i chose 24 to simulate a real 24 port switch
ports_per_unit = 24

# Subclass QMainWindow to customize your application's main window
class MainWindow(QMainWindow):
    """
    The main window of the application
    """
    def __init__(self):
        super().__init__()

        self.backend = NetworkBackend()
        self.routers = [
            RouterUnit(iface, ports_per_unit)
            for iface in self.backend.get_all_interfaces()
        ]

        self.setWindowTitle("PortPatch")

        self.relay_thread = AsyncRelayThread()
        self.relay_thread.start()

        # main outer layout
        self.container = QWidget()
        self.main_layout = QHBoxLayout(self.container)

        # PatchBay
        self.patch_bay = CableManager(self.container, self.relay_thread)

        # Local Rack
        self.local_rack = Rack("Local Hosts")
        self.main_layout.addWidget(self.local_rack)

        # Discovered Rack
        self.remote_rack = Rack("Discovered Hosts")
        self.main_layout.addWidget(self.remote_rack)

        for rack in (self.local_rack, self.remote_rack):
            rack.drag_started.connect(self.patch_bay.on_drag_started)
            rack.drag_moved.connect(self.patch_bay.on_drag_moved)
            rack.drag_released.connect(self.patch_bay.on_drag_released)
            rack.config_changed.connect(self.patch_bay.on_config_changed)
            rack.unplug_requested.connect(self.patch_bay.disconnect_port)

        # Scroll bar
        scroll_area = QScrollArea()
        scroll_area.setWidget(self.container)
        scroll_area.setWidgetResizable(True)
        self.setCentralWidget(scroll_area)

    def fit_window_to_content(self):
        """
        Resizes the window to fit the content on screen
        """
        self.main_layout.activate()
        self.container.adjustSize()
        hint = self.container.sizeHint()

        # pad for borders / scroll area
        target_w = hint.width() + 45
        target_h = hint.height() + 45

        screen = self.screen() or QApplication.primaryScreen()
        if screen is not None:
            avail = screen.availableGeometry()
            target_w = min(target_w, int(avail.width() * 0.9))
            target_h = min(target_h, int(avail.height() * 0.6))

        self.resize(target_w, target_h)

    def create_discovery_rack(self):
        """
        Gets the default route and starts ScanWorker to populate the discovery rack
        """
        default_routes = self.backend.get_default_interface()
        if not default_routes:
            return

        iface = default_routes[0]
        mask = getattr(iface, "netmask", "255.255.255.0") or "255.255.255.0"
        subnet = ipaddress.IPv4Network(f"{iface.ip_addr}/{mask}", strict=False)


        self.remote_rack.set_title(f"(Scanning {subnet}...)")
        self.scan_worker = ScanWorker(self.backend, default_routes[0])
        self.scan_worker.finished.connect(self.on_scan_finished)
        self.scan_worker.start()

    def on_scan_finished(self, discovered_ifaces: list[NetworkInterface]):
        self.remote_rack.set_title(f"Discovered Hosts ({len(discovered_ifaces)})")
        remote_routers = [
            RouterUnit(iface, ports_per_unit)
            for iface in discovered_ifaces
        ]
        self.remote_rack.populate_rack(remote_routers)

        QTimer.singleShot(0, self.fit_window_to_content)
        self.patch_bay.cable_overlay.raise_()

def main():
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    app.styleHints().setColorScheme(Qt.ColorScheme.Dark)
    app.setStyleSheet("""
        QMainWindow, QWidget {
            background-color: #1e1e1e;
            color: #f3f4f6;
        }
        QLabel {
            background-color: transparent;
            color: #f3f4f6;
        }
    """)
    window = MainWindow()
    window.local_rack.populate_rack(window.routers)
    window.create_discovery_rack()
    window.fit_window_to_content()

    status_bar = window.statusBar()
    status_bar.setStyleSheet("""
            QStatusBar {
                background-color: darkslategrey;
                color: white;
                border-top: 1px solid dimgrey;
                padding: 3px;
            }
            QStatusBar::item {
                border: none;
            }
        """)

    status_label = QLabel(
        "Right-click a port to configure | Drag from a local port to a remote port | Middle-click to unplug"
    )
    status_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
    status_bar.addWidget(status_label, 1)

    # windows are hidden by default
    window.show()
    window.fit_window_to_content()

    app.exec()
    window.relay_thread.loop.call_soon_threadsafe(window.relay_thread.loop.stop)
    window.relay_thread.wait()
