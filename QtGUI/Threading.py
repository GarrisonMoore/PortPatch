"""
Isolates the GUI from the network backend using separate threads
"""

import asyncio
from PySide6.QtCore import QThread, Signal
from Networking.Backend import NetworkBackend
from Networking.Objects import NetworkInterface
from Networking.Relay import PatchCable

class ScanWorker(QThread):
    """
    Worker QThread for scanning the network asynchronously
    """
    finished = Signal(list)

    def __init__(self, backend: NetworkBackend, default_route: NetworkInterface):
        super().__init__()
        self.backend = backend
        self.default_route = default_route

    def run(self):
        """
        Run scan_subnet on its own QThread
        """
        discovered_ifaces = self.backend.scan_subnet(self.default_route)
        # emit the list using thread safe QT signal
        self.finished.emit(discovered_ifaces)

class AsyncRelayThread(QThread):
    """
    Worker thread for managing asynchronous relay / cable operations
    """
    def __init__(self):
        super().__init__()
        self.loop = asyncio.new_event_loop()

    def run(self):
        """
        Starts the asyncio event loop on a QThread
        """
        asyncio.set_event_loop(self.loop)
        self.loop.run_forever()

    def start_cable(self, cable: PatchCable):
        """
        Safely schedule start_relay() on the event loop
        """
        asyncio.run_coroutine_threadsafe(cable.start_relay(), self.loop)

    def stop_cable(self, cable: PatchCable):
        """
        Safely schedule stop_relay() on the event loop
        """
        asyncio.run_coroutine_threadsafe(cable.stop_relay(), self.loop)
