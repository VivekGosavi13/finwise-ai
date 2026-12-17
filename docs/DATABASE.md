# Database design

![ER diagram](database/er-diagram.png)  ([SVG](database/er-diagram.svg))

All money columns are `DECIMAL(14,2)`; all timestamps are timezone-aware; every user-owned table has a `user_id` FK with `ON DELETE CASCADE`
(deleting an account erases the user's data). Accounts/categories used by transactions are `PROTECT`ed.

## Relationships
- User 1—1 UserProfile; User 1—N Account, Category, Transaction, Budget, SavingsGoal, RecurringTransaction, FinancialInsight, Notification
- Account 1—N Transaction (source) and 1—N Transaction (`to_account`, transfers)
- Category 1—N Transaction / RecurringTransaction / Budget
- RecurringTransaction 1—N Transaction (generated occurrences)
- SavingsGoal 1—N GoalContribution

## Data dictionary
| Table | Column | Type | Notes |
|---|---|---|---|
| users_user | email | varchar unique | login identifier (lower-cased) |
| users_user | password | varchar | PBKDF2 hash |
| users_userprofile | currency, theme, avatar, low_balance_threshold, budget_warning_percent | | preferences |
| finance_account | name | varchar(80) | UNIQUE(user,name) |
| finance_account | type | enum | cash, savings, current, wallet, credit_card, investment |
| finance_account | opening_balance | decimal | may be negative (credit card) |
| finance_account | is_archived | bool | archived accounts keep history |
| finance_category | name, type | | UNIQUE(user,type,name); type income/expense |
| finance_category | icon, color, is_default | | defaults cannot be deleted |
| finance_transaction | type | enum | income / expense / transfer |
| finance_transaction | amount | decimal | CHECK > 0 |
| finance_transaction | account_id, to_account_id, category_id, recurring_id | FK | CHECK: transfer ⇔ to_account set and ≠ account |
| finance_transaction | date, description, payment_method, notes, receipt | | |
| finance_transaction | fingerprint | sha1 | duplicate detection for CSV import |
| finance_transaction | (recurring_id, date) | UNIQUE | one occurrence per schedule per date |
| finance_recurringtransaction | frequency, start_date, end_date, next_run_date, run_count, last_generated, is_active, is_subscription | | CHECK end ≥ start |
| budgets_budget | month, category_id (NULL = overall), amount | | UNIQUE(user,month,category) and UNIQUE(user,month) where category IS NULL; CHECK amount > 0 |
| savings_savingsgoal | name, target_amount, target_date, icon, color, is_archived | | CHECK target > 0 |
| savings_goalcontribution | goal_id, kind, amount, date, note | | deposit/withdrawal; CHECK amount > 0 |
| ai_assistant_financialinsight | kind, period, data, narrative, mode, provider | | UNIQUE(user,kind,period) |
| notifications_notification | kind, severity, title, message, link, key, is_read | | UNIQUE(user,key) prevents duplicates |

## Indexes
`(user,date)`, `(user,type,date)`, `(user,category,date)`, `(user,account)` on transactions; `(user,month)` on budgets; `(goal,date)` on contributions; `(user,is_read)` on notifications; `next_run_date` and `fingerprint`.

Migrations live in `backend/apps/*/migrations`; apply with `python manage.py migrate`.
