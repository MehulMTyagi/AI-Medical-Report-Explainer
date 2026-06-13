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
```

## Reports

```text
POST   /api/reports
GET    /api/reports
GET    /api/reports/{report_id}
DELETE /api/reports/{report_id}
GET    /api/reports/trends/{marker_name}
```

## Current Upload Behavior

Supported:

- PDF with selectable text
- Scanned PDF when Tesseract OCR is installed
- JPG, PNG, WEBP when Tesseract OCR is installed

The current implementation returns `422` for scanned/image reports if the Tesseract system binary is missing or not configured.
