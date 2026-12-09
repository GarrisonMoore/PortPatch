from PySide6.QtCore import QEvent, QPoint, QObject
from PySide6.QtGui import QCursor
from PySide6.QtWidgets import QApplication, QWidget
from Networking.Relay import PatchCable
from QtGUI.Cable.Cable import CableOverlay
from QtGUI.Port.PortWidget import PortWidget
from QtGUI.Threading import AsyncRelayThread

class CableManager(QObject):
    """
    Manages patch cable connections, drag and drop port validation,
    overlay geometry synchronization, and starting/ stopping async relays
    """
    def __init__(self, container: QWidget, relay_thread: AsyncRelayThread):
        super().__init__()
        self.container = container
        self.relay_thread = relay_thread
        self.cables: list[tuple[PortWidget, PortWidget, PatchCable]] = []

        self.cable_overlay = CableOverlay(self.container, self.cables)
        self.container.installEventFilter(self)

    def _widget_has_cable(self, widget: PortWidget) -> bool:
        return any(src is widget or dst is widget for src, dst, _ in self.cables)

    def disconnect_port(self, port_widget: PortWidget):
        """
        Disconnects whichever cable is attached to port_widget.
        """
        for entry in list(self.cables):
            src_widget, dst_widget, cable = entry
            if src_widget is port_widget or dst_widget is port_widget:
                self.cables.remove(entry)
                self.relay_thread.stop_cable(cable)
                cable.source_jack.connected_cable = None
                cable.dest_jack.connected_cable = None
                src_widget.refresh_style()
                dst_widget.refresh_style()
                print(f"\n[Unplugged] {cable.source_jack.jack_id} <-> {cable.dest_jack.jack_id}")
        self.cable_overlay.update()

    def eventFilter(self, watched, event):
        """
        Keeps cable_overlay matched to self.container's full size and stacked on top whenever the container resizes.
        """
        if watched is self.container and event.type() == QEvent.Type.Resize:
            self.cable_overlay.setGeometry(self.container.rect())
            self.cable_overlay.raise_()
        return super().eventFilter(watched, event)

    def on_config_changed(self, port_widget: PortWidget):
        """
        Restarts the relay if a connected port's configuration changed,
        and refreshes the cable overlay.
        """
        cable = port_widget.jack.connected_cable
        if cable is not None:
            self.relay_thread.restart_cable(cable)
            for src_widget, dst_widget, c in self.cables:
                if c is cable:
                    src_widget.refresh_style()
                    dst_widget.refresh_style()
                    break
            self.cable_overlay.update()

    def on_drag_started(self, src_widget: PortWidget):
        """
        Initializes the live drag cable on cable_overlay anchored at src_widget and tracking the cursor.
        """
        if self._widget_has_cable(src_widget):
            return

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
                and src_widget.jack.connected_cable is None
                and not target.jack.interface.is_local
                and target.jack.port
                and not self._widget_has_cable(target)
        ):
            cable = PatchCable(src_widget.jack, target.jack)
            src_widget.jack.connected_cable = cable
            target.jack.connected_cable = cable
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
