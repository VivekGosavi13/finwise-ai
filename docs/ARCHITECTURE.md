# Architecture

![Architecture](architecture/architecture.png)

## Layers
- **React SPA** — pages compose reusable UI (`components/ui.jsx`), charts (`charts/Charts.jsx`), contexts (Auth, Theme, Toast) and an Axios client that attaches the JWT and transparently refreshes it once on 401.
- **DRF API** — thin viewsets/serializers. Business logic lives in `services.py` modules (`finance`, `budgets`, `savings`, `analytics`, `notifications`, `ai_assistant/chat.py`) so it is reused by API, AI, reports and notifications — no duplicated calculations.
- **PostgreSQL** — decimal money, CHECK/UNIQUE constraints, composite indexes.

## Key design decisions
| Decision | Rationale |
|---|---|
| Balances are *derived* (opening + income − expense ± transfers), never stored | Cannot drift; edits/deletes are always consistent |
| Transfers are a transaction type with `to_account` | Moving money never changes net worth nor appears as income/expense |
| Goal contributions are separate allocations | Savings is not counted as spending twice |
| Recurring uses `run_count` + anchor start date + `UNIQUE(recurring,date)` | No day-of-month drift (31 Jan → 28 Feb → 31 Mar) and no duplicates even under concurrency |
| Partial months are never compared with full months | Health score / summaries use the last complete month; insights compare like-for-like days |
| Money serialised as strings | No floating-point rounding in JSON |
| Files served via authenticated endpoints | A guessed URL can never leak a receipt |
| AI = planner + deterministic tools + optional narrator + validator | Accuracy and privacy first; works with no provider |

## Health score (transparent)
Weighted average of: savings rate (30%, full marks at ≥20%), emergency fund (25%, full at ≥6 months), budget adherence (20%), spending trend vs 3-month average (15%), goal progress (10%). Components without data are omitted and weights re-normalised; the UI shows each component, weight and explanation.

## Unusual-transaction detection
For each recent expense: baseline = the user's other expenses in the same category over ~13 months (leave-one-out, ≥5 samples). Flag if amount > max(mean + 2.5σ, 2 × median). Presented as "worth reviewing".
