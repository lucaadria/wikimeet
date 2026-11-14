"""Configurazione del sito in ``wikimeet.toml``."""

from __future__ import annotations

import tomllib
from pathlib import Path
from urllib.parse import urlsplit
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import BaseModel, ConfigDict, ValidationError, field_validator, model_validator


class SiteError(Exception):
    """Configurazione del sito assente o non valida."""


def _is_absolute_http_url(value: str) -> bool:
    parts = urlsplit(value)
    return parts.scheme in {"http", "https"} and bool(parts.netloc)


class SiteConfig(BaseModel):
    """Configurazione del sito.

    Il contatto per correzioni e rimozioni è obbligatorio: un indirizzo di
    posta (``email_contatto``) oppure, in sua assenza, la pagina a cui inviare
    una segnalazione (``url_segnalazioni``). Se ci sono entrambi vince la posta.
    """

    model_config = ConfigDict(extra="forbid")

    nome_sito: str
    citta: str
    url_base: str
    email_contatto: str | None = None
    url_segnalazioni: str | None = None
    # Identificatore SPDX della licenza dei dati pubblicati, riportato in eventi.json.
    licenza_dati: str | None = None
    giorni_in_home: int = 14
    giorni_avviso_revisione: int = 7
    fuso: str = "Europe/Rome"

    @field_validator("url_base")
    @classmethod
    def _url_base(cls, value: str) -> str:
        if not _is_absolute_http_url(value):
            raise ValueError("url_base deve essere un indirizzo http(s) assoluto")
        return value

    @field_validator("email_contatto")
    @classmethod
    def _email(cls, value: str | None) -> str | None:
        if value is None:
            return None
        if "@" not in value or value.startswith("@") or value.endswith("@"):
            raise ValueError("email_contatto non sembra un indirizzo di posta")
        return value

    @field_validator("url_segnalazioni")
    @classmethod
    def _report_url(cls, value: str | None) -> str | None:
        if value is not None and not _is_absolute_http_url(value):
            raise ValueError("url_segnalazioni deve essere un indirizzo http(s) assoluto")
        return value

    @model_validator(mode="after")
    def _contact_is_present(self) -> SiteConfig:
        if self.email_contatto is None and self.url_segnalazioni is None:
            raise ValueError("serve un contatto: email_contatto oppure url_segnalazioni")
        return self

    @property
    def contatto_href(self) -> str:
        """Destinazione di «Segnala un errore»."""
        if self.email_contatto is not None:
            return f"mailto:{self.email_contatto}"
        return self.url_segnalazioni or ""

    @property
    def contatto_testo(self) -> str:
        """Testo del collegamento di contatto nella pagina «Chi siamo»."""
        if self.email_contatto is not None:
            return self.email_contatto
        return "apri una segnalazione"

    @field_validator("giorni_in_home", "giorni_avviso_revisione")
    @classmethod
    def _positive(cls, value: int) -> int:
        if value <= 0:
            raise ValueError("il numero di giorni deve essere positivo")
        return value

    @field_validator("fuso")
    @classmethod
    def _timezone(cls, value: str) -> str:
        try:
            ZoneInfo(value)
        except (ZoneInfoNotFoundError, ValueError) as error:
            raise ValueError(f"fuso orario sconosciuto: {value}") from error
        return value


def load_config(path: Path | str = Path("wikimeet.toml")) -> SiteConfig:
    path = Path(path)
    if not path.is_file():
        raise SiteError(f"configurazione del sito assente: {path}")
    try:
        data = tomllib.loads(path.read_text(encoding="utf-8"))
    except tomllib.TOMLDecodeError as error:
        raise SiteError(f"{path}: errore di sintassi TOML: {error}") from error
    try:
        return SiteConfig.model_validate(data)
    except ValidationError as error:
        first = error.errors()[0]
        field_name = ".".join(str(part) for part in first["loc"])
        where = f"{path}: {field_name}" if field_name else str(path)
        raise SiteError(f"{where}: {first['msg']}") from error
