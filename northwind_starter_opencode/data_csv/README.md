# Legacy Table CSV Staging Directory (`data_csv/`)

Place exported MS Access local table `<LegacyTable>.csv` files here (from `AccessMigrationDataExporter.accda` or `scripts-ref/windows/export_access_data.ps1`), then run from the project root:

```bash
.venv/bin/python load_access_data.py --truncate --verify
```

`load_access_data.py` automatically reads `./data_csv/` and `./app/domains/general_services/northwind_starter_opencode/SCHEMA_MAPPING.json`.
All `*.csv` and `*.json` files in this directory are gitignored so raw business data is never committed.
