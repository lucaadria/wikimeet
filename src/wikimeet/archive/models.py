"""Modelli pydantic dell'archivio WikiMeet.

I nomi dei campi coincidono con le chiavi dei file TOML; le classi e i moduli
sono in inglese come vuole la regola di progetto.
"""

from __future__ import annotations

import datetime as dt
import re
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

EVENT_ID_PATTERN = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
OCCURRENCE_ID_PATTERN = re.compile(r"^o[0-9]+$")
SOURCE_ID_PATTERN = re.compile(r"^F[0-9]{2}$")
DATE_PATTERN = re.compile(r"^[0-9]{4}-[0-9]{2}-[0-9]{2}$")
TIME_PATTERN = re.compile(r"^[0-9]{2}:[0-9]{2}$")


def normalize_date(value: object) -> str:
    """Converte una data TOML o una stringa canonica in ``AAAA-MM-GG``."""
    if isinstance(value, dt.datetime):
        return value.date().isoformat()
    if isinstance(value, dt.date):
        return value.isoformat()
    if isinstance(value, str):
        if not DATE_PATTERN.fullmatch(value):
            raise ValueError("data non valida: attesa la forma AAAA-MM-GG")
        try:
            dt.date.fromisoformat(value)
        except ValueError as error:
            raise ValueError("data non valida: la data non esiste") from error
        return value
    raise ValueError("data non valida: attesa una stringa AAAA-MM-GG o una data TOML")


def normalize_time(value: object) -> str:
    """Converte un'ora TOML o una stringa canonica in ``HH:MM``."""
    if isinstance(value, dt.datetime):
        value = value.time()
    if isinstance(value, dt.time):
        return value.strftime("%H:%M")
    if isinstance(value, str):
        if not TIME_PATTERN.fullmatch(value):
            raise ValueError("ora non valida: attesa la forma HH:MM")
        hours, minutes = (int(part) for part in value.split(":"))
        if hours > 23 or minutes > 59:
            raise ValueError("ora non valida: l'ora non esiste")
        return value
    raise ValueError("ora non valida: attesa una stringa HH:MM o un'ora TOML")


class StrictModel(BaseModel):
    """Modello che rifiuta ogni chiave non prevista."""

    model_config = ConfigDict(extra="forbid")


class Place(StrictModel):
    nome: str | None = None
    indirizzo: str | None = None
    comune: str | None = None
    zona: str | None = None


class EventSource(StrictModel):
    id: str
    url: str
    tipo_url: Literal["organizzatore", "sede", "aggregatore"]
    controllato_il: str

    @field_validator("controllato_il", mode="before")
    @classmethod
    def _controllato_il(cls, value: object) -> str:
        return normalize_date(value)


class Review(StrictModel):
    stato: Literal["bozza", "approvato", "ritirato"]
    da: str | None = None
    il: str | None = None
    motivo: str | None = None

    @field_validator("il", mode="before")
    @classmethod
    def _il(cls, value: object) -> str | None:
        if value is None:
            return None
        return normalize_date(value)


class Occurrence(StrictModel):
    id: str
    data: str
    ora_inizio: str | None = None
    ora_fine: str | None = None
    tutto_il_giorno: bool | None = None
    stato: Literal["confermato", "annullato", "rinviato"] = "confermato"
    nota_stato: str | None = None

    @field_validator("id")
    @classmethod
    def _id(cls, value: str) -> str:
        if not OCCURRENCE_ID_PATTERN.fullmatch(value):
            raise ValueError("id dell'occorrenza non conforme a o seguito da cifre")
        return value

    @field_validator("data", mode="before")
    @classmethod
    def _data(cls, value: object) -> str:
        return normalize_date(value)

    @field_validator("ora_inizio", "ora_fine", mode="before")
    @classmethod
    def _ora(cls, value: object) -> str | None:
        if value is None:
            return None
        return normalize_time(value)


class Period(StrictModel):
    dal: str
    al: str
    stato: Literal["confermato", "annullato", "rinviato"] = "confermato"
    nota_stato: str | None = None

    @field_validator("dal", "al", mode="before")
    @classmethod
    def _date(cls, value: object) -> str:
        return normalize_date(value)


class Event(StrictModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: int = Field(default=1, alias="schema")
    id: str
    tipo: Literal["ufficiale", "ritrovo"]
    titolo: str
    categoria: str | None = None
    organizzatore: str | None = None
    rassegna: str | None = None
    nota: str | None = None
    nota_interna: str | None = None
    luogo: Place | None = None
    fonte: EventSource
    revisione: Review
    occorrenze: list[Occurrence] | None = None
    periodo: Period | None = None

    @field_validator("id")
    @classmethod
    def _id(cls, value: str) -> str:
        if not EVENT_ID_PATTERN.fullmatch(value):
            raise ValueError("id non conforme a minuscole, cifre e trattini singoli")
        return value


class Category(StrictModel):
    id: str
    etichetta: str


class SourceContact(StrictModel):
    testo: str
    pagina: str | None = None


class SourceEvidence(StrictModel):
    titolo: str
    url: str
    quando: str


class SourcePublication(StrictModel):
    regola: Literal["aperta", "su_adesione", "sospesa"]
    adesione: Literal["non_contattata", "contattata", "aderente", "rifiutata"]
    limiti: str | None = None
    referente: str | None = None
    aggiornato_il: str

    @field_validator("aggiornato_il", mode="before")
    @classmethod
    def _aggiornato_il(cls, value: object) -> str:
        return normalize_date(value)


class Source(StrictModel):
    """Una fonte del registro, con la sua preferenza di pubblicazione."""

    model_config = ConfigDict(extra="forbid")

    schema_version: int = Field(default=1, alias="schema")
    id: str
    nome: str
    url: str
    curatore: str
    copertura: str
    gruppo: str
    priorita: Literal["P1", "P2"]
    verifica: Literal["D26", "IDX26", "R26"]
    raccolta: str
    note: str
    ultimo_controllo: str
    contatto: SourceContact
    riscontro: SourceEvidence
    pubblicazione: SourcePublication

    @field_validator("ultimo_controllo", mode="before")
    @classmethod
    def _ultimo_controllo(cls, value: object) -> str:
        return normalize_date(value)
