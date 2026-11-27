"""Configurazione della raccolta in ``raccolta.toml``."""

from __future__ import annotations

import re
import tomllib
from pathlib import Path
from urllib.parse import urlsplit

from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator

from .errors import SettingsError

MIN_PHRASE = 4


def _check_phrases(values: list[str]) -> list[str]:
    for value in values:
        if len(value.strip()) < MIN_PHRASE:
            raise ValueError(f"frase troppo corta (almeno {MIN_PHRASE} caratteri): «{value}»")
    return values


def _check_domains(values: list[str]) -> list[str]:
    cleaned = []
    for value in values:
        domain = value.strip().lower()
        if not domain or "/" in domain or ":" in domain:
            raise ValueError(f"dominio non valido (senza schema né percorso): «{value}»")
        cleaned.append(domain.removeprefix("www."))
    return cleaned


class Exclusions(BaseModel):
    model_config = ConfigDict(extra="forbid")
    frasi: list[str] = Field(default_factory=list)

    _phrases = field_validator("frasi")(_check_phrases)


class Domains(BaseModel):
    model_config = ConfigDict(extra="forbid")
    solo_manuale: list[str] = Field(default_factory=list)
    non_originali: list[str] = Field(default_factory=list)

    _domains = field_validator("solo_manuale", "non_originali")(_check_domains)


class OriginalRules(BaseModel):
    model_config = ConfigDict(extra="forbid")
    parole_chiave: list[str] = Field(default_factory=list)


class SourceRules(BaseModel):
    model_config = ConfigDict(extra="forbid")
    link_evento: str
    escludi: list[str] = Field(default_factory=list)

    _phrases = field_validator("escludi")(_check_phrases)

    @field_validator("link_evento")
    @classmethod
    def _regex(cls, value: str) -> str:
        try:
            re.compile(value)
        except re.error as error:
            raise ValueError(f"espressione regolare non valida: {error}") from error
        return value


class JsonSource(BaseModel):
    model_config = ConfigDict(extra="forbid")
    url: str


class CollectionSettings(BaseModel):
    model_config = ConfigDict(extra="forbid")
    escludi: Exclusions = Field(default_factory=Exclusions)
    domini: Domains = Field(default_factory=Domains)
    originale: OriginalRules = Field(default_factory=OriginalRules)
    fonti: dict[str, SourceRules] = Field(default_factory=dict)
    json_fonti: dict[str, JsonSource] = Field(default_factory=dict)

    def phrases_for(self, source_id: str) -> list[str]:
        rules = self.fonti.get(source_id)
        return [*self.escludi.frasi, *(rules.escludi if rules else [])]


def host_of(url_or_host: str) -> str:
    """Nome dell'host in minuscolo, senza ``www.`` e senza porta."""
    text = url_or_host if "//" in url_or_host else f"//{url_or_host}"
    host = (urlsplit(text).hostname or "").lower()
    return host.removeprefix("www.")


def domain_matches(host: str, domain: str) -> bool:
    """Vero se l'host coincide con il dominio o ne è un sottodominio."""
    host = host_of(host)
    return host == domain or host.endswith("." + domain)


def is_manual_only(settings: CollectionSettings, url_or_host: str) -> bool:
    host = host_of(url_or_host)
    return any(domain_matches(host, domain) for domain in settings.domini.solo_manuale)


def load_settings(path: Path | str = Path("raccolta.toml")) -> CollectionSettings:
    path = Path(path)
    if not path.is_file():
        raise SettingsError(f"configurazione della raccolta assente: {path}")
    try:
        data = tomllib.loads(path.read_text(encoding="utf-8"))
    except tomllib.TOMLDecodeError as error:
        raise SettingsError(f"{path}: errore di sintassi TOML: {error}") from error
    try:
        return CollectionSettings.model_validate(data)
    except ValidationError as error:
        first = error.errors()[0]
        field_name = ".".join(str(part) for part in first["loc"])
        raise SettingsError(f"{path}: {field_name}: {first['msg']}") from error
