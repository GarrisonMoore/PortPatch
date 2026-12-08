import sys
from PySide6.QtGui import QCursor
from PySide6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QHBoxLayout,
    QLabel, QScrollArea
)
from PySide6.QtCore import Qt, QPoint, QEvent, QTimer
from QtGUI.Cable import CableOverlay
from QtGUI.Port.PortConfigWindow import PortWidget
from QtGUI.Threading import AsyncRelayThread, ScanWorker
from Networking.Backend import RouterUnit, NetworkBackend, NetworkInterface
from Networking.Relay import PatchCable
from QtGUI.Widgets.Rack import Rack

ports_per_unit = 24

# Subclass QMainWindow to customize your application's main window
class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()

        self.backend = NetworkBackend()
        self.routers = [
            RouterUnit(iface, ports_per_unit)
            for iface in self.backend.get_all_interfaces()
        ]

        self.setWindowTitle("PortPatch")

        self.cables: list[tuple[PortWidget, PortWidget, PatchCable]] = []

        self.relay_thread = AsyncRelayThread()
        self.relay_thread.start()

        # main outer layout
        self.container = QWidget()
        self.main_layout = QHBoxLayout(self.container)

        # Local Rack
        self.local_rack = Rack("Local NICs")
        self.main_layout.addWidget(self.local_rack)

        # Discovered Rack
        self.remote_rack = Rack("Discovered Hosts")
        self.main_layout.addWidget(self.remote_rack)

        for rack in (self.local_rack, self.remote_rack):
            rack.drag_started.connect(self.on_drag_started)
            rack.drag_moved.connect(self.on_drag_moved)
            rack.drag_released.connect(self.on_drag_released)

        # Scroll bar
        scroll_area = QScrollArea()
        scroll_area.setWidget(self.container)
        scroll_area.setWidgetResizable(True)
        self.setCentralWidget(scroll_area)

        # Transparent overlay sits across the entire scrollable rack container
        self.cable_overlay = CableOverlay(self.container, self.cables)
        self.container.installEventFilter(self)

    def fit_window_to_content(self):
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
            target_h = min(target_h, int(avail.height() * 0.9))

        self.resize(target_w, target_h)

    def eventFilter(self, watched, event):
        """
        Keeps cable_overlay matched to self.container's full size and stacked on top whenever the container resizes.
        """
        if watched is self.container and event.type() == QEvent.Type.Resize:
            self.cable_overlay.setGeometry(self.container.rect())
            self.cable_overlay.raise_()
        return super().eventFilter(watched, event)

    def on_drag_started(self, src_widget: PortWidget):
        """
        Initializes the live drag cable on cable_overlay anchored at src_widget and tracking the cursor.
        """
        self.cable_overlay.setGeometry(self.container.rect())
        self.cable_overlay.drag_start_widget = src_widget
        self.cable_overlay.drag_cursor_pos = QCursor.pos()
        self.cable_overlay.raise_()
        target = QApplication.widgetAt(QCursor.pos())
        print(f"\n[Drag Started] Over widget: {target}")

    def on_drag_moved(self, global_pos: QPoint):
        """
        Match cable position to mouse position on movement
        """
        self.cable_overlay.drag_cursor_pos = global_pos

    def on_drag_released(self, src_widget: PortWidget, global_pos: QPoint):
        """
        Defines behavior when releasing a drag
        """

        # clear drag state
        self.cable_overlay.drag_start_widget = None
        self.cable_overlay.drag_cursor_pos = None

        # check what widget the drag was released over
        target = QApplication.widgetAt(global_pos)
        print(f"[Drag Released] Over widget: {target}")

        if (
                isinstance(target, PortWidget)
                and not target.jack.interface.is_local
                and target.jack.port
                and target.jack.connected_cable is None
        ):
            cable = PatchCable(src_widget.jack, target.jack)
            self.cables.append((src_widget, target, cable))
            self.relay_thread.start_cable(cable)

            src_widget.refresh_style()
            target.refresh_style()
            print(
                f"\n[Wired] {src_widget.jack.interface.ip_addr}:{src_widget.jack.port} "
                f"-> {target.jack.interface.ip_addr}:{target.jack.port}"
            )

        elif not isinstance(target, PortWidget):
            print("\n[Cable Dropped] Missed port — drag onto a port square on a Discovered LAN Host.")
        elif target.jack.interface.is_local:
            print(f"\n[Connection Rejected] {target.jack.jack_id} is local — connect to a Discovered LAN Host port.")
        elif not target.jack.port:
            print(
                f"\n[Connection Rejected] {target.jack.jack_id} has no target port — right-click it to set a port first.")
        elif target.jack.connected_cable is not None:
            print(f"\n[Connection Rejected] {target.jack.jack_id} already has a cable connected.")

        self.cable_overlay.update()

    def disconnect_cable(self, cable: PatchCable):
        """
        Disconnects a cable from a connected source and dest jack
        """
        self.relay_thread.stop_cable(cable)

        # Find the matching (src_widget, dst_widget, cable) tuple, remove it, and refresh both ports
        for entry in list(self.cables):
            src_widget, dst_widget, c = entry
            if c is cable:
                self.cables.remove(entry)
                cable.source_jack.connected_cable = None
                cable.dest_jack.connected_cable = None
                src_widget.refresh_style()
                dst_widget.refresh_style()
                break

        self.cable_overlay.update()
        print(f"\n[Unplugged] {cable.source_jack.jack_id} <-> {cable.dest_jack.jack_id}")

    def create_discovery_rack(self):
        """
        Gets the default route and starts ScanWorker to populate the discovery rack
        """
        default_routes = self.backend.get_default_interface()
        if not default_routes:
            return

        self.remote_rack.set_title("Discovered LAN Hosts (Scanning...)")
        self.scan_worker = ScanWorker(self.backend, default_routes[0])
        self.scan_worker.finished.connect(self.on_scan_finished)
        self.scan_worker.start()

    def on_scan_finished(self, discovered_ifaces: list[NetworkInterface]):
        self.remote_rack.set_title(f"Discovered LAN Hosts ({len(discovered_ifaces)})")
        remote_routers = [
            RouterUnit(iface, ports_per_unit)
            for iface in discovered_ifaces
        ]
        self.remote_rack.populate_rack(remote_routers)

        QTimer.singleShot(0, self.fit_window_to_content)
        self.cable_overlay.raise_()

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

    app.exec()
    window.relay_thread.loop.call_soon_threadsafe(window.relay_thread.loop.stop)
    window.relay_thread.wait()
