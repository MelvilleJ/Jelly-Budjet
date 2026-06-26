"""Registry of media sources (Sonarr / Radarr).

Both run the same `/api/v3` API; they differ only in the file endpoint name and
the shape of their webhook payloads. A source is only registered if its API key
(and, for Radarr, its URL) is configured.
"""
from dataclasses import dataclass

import config


@dataclass(frozen=True)
class Source:
    name: str            # 'sonarr' | 'radarr'
    api: str             # full base, e.g. http://host:port/api/v3
    headers: dict        # {'X-Api-Key': ...}
    file_endpoint: str   # DELETE /api/v3/{file_endpoint}/{id}


def _build():
    sources = {}
    if config.SONARR_API_KEY:
        sources["sonarr"] = Source(
            "sonarr", f"{config.SONARR_URL}/api/v3",
            {"X-Api-Key": config.SONARR_API_KEY}, "episodefile",
        )
    if config.RADARR_URL and config.RADARR_API_KEY:
        sources["radarr"] = Source(
            "radarr", f"{config.RADARR_URL}/api/v3",
            {"X-Api-Key": config.RADARR_API_KEY}, "moviefile",
        )
    return sources


SOURCES = _build()
