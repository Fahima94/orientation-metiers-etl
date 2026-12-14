"""Client HTTP tolerant : reprise, delai, cache disque et journalisation."""

from __future__ import annotations

import logging
import time
from pathlib import Path

import requests

log = logging.getLogger(__name__)

USER_AGENT = "orientation-metiers-etl/0.1 (+https://github.com/Fahima94/orientation-metiers-etl)"
CHUNK = 1 << 20


class HttpClient:
    def __init__(self, timeout: int = 60, retries: int = 4, backoff: float = 2.0) -> None:
        self.timeout = timeout
        self.retries = retries
        self.backoff = backoff
        self.session = requests.Session()
        self.session.headers.update({"User-Agent": USER_AGENT})

    def get(self, url: str, *, params: dict | None = None, headers: dict | None = None) -> requests.Response:
        last_error: Exception | None = None
        for attempt in range(1, self.retries + 1):
            try:
                response = self.session.get(url, params=params, headers=headers, timeout=self.timeout)
                if response.status_code in (429, 500, 502, 503, 504):
                    raise requests.HTTPError(f"HTTP {response.status_code} sur {url}")
                response.raise_for_status()
                return response
            except Exception as exc:  # noqa: BLE001 - on reessaie tout ce qui est transitoire
                last_error = exc
                wait = self.backoff ** attempt
                log.warning("Echec %s/%s sur %s : %s (nouvel essai dans %.0fs)", attempt, self.retries, url, exc, wait)
                if attempt < self.retries:
                    time.sleep(wait)
        raise RuntimeError(f"Impossible de recuperer {url}") from last_error

    def get_json(self, url: str, **kwargs):
        return self.get(url, **kwargs).json()

    def download(self, url: str, destination: Path, *, params: dict | None = None, skip_if_exists: bool = True) -> Path:
        """Telecharge en flux, fichier temporaire puis renommage : jamais de fichier tronque."""
        destination.parent.mkdir(parents=True, exist_ok=True)
        if skip_if_exists and destination.exists() and destination.stat().st_size > 0:
            log.info("Deja present, ignore : %s", destination.name)
            return destination
        tmp = destination.with_suffix(destination.suffix + ".part")
        with self.get(url, params=params, headers={"Accept": "*/*"}) as response:
            total = int(response.headers.get("Content-Length") or 0)
            written = 0
            with tmp.open("wb") as handle:
                for chunk in response.iter_content(CHUNK):
                    if chunk:
                        handle.write(chunk)
                        written += len(chunk)
                        if total and written % (20 * CHUNK) < CHUNK:
                            log.info("  %s : %.0f%%", destination.name, 100 * written / total)
        tmp.replace(destination)
        log.info("Telecharge %s (%.1f Mo)", destination.name, destination.stat().st_size / 1e6)
        return destination

    def post(self, url: str, data: dict) -> requests.Response:
        """POST formulaire : utilise pour l'echange de jeton OAuth2 France Travail."""
        response = self.session.post(url, data=data, timeout=self.timeout)
        response.raise_for_status()
        return response
