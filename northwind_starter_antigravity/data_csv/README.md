# Legacy Table CSV Staging Directory (`data_csv/`)

Place exported MS Access local table `<LegacyTable>.csv` files here (from `AccessMigrationDataExporter.accda`), then run from the project root:

```bash
# Dry-run validation (no DB write):
.venv/bin/python load_access_data.py --dry-run

# Load into Oracle + resync identity sequences + verify 100% parity:
.venv/bin/python load_access_data.py --truncate --verify
```

`load_access_data.py` automatically discovers:
- **Mapping:** `./app/domains/general_services/northwind_starter/SCHEMA_MAPPING.json`
- **CSV folder:** `./data_csv/`
- **Local Oracle Dev DSN:** `oracle+oracledb://<SCHEMA_NAME>:DevUser123@127.0.0.1:1521/?service_name=FREEPDB1` (override with `--dsn` or `DATABASE_URL`)
- **Parity report:** `./app/domains/general_services/northwind_starter/parity_report.json` (when `--verify` is set)

All `*.csv` and `*.json` files inside `data_csv/` are gitignored so raw business data is never committed to Git.
