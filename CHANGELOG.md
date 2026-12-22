# Changelog

## 1.0.5

- Fixed: with two or more Kiosk Mode devices, only one device created its entities (#1).
  Each additional device now gets its own entity unique IDs.
- Existing setups keep their current entity unique IDs, so entity IDs, history,
  dashboards and automations are unchanged.
