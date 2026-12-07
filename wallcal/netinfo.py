import socket
import subprocess


def local_ip():
    """Best guess at the Pi's address on the home Wi-Fi."""
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try:
            s.connect(("10.255.255.255", 1))  # no packets are sent
            ip = s.getsockname()[0]
        finally:
            s.close()
        if not ip.startswith("127."):
            return ip
    except OSError:
        pass
    try:
        out = subprocess.run(["hostname", "-I"], capture_output=True, text=True, timeout=5).stdout
        for ip in out.split():
            if "." in ip and not ip.startswith("127."):
                return ip
    except (OSError, subprocess.TimeoutExpired):
        pass
    return None
