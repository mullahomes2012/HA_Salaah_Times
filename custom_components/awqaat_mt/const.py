"""Constants for Salaah Times."""

DOMAIN = "awqaat_mt"

CONF_NAME = "name"
CONF_SHEET_URL = "sheet_url"
CONF_COLUMNS = "columns"  # dict[str, dict] -> {header: {"enabled": bool, "friendly_name": str}}
CONF_DATE_COLUMN = "date_column"

ATTR_SOURCE_DATE = "source_date"
ATTR_SHEET_HEADER = "sheet_header"

DEFAULT_NAME = "Salaah Times"

# How many days back we're willing to look for a usable fallback row
MAX_FALLBACK_DAYS = 30

# Persisted copy of the last good sheet, per config entry
STORAGE_VERSION = 1


def storage_key(entry_id: str) -> str:
    return f"{DOMAIN}.{entry_id}"


# While a fetch is failing, retry this often (minutes) until it succeeds
RETRY_INTERVAL_MINUTES = 15
