<p align="center"><img src="logo.png" width="120" alt="Salaah Times"></p>

# Salaah Times for Home Assistant

A Home Assistant custom integration that turns a published Google Sheet of
prayer/event times into timestamp sensors you can use directly as automation
triggers.

Built for Masjid Quba's prayer time sheets, but the column mapping is fully
free-form — map any column to any entity name, with as many or as few as
your sheet has (5 prayers, 20 rows, seasonal columns like Taraweeh, whatever
you want).

## What it does

- Add the integration once per sheet (e.g. one entry for "Quba", one for
  "18 Degrees") via **Settings > Devices & services > Add integration >
  Salaah Times**.
- Paste your sheet's **published to web** link (File > Share > Publish to
  web in Google Sheets — not the normal edit/share link).
- Pick which columns become entities, and name each one whatever you like —
  entity names don't have to match the sheet's header text at all.
- Each mapped column becomes a `timestamp` sensor holding today's time for
  that column.
- The sheet is re-read automatically just after local midnight, and a
  **Refresh** button entity forces an immediate re-fetch.
- **Survives outages:** the last good copy of the sheet is kept (in memory and
  on disk). If a fetch fails — internet down at midnight, Google hiccup, or
  HA restarting while offline — today's times are still worked out from the
  cached copy, and the fetch is retried every 15 minutes until it succeeds.
- If today's date is missing from the sheet, the most recent past date's row
  is used instead.
- If a specific cell is blank on an otherwise-present date (e.g. a Taraweeh
  column outside Ramadhaan), that one entity goes `unavailable` for the day.
- Two diagnostic entities per sheet: **Last updated** (when the sheet was
  last fetched successfully; its `fetch_ok` / `fetch_error` attributes show
  whether the latest attempt failed) and **Active sheet date**.
- Re-map columns or rename entities any time from the integration's
  **Configure** screen — no re-adding required.

## Using it as a trigger

In the automation editor, add a **Time** trigger, choose
**"Value of a date/time helper or timestamp-based sensor"**, and pick the
sensor. In YAML, with an optional offset:

```yaml
triggers:
  - trigger: time
    at:
      entity_id: sensor.quba_asr_salaah
      offset: "-00:10:00"   # 10 minutes before
```

## Install via HACS

1. HACS > ⋮ > Custom repositories > add
   `https://github.com/mullahomes2012/HA_Salaah_Times`, type "Integration".
2. Install **Salaah Times**, restart Home Assistant.
3. Settings > Devices & services > Add integration > search "Salaah Times".

Requires Home Assistant 2024.6 or newer.

## Notes

- Sheet times are read as `HH:MM` (seconds are ignored), in Home Assistant's
  configured time zone (GMT/BST handled automatically).
- The first column of the sheet is treated as the date column. Supported
  formats: `YYYY-MM-DD`, `DD/MM/YYYY`, `DD-MM-YYYY`, `MM/DD/YYYY`.
- Every column header must be unique.
- Entity IDs default to `sensor.<sheet name>_<your entity name>`, e.g.
  `sensor.quba_asr_salaah`.
- The internal integration domain is `awqaat_mt` (kept from earlier versions
  so existing entities and automations keep working).
