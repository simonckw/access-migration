# Legacy MS Access Export for `northwind_starter_opencode` (`msaccess-vcs-addin` v5.1)

Place the scrubbed `msaccess-vcs-addin` v5.1 output for **`northwind_starter_opencode`** directly in this directory:

```text
legacy_exports/
├── vcs-index.idx
├── vbe-references.json
├── tbldefs/
├── queries/
├── forms/
├── reports/
├── macros/
└── modules/
```

## Mandatory Rules (`GOV-003` & `SKILL-02`)

1. **Scrub Secrets First:** Run `python3 scripts-ref/scrub_legacy_secrets.py --scrub <raw_export_dir> --out legacy_exports/` before committing or letting AI agents read files here.
2. **Read-Only Reference:** Once scrubbed and committed, treat all files in `legacy_exports/` as strictly read-only source evidence.
3. **No Raw Binaries:** Never commit `.accdb`, `.mdb`, `.accde`, `.mde`, or `.mdw` binaries to Git (enforced by `.gitignore`).
