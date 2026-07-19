"""Timescale / Postgres helpers (Doppler ``DATABASE_URL_TSDB_MARKET``)."""

from __future__ import annotations

import os
from urllib.parse import parse_qsl, urlencode, urlparse, urlunparse

import psycopg

# libpq-recognised query keys only (Prisma / pooler extras break psycopg).
_LIBPQ_QUERY_KEYS = {
    "sslmode",
    "sslrootcert",
    "sslcert",
    "sslkey",
    "connect_timeout",
    "options",
    "application_name",
    "channel_binding",
    "gssencmode",
}


def clean_database_url(raw: str) -> str:
    """Strip non-libpq query params; normalise scheme; require SSL for Timescale."""
    u = urlparse(raw.strip())
    qs = [
        (k, v)
        for k, v in parse_qsl(u.query, keep_blank_values=True)
        if k.lower() in _LIBPQ_QUERY_KEYS
    ]
    host = u.hostname or ""
    if "timescale" in host and not any(k.lower() == "sslmode" for k, _ in qs):
        qs.append(("sslmode", "require"))
    scheme = u.scheme
    if scheme == "postgres":
        scheme = "postgresql"
    return urlunparse(
        (scheme, u.netloc, u.path, u.params, urlencode(qs), u.fragment)
    )


def database_url_from_env(env_key: str = "DATABASE_URL_TSDB_MARKET") -> str:
    raw = os.environ.get(env_key)
    if not raw:
        raise SystemExit(
            f"Missing {env_key}. Run via: "
            f"doppler run -- uv run python …"
        )
    return clean_database_url(raw)


def connect_tsdb(env_key: str = "DATABASE_URL_TSDB_MARKET"):
    return psycopg.connect(database_url_from_env(env_key))
