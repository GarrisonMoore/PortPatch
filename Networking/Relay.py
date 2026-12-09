"""
Builds a layer 4 TCP reverse proxy using asyncio streams and ipaddress module
"""
import asyncio
import ipaddress
import time
from Networking.Objects import PortJack

# https://docs.python.org/3.13/library/asyncio.html

HTTP_METHODS = (b"GET ", b"POST ", b"PUT ", b"DELETE ", b"HEAD ", b"OPTIONS ", b"PATCH ")

class PatchCable:
    """
    Represents a physical connection between two PortJacks.
    """
    def __init__(self, source_jack: PortJack, dest_jack: PortJack):
        if dest_jack.interface.is_local:
            raise ValueError("PatchCable must connect a local PortJack to a remote PortJack.")

        self.source_jack = source_jack
        self.dest_jack = dest_jack
        self.active = False
        self._server = None
        self.last_traffic_time = 0.0

        self._writers: set[asyncio.StreamWriter] = set()

        self.source_jack.connected_cable = self
        self.dest_jack.connected_cable = self

    def _log_http_line(self, direction: str, data: bytes):
        """
        Peeks at relayed TCP payload bytes and prints the first line if it looks
        like an HTTP request or response.
        """
        if data.startswith(HTTP_METHODS) or data.startswith(b"HTTP/"):
            first_line = data.split(b"\r\n", 1)[0].decode("utf-8", errors="replace")
            print(f"[{self.source_jack.jack_id} {direction}] {first_line}")

    def is_client_allowed(self, client_ip: str) -> bool:
        """
        Checks if a client is allowed to connect to the source PortJack
        """
        client = ipaddress.ip_address(client_ip)
        matched = any(
            client in ipaddress.ip_network(entry, strict=False)
            for entry in self.source_jack.target_ips
        )

        if self.source_jack.allow_deny == "Allow":
            return matched
        else:
            return not matched

    async def pipe(self, reader, writer, direction: str):
        """
        Pipes data from source to destination
        """
        try:
            while data := await reader.read(4096):
                if not data:
                    break
                self.last_traffic_time = time.monotonic()
                self._log_http_line(direction, data)
                writer.write(data)
                await writer.drain()
        except (ConnectionResetError, BrokenPipeError, asyncio.CancelledError, OSError) as e:
            print(e)
        finally:
            if not writer.is_closing():
                writer.close()
                try:
                    await writer.wait_closed()
                except OSError as e:
                    print(e)

    async def handle_client(self, local_reader, local_writer):
        """
        Handles a client connection
        """
        # get the client IP
        client_ip = local_writer.get_extra_info("peername")[0]

        # check if the jacks rule is enabled and client is allowed first
        if not self.source_jack.enabled or not self.is_client_allowed(client_ip):
            local_writer.close()
            return

        # try to initiate 2 way stream
        remote_writer = None
        self._writers.add(local_writer)
        try:
            # outbound connection
            remote_reader, remote_writer = await(
                asyncio.open_connection(self.dest_jack.interface.ip_addr,
                    int(self.dest_jack.port)
                )
            )
            self._writers.add(remote_writer)
            # await bidirectional forwarding
            await asyncio.gather(
                self.pipe(local_reader, remote_writer, "->"),
                self.pipe(remote_reader, local_writer, "<-")
            )
        except ConnectionRefusedError as e:
            local_writer.close()
            return f"{e}"
        finally:
            self._writers.discard(local_writer)
            if remote_writer is not None:
                self._writers.discard(remote_writer)

    async def start_relay(self):
        """
        Starts the relay (proxy)
        """
        # bind a TCP socket to a local IP address and port
        self._server = await(asyncio.start_server(
            self.handle_client,
            self.source_jack.interface.ip_addr,
            int(self.source_jack.port))
        )
        self.active = True

        async with self._server:
            await self._server.serve_forever()

    async def stop_relay(self):
        """
        Stops the relay (proxy)
        """
        self.active = False
        if self._server is not None:
            self._server.close()
            for w in list(self._writers):
                if not w.is_closing():
                    w.close()
            await self._server.wait_closed()
            self._server = None