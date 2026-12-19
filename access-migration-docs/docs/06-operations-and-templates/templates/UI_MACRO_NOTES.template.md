---
doc_id: TMPL-03
tier: 4
status: Proposed
owner: App Platform Lead
supersedes: []
depends_on:
  - docs/03-component-specs/04-forms-datasheets-and-bulk-edits.md
  - docs/03-component-specs/06-vba-macros-and-com-replacements.md
  - docs/05-stage-playbooks/stage-4b-vba-and-python-services/SKILL.md
  - docs/05-stage-playbooks/stage-4c-forms-and-datasheets/SKILL.md
ai_load_trigger: Instantiated in Stage 4b and consumed in Stage 4c as app/domains/<domain>/<slug>/UI_MACRO_NOTES.md
ci_gate: scripts/validate_doc_frontmatter.py
---

# UI Macro & Form Event Translation Notes (`UI_MACRO_NOTES.md`)

> Populate during **Stage 4b (`SKILL-04B`)** for all pure UI Access Macros and form control events (`OpenForm`, `Requery`, `SetValue`, `GoToControl`, `MsgBox`, `AfterUpdate` UI toggles) that should **not** be ported into backend Python business services. Consume during **Stage 4c (`SKILL-04C`)** when building Jinja2/HTMX/Tabulator views.

## Application Metadata
- **App Slug:** `<slug>`
- **Domain:** `<domain>`
- **Reviewed By:** `<engineer>`

## 1. UI Navigation & Modal Macros (`OpenForm`, `Close`, `BrowseTo`)

| Legacy Form / Control | Legacy Macro / Event | Legacy Behavior | Target HTMX / FastAPI Pattern (`SPEC-04`) | Stage 4c Status |
| :--- | :--- | :--- | :--- | :--- |
| `<frmOrders.btnViewCustomer>` | `OnClick -> OpenForm("frmCustomer", Where:="ID=" & [CustID])` | Opens modal customer popup filtered by current ID | `<button hx-get="/apps/<domain>/<slug>/customers/{{ order.customer_id }}/modal" hx-target="#modal-container">` | `Pending` |

## 2. Cascading Selects & Control Requery Events (`AfterUpdate`, `Requery`, `SetValue`)

| Legacy Form / Control | Legacy Trigger | Legacy Behavior | Target HTMX Partial / `HX-Trigger` Pattern | Stage 4c Status |
| :--- | :--- | :--- | :--- | :--- |
| `<frmOrders.cboRegion>` | `AfterUpdate -> Requery("cboBranch")` | Filters branch dropdown by selected region | `<select name="region_id" hx-get=".../branches/options" hx-target="#branch-select">` | `Pending` |

## 3. Conditional Visibility, Confirmation Prompts & Validation Hints (`MsgBox`, `SetProperty`)

| Legacy Form / Control | Legacy Rule | Legacy Behavior | Target HTML5 / HTMX / Pico CSS Pattern | Stage 4c Status |
| :--- | :--- | :--- | :--- | :--- |
| `<frmOrders.btnDelete>` | `OnClick -> MsgBox(vbYesNo)` | Confirms before deleting record | `hx-delete="..." hx-confirm="Delete this order?"` + server-side RBAC check | `Pending` |

## 4. Retired / Obsolete UI Macros (Intentionally Not Ported)

| Legacy Object | Reason for Retirement |
| :--- | :--- |
| `<mcrCompactOnClose>` | Jet/ACE `.accdb` local file compaction is obsolete on OceanBase Enterprise HTAP |
