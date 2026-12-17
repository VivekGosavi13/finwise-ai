# API overview

Base URL `/api`. JSON in/out, `Authorization: Bearer <access>`. Full interactive reference: `/api/docs/`; machine-readable: `docs/openapi.yaml`.
Money values are strings (`"12.50"`). Errors: `{"error": {"code", "message", "details"}}`. Lists are paginated (`?page=&page_size=` ≤ 100) except small reference lists.

| Group | Endpoints |
|---|---|
| Auth | `POST auth/register/ · login/ · refresh/ · logout/ · change-password/ · password-reset/ · password-reset/confirm/` · `GET/PATCH/DELETE auth/me/` · `GET auth/avatar/ · auth/export/` |
| Dashboard | `GET dashboard/summary/?period=month|quarter|year|custom&start=&end=` · `GET dashboard/analytics/` |
| Transactions | `GET/POST transactions/` · `GET/PUT/PATCH/DELETE transactions/{id}/` · `GET transactions/summary/` · `GET transactions/{id}/receipt/` · `GET transactions/suggest-category/` · `POST transactions/import/` (multipart, `dry_run`) |
| Filters | `search, type, category, account, date_from, date_to, amount_min, amount_max, payment_method, ordering` |
| Accounts | CRUD `accounts/` · `POST accounts/{id}/archive/ · unarchive/` |
| Categories | CRUD `categories/` (`DELETE ?reassign_to=id`) |
| Budgets | CRUD `budgets/` · `GET budgets/status/?month=YYYY-MM · recommendations/` · `POST budgets/bulk/ · copy-previous/` |
| Goals | CRUD `goals/` · `GET/POST goals/{id}/contributions/` · `DELETE goals/{id}/contributions/{cid}/` |
| Recurring | CRUD `recurring/` · `POST recurring/{id}/pause/ · resume/` · `POST recurring/process/` · `GET recurring/upcoming/` · `GET subscriptions/` |
| Analytics | `GET analytics/health-score/ · emergency-fund/ · anomalies/ · calendar/` |
| Reports | `GET reports/monthly/ · yearly/` · `GET reports/export/?file_format=csv|pdf&scope=transactions|monthly|yearly` |
| AI | `GET ai/status/ · ai/insights/` · `POST ai/chat/ {message}` · `GET/POST ai/monthly-summary/ {month}` |
| Notifications | `GET notifications/` · `PATCH notifications/{id}/` · `POST notifications/refresh/ · mark-all-read/` · `DELETE notifications/clear/` |

Rate limits (configurable): auth 10/min, AI 20/min, import/export 30/min, authenticated 600/min, anonymous 60/min. Exceeding returns `429`.
