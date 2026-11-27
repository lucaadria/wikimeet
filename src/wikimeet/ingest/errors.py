"""Errori della raccolta."""

from __future__ import annotations


class IngestError(Exception):
    """Errore della raccolta, con un messaggio già leggibile."""


class SettingsError(IngestError):
    """Configurazione della raccolta assente o non valida."""


class SnapshotError(IngestError):
    """Copia di una pagina non utilizzabile."""
