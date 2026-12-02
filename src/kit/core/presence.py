"""Local-network presence checks for a known Wi-Fi device MAC address."""

import platform
import re
import subprocess
import threading
import time


IPHONE_WIFI_ADDRESS = "86:10:97:DE:08:39"
IPHONE_IP_ADDRESS = "192.168.4.57"


class NetworkPresence:
    """Check whether the configured phone appears on Kit's current LAN."""

    def __init__(self, mac_address=IPHONE_WIFI_ADDRESS, ip_address=IPHONE_IP_ADDRESS):
        self.mac_address = mac_address.lower().replace("-", ":")
        self.ip_address = ip_address

    def is_home(self):
        """Return present/away based on active local-subnet discovery."""
        probe_ok = self._ping(self.ip_address)
        arp = self._arp_table()
        observed_mac = arp.get(self.ip_address)
        # A live response from the configured iPhone IP is sufficient when the
        # host OS does not expose the corresponding ARP row to this process.
        # Prefer an address match when available to guard against DHCP reuse.
        present = observed_mac == self.mac_address or (probe_ok and observed_mac is None)
        status = "home" if present else "unknown"
        return {
            "home": present,
            "present": present,
            "status": status,
            "device_mac": self.mac_address,
            "device_ip": self.ip_address,
            "observed_mac": observed_mac,
            "probe_responded": probe_ok,
            "reason": None if present else "The saved iPhone IP did not respond and its MAC was not in the ARP cache. Its DHCP address may have changed, or the phone may be asleep/off Wi-Fi.",
            "method": "direct IP probe with ARP MAC verification when available",
        }

    @staticmethod
    def _ping(address):
        if platform.system() == "Windows":
            command = ["ping", "-n", "1", "-w", "250", address]
        else:
            command = ["ping", "-c", "1", "-W", "1", address]
        try:
            result = subprocess.run(command, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=1.5)
            return result.returncode == 0
        except (OSError, subprocess.TimeoutExpired):
            return False

    def _arp_table(self):
        if platform.system() == "Windows":
            command = ["arp", "-a", self.ip_address]
        else:
            command = ["arp", "-n", self.ip_address]
        try:
            result = subprocess.run(command, capture_output=True, text=True, timeout=5, check=True)
        except (OSError, subprocess.SubprocessError):
            return {}
        devices = {}
        for line in result.stdout.splitlines():
            if self.ip_address not in line:
                continue
            # macOS prints entries as: ? (IP) at aa:bb:c:d:ee:ff on en0
            # and may omit leading zeroes from individual octets.
            match = re.search(r"\bat\s+([0-9a-f:-]+)", line, re.IGNORECASE)
            if match:
                octets = re.split("[:-]", match.group(1).rstrip(":-"))
                if len(octets) == 6 and all(octets):
                    devices[self.ip_address] = ":".join(octet.zfill(2) for octet in octets)
        return devices


class PresenceMonitor:
    """Refresh presence periodically and expose a recent cached home state."""

    def __init__(self, checker=None, interval_seconds=15 * 60):
        self.checker = checker or NetworkPresence()
        self.interval_seconds = interval_seconds
        self._lock = threading.Lock()
        self._last_checked = None
        self._last_result = None
        self._checks_completed = 0
        self._welcome_available = False
        self._thread = threading.Thread(target=self._run, daemon=True, name="kit-presence-monitor")
        self._thread.start()

    def _run(self):
        while True:
            try:
                result = self.checker.is_home()
            except Exception as error:
                result = {"home": False, "present": False, "status": "unknown", "reason": str(error)}
            with self._lock:
                is_home = result.get("home") is True
                # The first result is startup baseline only. Every later
                # successful 15-minute home result can trigger one greeting;
                # no away-to-home transition is required.
                if self._checks_completed > 0:
                    self._welcome_available = is_home
                self._checks_completed += 1
                self._last_result = result
                self._last_checked = time.monotonic()
            time.sleep(self.interval_seconds)

    def was_home_within(self, max_age_seconds=15 * 60):
        with self._lock:
            if self._last_checked is None or self._last_result is None:
                return False
            age = time.monotonic() - self._last_checked
            return age <= max_age_seconds and self._last_result.get("home") is True

    def consume_arrival(self, max_age_seconds=15 * 60):
        with self._lock:
            if self._last_checked is None or not self._welcome_available:
                return False
            recent = time.monotonic() - self._last_checked <= max_age_seconds
            if recent:
                self._welcome_available = False
            return recent
