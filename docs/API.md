# LabLens AI API Draft

Base path:

```text
/api
```

## Health

```text
GET /api/health
```

## Auth

```text
POST /api/auth/register
POST /api/auth/login
GET  /api/auth/me
POST /api/auth/me/password
GET  /api/auth/me/export
DELETE /api/auth/me
```

`/me/export` returns a JSON privacy export for the current user. `DELETE /me` deletes the user account, report rows, and stored report files, while anonymizing previous audit rows.
`/me/password` changes the current user's password after verifying the current password.

## Markers

```text
GET /api/markers
```

Returns the supported marker catalog and aliases used by the parser.

## Reports

```text
POST   /api/reports
GET    /api/reports
GET    /api/reports/{report_id}
GET    /api/reports/{report_id}/status
POST   /api/reports/{report_id}/retry
GET    /api/reports/{report_id}/summary
GET    /api/reports/{report_id}/export
GET    /api/reports/{report_id}/download
DELETE /api/reports/{report_id}
GET    /api/reports/trends
GET    /api/reports/trends/{marker_name}
```

`/summary` returns a patient-friendly JSON summary. `/export` returns an educational PDF summary and records an audit event.

Reports include a processing status and optional `processing_error`. Lab results include `confidence_score` from the parser.

`/retry` reprocesses the stored encrypted report file and records an audit event.

`/download` returns the original decrypted report file for the owning user and records an audit event.

## Deep Health

```text
GET /api/health/deep
```

Returns database, storage, OCR, and AI-provider readiness.

## Current Upload Behavior

Supported:

- PDF with selectable text
- Scanned PDF when Tesseract OCR is installed
- JPG, PNG, WEBP when Tesseract OCR is installed

The current implementation returns `422` for scanned/image reports if the Tesseract system binary is missing or not configured.
