import requests, datetime

# ---------- Configuration ----------
SONARR_URL    = "http://192.168.100.219:30027"
API_KEY       = "4d1e0b6a91694e8ab8850805b3d3cc5e"
HEADERS       = {"X-Api-Key": API_KEY}
DELETION_DAYS = 60          # ≈ 2 months
API           = f"{SONARR_URL}/api/v3"   # Sonarr v4 uses the v3 API

# ---------- Helpers ----------
def get_all_series():
    """Return every series, including its statistics block."""
    r = requests.get(f"{API}/series", headers=HEADERS, timeout=30)
    r.raise_for_status()
    return r.json()

def age_in_days(added_iso):
    """Days since the series was added (handles the trailing 'Z')."""
    added = datetime.datetime.fromisoformat(added_iso.replace("Z", "+00:00"))
    return (datetime.datetime.now(datetime.timezone.utc) - added).days

def human_size(num_bytes):
    """Format a byte count as a human-readable string."""
    size = float(num_bytes or 0)
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if size < 1024 or unit == "TB":
            return f"{size:.1f} {unit}"
        size /= 1024

# ---------- Run the script ----------
if __name__ == "__main__":
    print(f"DRY RUN — nothing will be deleted. "
          f"Threshold: added >= {DELETION_DAYS} days ago.\n")

    grand_files = 0
    grand_bytes = 0

    for series in get_all_series():
        title = series.get("title", f"series {series['id']}")
        days  = age_in_days(series["added"])
        stats = series.get("statistics") or {}
        files = stats.get("episodeFileCount", 0)
        size  = stats.get("sizeOnDisk", 0)

        if days < DELETION_DAYS:
            print(f"[KEEP]   {title} — added {days}d ago (< {DELETION_DAYS}d)")
            continue

        print(f"[DELETE] {title} — added {days}d ago — "
              f"{files} file(s), {human_size(size)}")
        grand_files += files
        grand_bytes += size

    print(f"\nTotal: {grand_files} file(s) would be deleted, "
          f"freeing {human_size(grand_bytes)}.")
