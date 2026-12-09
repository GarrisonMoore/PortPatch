from PySide6.QtWidgets import QDialog, QLineEdit, QLabel, QCheckBox, QComboBox, QFormLayout, QListWidget, QPushButton
from Networking.Objects import PortJack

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