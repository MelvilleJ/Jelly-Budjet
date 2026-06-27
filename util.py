import re
from datetime import datetime, timezone


def parse_dt(value):
    """Parse a Sonarr/Radarr ISO timestamp into an aware datetime."""
    if not value:
        return None
    value = value.replace("Z", "+00:00")
    # Python 3.10 only supports up to 6 fractional digits; truncate any excess
    value = re.sub(r"(\.\d{6})\d+", r"\1", value)
    return datetime.fromisoformat(value)


def human_size(num_bytes):
    """Format a byte count as a human-readable string."""
    size = float(num_bytes or 0)
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if size < 1024 or unit == "TB":
            return f"{size:.1f} {unit}"
        size /= 1024
