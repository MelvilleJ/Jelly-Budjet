from datetime import datetime, timezone


def parse_dt(value):
    """Parse a Sonarr ISO timestamp (with trailing 'Z') into an aware datetime."""
    if not value:
        return None
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def human_size(num_bytes):
    """Format a byte count as a human-readable string."""
    size = float(num_bytes or 0)
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if size < 1024 or unit == "TB":
            return f"{size:.1f} {unit}"
        size /= 1024
