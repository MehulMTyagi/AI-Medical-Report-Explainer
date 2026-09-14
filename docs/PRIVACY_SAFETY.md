# Privacy And Safety

LabLens AI handles sensitive medical report data and is designed as an educational tool only.

## Product Boundary

LabLens AI can:

- Explain lab markers in simple language
- Compare values against report reference ranges
- Show trends across stored reports
- Generate doctor questions
- Export educational summaries

LabLens AI must not:

- Diagnose disease
- Prescribe medicine
- Tell users to stop or start medication
- Replace a licensed medical professional

## Data Controls

Users can:

- Change their password through `POST /api/auth/me/password`
- Export account/report metadata through `GET /api/auth/me/export`
- Download their original report through `GET /api/reports/{report_id}/download`
- Delete individual reports
- Delete their account through `DELETE /api/auth/me`

Account deletion deletes stored report files, deletes user/report rows, and anonymizes previous audit rows.

## Storage

Reports are encrypted before being written to local storage or S3-compatible storage. Extracted report text is encrypted before database storage.

Production should use private object storage, signed access patterns where downloads are added, managed secrets, encrypted backups, and HTTPS.

## Auditability

Sensitive actions are audit logged with request ids:

- registration
- login
- password change
- report upload
- report export
- original report download
- report retry
- report deletion
- account export
- account deletion
