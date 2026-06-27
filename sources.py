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
