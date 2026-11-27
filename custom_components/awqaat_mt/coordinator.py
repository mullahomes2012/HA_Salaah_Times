"""Coordinator for Salaah Times."""
from __future__ import annotations

import logging
from datetime import date, datetime, time, timedelta
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.storage import Store
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.util import dt as dt_util

from .const import (
    CONF_COLUMNS,
    CONF_DATE_COLUMN,
    CONF_SHEET_URL,
    MAX_FALLBACK_DAYS,
    STORAGE_VERSION,
    storage_key,
)
from .sheet_client import (
    SheetError,
    fetch_csv_text,
    normalize_to_csv_url,
    parse_rows,
    parse_sheet_date,
    parse_sheet_time,
)

_LOGGER = logging.getLogger(__name__)


class AwqaatCoordinator(DataUpdateCoordinator):
    """Fetches the sheet (midnight, manual, and retry-after-failure) and resolves today's values.

    The last successfully fetched sheet is kept in memory and on disk, so a
    failed fetch (internet down at midnight, Google hiccup, HA restarted while
    offline) still produces today's times from the cached copy instead of
    blanking every entity.
    """

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        super().__init__(
            hass,
            _LOGGER,
            name=f"awqaat_mt_{entry.entry_id}",
            update_interval=None,  # midnight + manual + retry only, never polled
        )
        self.entry = entry
        self._store: Store = Store(hass, STORAGE_VERSION, storage_key(entry.entry_id))
        self._cached_csv: str | None = None
        self._cached_at: datetime | None = None
        self._cache_loaded = False
        # True when the most recent fetch failed and we're running from cache.
        self.fetch_failed = False
        self.last_fetch_error: str | None = None

    @property
    def config_columns(self) -> dict:
        return self.entry.data.get(CONF_COLUMNS, {})

    async def _load_cache(self) -> None:
        if self._cache_loaded:
            return
        self._cache_loaded = True
        stored = await self._store.async_load()
        if stored and stored.get("csv"):
            self._cached_csv = stored["csv"]
            self._cached_at = dt_util.parse_datetime(stored.get("fetched_at") or "")

    async def _fetch(self) -> str:
        session = async_get_clientsession(self.hass)
        csv_url = normalize_to_csv_url(self.entry.data[CONF_SHEET_URL])
        return await fetch_csv_text(session, csv_url)

    async def _async_update_data(self) -> dict[str, Any]:
        await self._load_cache()

        try:
            csv_text = await self._fetch()
            # Validate before accepting it as the new cache.
            resolved = self._resolve(csv_text)
        except (SheetError, UpdateFailed) as err:
            self.fetch_failed = True
            self.last_fetch_error = str(err)
            if self._cached_csv is None:
                raise UpdateFailed(str(err)) from err
            _LOGGER.warning(
                "Salaah Times: sheet fetch failed (%s); using cached copy from %s. "
                "Will retry automatically.",
                err,
                self._cached_at,
            )
            resolved = self._resolve(self._cached_csv)
        else:
            self.fetch_failed = False
            self.last_fetch_error = None
            self._cached_csv = csv_text
            self._cached_at = dt_util.now()
            await self._store.async_save(
                {"csv": csv_text, "fetched_at": self._cached_at.isoformat()}
            )

        resolved["last_updated"] = self._cached_at
        resolved["fetch_ok"] = not self.fetch_failed
        resolved["fetch_error"] = self.last_fetch_error
        return resolved

    def _resolve(self, csv_text: str) -> dict[str, Any]:
        """Pick today's row (or the most recent past row) and build today's timestamps."""
        rows = parse_rows(csv_text)
        if not rows:
            raise UpdateFailed("Sheet had no data rows.")

        date_column = self.entry.data.get(CONF_DATE_COLUMN)
        if date_column is None or date_column not in rows[0]:
            raise UpdateFailed(f"Date column '{date_column}' not found in the sheet anymore.")

        by_date: dict[date, dict[str, str]] = {}
        for row in rows:
            row_date = parse_sheet_date(row.get(date_column, ""))
            if row_date is not None:
                by_date[row_date] = row

        if not by_date:
            raise UpdateFailed("Couldn't parse any dates from the sheet's date column.")

        now = dt_util.now()
        today = now.date()
        # HA's configured time zone, as a real zone (handles GMT/BST correctly).
        local_tz = now.tzinfo

        active_date = today
        active_row = by_date.get(today)
        if active_row is None:
            for delta in range(1, MAX_FALLBACK_DAYS + 1):
                candidate = today - timedelta(days=delta)
                if candidate in by_date:
                    active_date = candidate
                    active_row = by_date[candidate]
                    break

        if active_row is None:
            raise UpdateFailed(
                f"No row for today ({today.isoformat()}) and no usable row in the "
                f"previous {MAX_FALLBACK_DAYS} days."
            )

        values: dict[str, datetime | None] = {}
        for column, cfg in self.config_columns.items():
            if not cfg.get("enabled"):
                continue
            parsed_time = parse_sheet_time(active_row.get(column, ""))
            if parsed_time is None:
                values[column] = None
                continue
            hour, minute = parsed_time
            # Always anchor to TODAY's date, so the sensor fires as a trigger
            # today even when the value came from a fallback row.
            values[column] = datetime.combine(today, time(hour, minute), tzinfo=local_tz)

        return {
            "values": values,
            "active_date": active_date,
            "is_fallback": active_date != today,
        }
