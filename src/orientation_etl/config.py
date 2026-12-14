"""Configuration centrale, lue depuis l'environnement (.env supporte)."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path


def _get(name: str, default: str = "") -> str:
    return os.environ.get(name, default).strip()


@dataclass(frozen=True)
class Settings:
    """Tout ce qui est parametrable sans toucher au code."""

    psup_session: int = field(default_factory=lambda: int(_get("PSUP_SESSION", "2025")))
    data_dir: Path = field(default_factory=lambda: Path(_get("DATA_DIR", "./data")))
    db_path: Path = field(default_factory=lambda: Path(_get("DB_PATH", "./data/orientation.sqlite")))

    onisep_api_base: str = field(default_factory=lambda: _get("ONISEP_API_BASE", "https://data.onisep.fr/api/v1"))
    onisep_email: str = field(default_factory=lambda: _get("ONISEP_EMAIL"))
    onisep_password: str = field(default_factory=lambda: _get("ONISEP_PASSWORD"))

    ft_client_id: str = field(default_factory=lambda: _get("FT_CLIENT_ID"))
    ft_client_secret: str = field(default_factory=lambda: _get("FT_CLIENT_SECRET"))
    ft_token_url: str = field(
        default_factory=lambda: _get(
            "FT_TOKEN_URL",
            "https://entreprise.francetravail.fr/connexion/oauth2/access_token?realm=/partenaire",
        )
    )
    ft_rome_scope: str = field(default_factory=lambda: _get("FT_ROME_SCOPE", "api_rome-metiersv1 nomenclatureRome"))

    # Seuils de rapprochement. En dessous de AUTO, on ne joint pas : on met en file de revue.
    match_auto: float = field(default_factory=lambda: float(_get("MATCH_AUTO", "0.92")))
    match_review: float = field(default_factory=lambda: float(_get("MATCH_REVIEW", "0.75")))

    @property
    def raw_dir(self) -> Path:
        return self.data_dir / "raw"

    @property
    def staging_dir(self) -> Path:
        return self.data_dir / "staging"

    def ensure_dirs(self) -> None:
        for path in (self.data_dir, self.raw_dir, self.staging_dir):
            path.mkdir(parents=True, exist_ok=True)


def load_dotenv_if_present() -> None:
    """Charge .env sans dependre de python-dotenv s'il n'est pas installe."""
    env_file = Path(".env")
    if not env_file.exists():
        return
    for line in env_file.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        key, value = key.strip(), value.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = value
