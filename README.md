# OZDESIGN-FILING-cabinet-

# File Cabinet System

Simple local filing assistant for Oz Design administrative PDFs.

## What it does

- Scans `INBOX/`
- Validates strict filename rules
- Moves valid PDFs to the configured destination folders
- Renames files based on the filing convention
- Moves invalid or duplicate files to `SCAN_ERROR/`
- Appends an audit log to `logs/filing_log.txt`

## Use with your real work folder

By default, the assistant uses the `FileCabinetSystem/` folder itself as the workspace.

If you want it to work on your actual work folder, change `workspace_root` in `config.json` to the folder that already contains:

- `INBOX/`
- `Customer Pickups/`
- `Delivery Returns/`
- `Stock Transfers/`
- `DI Runs/`
- `SCAN_ERROR/`
- `logs/`

Example:

```json
{
  "workspace_root": "/Users/you/Documents/OZ_WORK",
  "inbox_folder": "INBOX",
  "error_folder": "SCAN_ERROR",
  "destinations": {
    "CP": {
      "root": "Customer Pickups",
      "date_parts": ["year", "month"]
    }
  }
}
