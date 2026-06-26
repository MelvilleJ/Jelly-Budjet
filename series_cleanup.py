import requests, datetime, time

# ---------- Configuration ----------
SONARR_URL   = "http://192.168.100.219:30027"
API_KEY      = "4d1e0b6a91694e8ab8850805b3d3cc5e"
HEADERS      = {"X-Api-Key": API_KEY}
DELETION_DAYS = 60          # ≈ 2 months

# ---------- Helpers ----------
def get_series(series_id):
    """Return the JSON for a series."""
    r = requests.get(f"{SONARR_URL}/api/series/{series_id}",
                      headers=HEADERS, timeout=10)
    r.raise_for_status()
    return r.json()

def delete_episodefile(episode_file_id):
    """Delete the physical file."""
    r = requests.delete(f"{SONARR_URL}/api/episodefile/{episode_file_id}",
                         headers=HEADERS, timeout=10)
    r.raise_for_status()

def delete_episode(episode_id):
    """Delete the episode record (optional)."""
    r = requests.delete(f"{SONARR_URL}/api/episode/{episode_id}",
                         headers=HEADERS, timeout=10)
    r.raise_for_status()

# ---------- Main logic ----------
def purge_old_series(series_id):
    """Delete all episodes in a series that were added >= DELETION_DAYS ago."""
    data = get_series(series_id)
    added_date = datetime.datetime.fromisoformat(data["added"])

    # 1.  Quick skip: if not old enough, return
    if (datetime.datetime.now() - added_date).days < DELETION_DAYS:
        print(f"[{series_id}] Not old enough yet.")
        return

    print(f"[{series_id}] Deleting…")

    # 2.  Iterate over every episode in this series
    for episode in data["episodes"]:
        # 2a.  Get its episode‑file(s) (usually one)
        ep_file_res = requests.get(
            f"{SONARR_URL}/api/episodefile?episodeId={episode['id']}",
            headers=HEADERS, timeout=10)
        ep_file_res.raise_for_status()
        ep_files = ep_file_res.json()
        if not ep_files:
            continue  # nothing to delete

        # 2b.  Delete the physical file
        delete_episodefile(ep_files[0]["id"])

        # 2c.  (Optional) Delete the episode record
        delete_episode(episode['id'])

    print(f"[{series_id}] Deletion complete.")

# ---------- Run the script ----------
if __name__ == "__main__":
    # 1.  Grab all series IDs
    all_series = requests.get(f"{SONARR_URL}/api/series",
                               headers=HEADERS).json()

    for series in all_series:
        purge_old_series(series['id'])