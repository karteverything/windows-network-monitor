
import psutil
import time
import json
from datetime import date
from pathlib import Path

# Store usage data in the user's directory
USAGE_FILE = Path.home() / ".netspeedmonitor_usage.json"


def save_usage(data):
    """Save usage data safely using an atomic file replacement."""
    temp_file = USAGE_FILE.with_suffix(".tmp")

    try:
        with open(temp_file, "w") as f:
            json.dump(data, f, indent=4)

        temp_file.replace(USAGE_FILE)

    except OSError as e:
        print(f"Could not save network usage: {e}")


def format_speed(speed):
    if speed >= 1024:
        return f"{speed / 1024:.1f}MB/s"
    return f"{speed:.1f}KB/s"

def format_data(bytes_value):
    if bytes_value >= 1024 ** 3:
        return f"{bytes_value / (1024 ** 3):.2f} GB"

    if bytes_value >= 1024 ** 2:
        return f"{bytes_value / (1024 ** 2):.2f} MB"

    return f"{bytes_value / 1024:.2f} KB"

class NetworkMonitor:
    def __init__(self):
        net = psutil.net_io_counters()

        self.bytes_sent = net.bytes_sent
        self.bytes_recv = net.bytes_recv
        self.last_time = time.time()

    def get_speed(self, interval=1):
        current = psutil.net_io_counters()
        current_time = time.time()

        time_elapsed = current_time - self.last_time

        if time_elapsed <= 0:
            time_elapsed = 1

        upload = (current.bytes_sent - self.bytes_sent) / 1024 / time_elapsed
        download = (current.bytes_recv - self.bytes_recv) / 1024 / time_elapsed

        self.bytes_sent = current.bytes_sent
        self.bytes_recv = current.bytes_recv
        self.last_time = current_time

        return round(upload, 2), round(download, 2)

    def get_daily_usage(self):

        current = psutil.net_io_counters()
        today = str(date.today())

        # Load existing usage data
        try:
            if USAGE_FILE.exists():
                with open(USAGE_FILE, "r") as f:
                    data = json.load(f)
            else:
                data = {}

        except (json.JSONDecodeError, OSError):
            data = {}

        # Start a new day if necessary
        if data.get("date") != today:

            data = {
                "date": today,
                "total_download": 0,
                "total_upload": 0,
                "last_download": current.bytes_recv,
                "last_upload": current.bytes_sent
            }

            save_usage(data)

            return 0, 0

        # Support migration from the previous JSON format
        if "last_download" not in data:

            data = {
                "date": today,
                "total_download": max(
                    0,
                    current.bytes_recv - data.get("baseline_download", current.bytes_recv)
                ),
                "total_upload": max(
                    0,
                    current.bytes_sent - data.get("baseline_upload", current.bytes_sent)
                ),
                "last_download": current.bytes_recv,
                "last_upload": current.bytes_sent
            }

        # Calculate new usage since the previous reading
        download_delta = current.bytes_recv - data["last_download"]
        upload_delta = current.bytes_sent - data["last_upload"]

        # Handle Windows network counter resets
        if download_delta < 0:
            download_delta = current.bytes_recv

        if upload_delta < 0:
            upload_delta = current.bytes_sent

        # Accumulate daily usage
        data["total_download"] += download_delta
        data["total_upload"] += upload_delta

        # Update last recorded counters
        data["last_download"] = current.bytes_recv
        data["last_upload"] = current.bytes_sent

        # Save updated usage
        save_usage(data)

        return data["total_download"], data["total_upload"]