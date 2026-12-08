"""
PortPatch - By Garrison Moore

A visual layer-4 TCP port-forwarding and reverse proxy patch bay

Built with PySide6 and Python asyncio

Resources & Libraries:
- Python asyncio (TCP streams & event loop): https://docs.python.org/3.13/library/asyncio.html
- Python ipaddress (IPv4 subnet & CIDR ACL matching): https://docs.python.org/3.13/library/ipaddress.html
- Python socket & subprocess (outbound route detection, DNS, ping/ARP): https://docs.python.org/3.13/library/socket.html
- Python concurrent.futures.ThreadPoolExecutor (parallel ping sweep): https://docs.python.org/3.13/library/concurrent.futures.html
- PySide6 / Qt for Python (GUI widgets, QThread, QPainter, QTimer): https://doc.qt.io/qtforpython-6/
- psutil (cross-platform NIC & link status enumeration): https://psutil.readthedocs.io/
- requests (HTTP client for MAC OUI vendor API): https://pypi.org/project/requests/
- MAC Vendors API (OUI lookup): https://macvendors.com/api
- IEEE 802 MAC Address Format (U/L Locally Administered Address bit): https://standards.ieee.org/
- Verlet Integration (rope/cloth particle physics): https://en.wikipedia.org/wiki/Verlet_integration
"""
from QtGUI.Widgets.MainWindow import main 

if __name__ == "__main__":
    main()