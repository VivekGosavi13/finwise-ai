"""Business logic for accounts, categories, transactions and recurrence (kept out of views/serializers)."""
import csv
import io
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta
from decimal import Decimal, InvalidOperation

from django.conf import settings
from django.db import transaction as db_tx
from django.db.models import Count, Sum

from apps.core.utils import add_months, q

from .models import Account, Category, RecurringTransaction, Transaction, normalize_description

DEFAULT_EXPENSE = [
    ("Food", "utensils", "#F97316"), ("Groceries", "shopping-basket", "#84CC16"),
    ("Transportation", "car", "#38BDF8"), ("Shopping", "shopping-bag", "#EC4899"),
    ("Entertainment", "film", "#A855F7"), ("Healthcare", "heart-pulse", "#EF4444"),
    ("Education", "graduation-cap", "#6366F1"), ("Rent", "home", "#FFB627"),
    ("Utilities", "zap", "#EAB308"), ("Travel", "plane", "#14B8A6"),
    ("Subscriptions", "repeat", "#8B5CF6"), ("Other", "tag", "#94A3B8"),
]
DEFAULT_INCOME = [
    ("Salary", "briefcase", "#22C55E"), ("Freelancing", "laptop", "#10B981"), ("Business", "store", "#06B6D4"),
    ("Investments", "trending-up", "#3B82F6"), ("Gifts", "gift", "#F472B6"), ("Other", "tag", "#94A3B8"),
]

# Keywords used for smart categorisation, keyed by default category name.
KEYWORDS = {
    "Food": ["restaurant", "cafe", "coffee", "starbucks", "pizza", "burger", "swiggy", "zomato", "doordash",
             "ubereats", "dinner", "lunch", "breakfast", "bar ", "bakery", "mcdonald", "kfc"],
    "Groceries": ["grocery", "groceries", "supermarket", "walmart", "costco", "aldi", "bigbasket", "market",
                  "vegetable", "dmart", "tesco"],
    "Transportation": ["uber", "lyft", "ola", "taxi", "fuel", "petrol", "gas station", "metro", "bus", "train",
                       "parking", "toll"],
    "Shopping": ["amazon", "flipkart", "mall", "clothes", "shoes", "ebay", "store", "myntra"],
    "Entertainment": ["cinema", "movie", "concert", "game", "steam", "playstation", "theatre"],
    "Healthcare": ["pharmacy", "doctor", "hospital", "clinic", "dental", "medicine", "insurance"],
    "Education": ["tuition", "course", "udemy", "coursera", "school", "college", "book"],
    "Rent": ["rent", "landlord", "lease"],
    "Utilities": ["electric", "water bill", "internet", "broadband", "wifi", "phone bill", "mobile recharge", "gas bill"],
    "Travel": ["hotel", "airbnb", "flight", "airline", "booking.com", "resort"],
    "Subscriptions": ["netflix", "spotify", "prime", "subscription", "hulu", "disney", "youtube premium", "icloud"],
    "Salary": ["salary", "payroll", "paycheck", "wages"],
    "Freelancing": ["freelance", "invoice", "client payment"],
    "Investments": ["dividend", "interest", "mutual fund", "stock"],
    "Gifts": ["gift"],
}


def create_default_categories(user):
    rows = [Category(user=user, name=n, type="expense", icon=i, color=c, is_default=True) for n, i, c in DEFAULT_EXPENSE]
    rows += [Category(user=user, name=n, type="income", icon=i, color=c, is_default=True) for n, i, c in DEFAULT_INCOME]
    Category.objects.bulk_create(rows, ignore_conflicts=True)


# ---------------------------------------------------------------- balances
def account_balances(user, as_of=None):
    """Return {account_id: Decimal}. balance = opening + income - expense - transfers_out + transfers_in."""
    txns = Transaction.objects.filter(user=user)
    if as_of:
        txns = txns.filter(date__lte=as_of)
    bal = {a.id: Decimal(a.opening_balance) for a in Account.objects.filter(user=user)}
    for row in txns.exclude(type="transfer").values("account_id", "type").annotate(s=Sum("amount")):
        bal[row["account_id"]] += row["s"] if row["type"] == "income" else -row["s"]
    for row in txns.filter(type="transfer").values("account_id").annotate(s=Sum("amount")):
        bal[row["account_id"]] -= row["s"]
    for row in txns.filter(type="transfer").values("to_account_id").annotate(s=Sum("amount")):
        bal[row["to_account_id"]] += row["s"]
    return {k: q(v) for k, v in bal.items()}


def total_balance(user):
    balances = account_balances(user)
    active = Account.objects.filter(user=user, is_archived=False).values_list("id", flat=True)
    return q(sum((balances[i] for i in active), Decimal("0")))


# ---------------------------------------------------------------- categorisation
def suggest_category(user, description, txn_type="expense"):
    """History first (most-used category for the same description), then keyword rules."""
    norm = normalize_description(description)
    if not norm:
        return None
    hist = (Transaction.objects.filter(user=user, type=txn_type, category__isnull=False)
            .filter(description__icontains=norm.split(" ")[0]))
    counts = Counter()
    for t in hist.select_related("category")[:300]:
        if normalize_description(t.description) == norm:
            counts[t.category_id] += 1
    if counts:
        return Category.objects.filter(user=user, pk=counts.most_common(1)[0][0]).first()
    padded = f" {norm} "
    cats = {c.name: c for c in Category.objects.filter(user=user, type=txn_type)}
    for name, words in KEYWORDS.items():
        if name in cats and any(w in padded or w.strip() in norm for w in words):
            return cats[name]
    for name, cat in cats.items():  # category name appears in the description
        if name.lower() in norm and name.lower() != "other":
            return cat
    return None


# ---------------------------------------------------------------- recurrence
def occurrence(start, frequency, n):
    if frequency == "daily":
        return start + timedelta(days=n)
    if frequency == "weekly":
        return start + timedelta(weeks=n)
    if frequency == "monthly":
        return add_months(start, n)
    return add_months(start, 12 * n)


def recompute_schedule(r, today=None):
    """Position next_run_date after the last generated occurrence (used after create/edit)."""
    n = 0
    if r.last_generated:
        while occurrence(r.start_date, r.frequency, n) <= r.last_generated and n < 20000:
            n += 1
    r.run_count = n
    nxt = occurrence(r.start_date, r.frequency, n)
    r.next_run_date = None if (r.end_date and nxt > r.end_date) else nxt
    if r.next_run_date is None:
        r.is_active = False


def generate_due_transactions(user=None, today=None):
    """Create every due occurrence exactly once. Idempotent thanks to the (recurring, date) unique constraint."""
    today = today or date.today()
    qs = RecurringTransaction.objects.filter(is_active=True, next_run_date__isnull=False, next_run_date__lte=today)
    if user is not None:
        qs = qs.filter(user=user)
    created = 0
    for rid in list(qs.values_list("id", flat=True)):
        with db_tx.atomic():
            r = RecurringTransaction.objects.select_for_update().get(pk=rid)
            guard = 0
            while r.is_active and r.next_run_date and r.next_run_date <= today and guard < 1000:
                guard += 1
                _, was_created = Transaction.objects.get_or_create(
                    recurring=r, date=r.next_run_date,
                    defaults=dict(user=r.user, type=r.type, amount=r.amount, account=r.account,
                                  category=r.category, description=r.description, payment_method="other",
                                  notes="Auto-generated from recurring schedule"))
                created += int(was_created)
                r.last_generated = r.next_run_date
                r.run_count += 1
                nxt = occurrence(r.start_date, r.frequency, r.run_count)
                if r.end_date and nxt > r.end_date:
                    r.next_run_date, r.is_active = None, False
                else:
                    r.next_run_date = nxt
            r.save()
    return created


def resume_recurring(r, today=None):
    """Resuming skips occurrences missed while paused."""
    today = today or date.today()
    r.is_active = True
    n = r.run_count
    while occurrence(r.start_date, r.frequency, n) < today and n < 20000:
        n += 1
    r.run_count = n
    nxt = occurrence(r.start_date, r.frequency, n)
    if r.end_date and nxt > r.end_date:
        r.next_run_date, r.is_active = None, False
    else:
        r.next_run_date = nxt
    r.save()


def upcoming_occurrences(user, days=14, today=None):
    today = today or date.today()
    horizon = today + timedelta(days=days)
    items = []
    for r in RecurringTransaction.objects.filter(user=user, is_active=True, next_run_date__isnull=False).select_related("category", "account"):
        n = r.run_count
        while len(items) < 500:
            d = occurrence(r.start_date, r.frequency, n)
            if d > horizon or (r.end_date and d > r.end_date):
                break
            if d >= today:
                items.append({"recurring_id": r.id, "date": d, "description": r.description, "amount": r.amount,
                              "type": r.type, "category": r.category.name, "account": r.account.name,
                              "is_subscription": r.is_subscription})
            n += 1
    return sorted(items, key=lambda x: x["date"])


def monthly_equivalent(amount, frequency):
    factor = {"daily": Decimal("30.4375"), "weekly": Decimal("4.348"), "monthly": Decimal(1), "yearly": Decimal(1) / 12}
    return q(Decimal(amount) * factor[frequency])


# ---------------------------------------------------------------- CSV import
def _parse_date(value):
    value = (value or "").strip()
    for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%m/%d/%Y", "%d-%m-%Y", "%Y/%m/%d", "%d %b %Y"):
        try:
            return datetime.strptime(value, fmt).date()
        except ValueError:
            continue
    raise ValueError(f"Unrecognised date '{value}' (use YYYY-MM-DD)")


def _parse_amount(value):
    cleaned = (value or "").replace(",", "").replace("$", "").replace("₹", "").replace("€", "").replace("£", "").strip()
    if cleaned.startswith("(") and cleaned.endswith(")"):
        cleaned = "-" + cleaned[1:-1]
    try:
        return Decimal(cleaned)
    except InvalidOperation:
        raise ValueError(f"Invalid amount '{value}'")


def import_csv(user, file_bytes, default_account, dry_run=False, allow_duplicates=False):
    """Import transactions. Columns: date, amount, description, [type, category, account, payment_method, notes].
    Duplicates (same account/date/amount/type/description) already in the DB are skipped."""
    try:
        text = file_bytes.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise ValueError("File must be UTF-8 encoded CSV.")
    reader = csv.DictReader(io.StringIO(text))
    if not reader.fieldnames:
        raise ValueError("CSV has no header row.")
    fields = {f.strip().lower(): f for f in reader.fieldnames if f}
    for required in ("date", "amount"):
        if required not in fields:
            raise ValueError(f"CSV is missing the required '{required}' column.")
    accounts = {a.name.lower(): a for a in Account.objects.filter(user=user, is_archived=False)}
    cats = {(c.type, c.name.lower()): c for c in Category.objects.filter(user=user)}
    existing = Counter(Transaction.objects.filter(user=user).values_list("fingerprint", flat=True))
    seen_in_file = Counter()
    valid, errors, duplicates, auto_cat = [], [], [], 0
    for i, row in enumerate(reader, start=2):
        if i - 1 > settings.MAX_IMPORT_ROWS:
            errors.append({"row": i, "error": f"Row limit of {settings.MAX_IMPORT_ROWS} exceeded."})
            break
        get = lambda k: (row.get(fields[k]) or "").strip() if k in fields else ""
        try:
            d = _parse_date(get("date"))
            amount = _parse_amount(get("amount"))
            if amount == 0:
                raise ValueError("Amount cannot be zero")
            ttype = get("type").lower()
            if not ttype:
                ttype = "expense" if amount < 0 else "income"  # no type column: sign decides
            elif ttype not in ("income", "expense"):
                raise ValueError("Type must be 'income' or 'expense'")
            amount = abs(amount)
            if amount >= Decimal("1e12"):
                raise ValueError("Amount too large")
            acc = accounts.get(get("account").lower()) if get("account") else default_account
            if acc is None:
                raise ValueError(f"Unknown account '{get('account')}'")
            desc = get("description")[:200]
            cat = cats.get((ttype, get("category").lower())) if get("category") else None
            if get("category") and cat is None:
                raise ValueError(f"Unknown {ttype} category '{get('category')}'")
            if cat is None:
                cat = suggest_category(user, desc, ttype)
                auto_cat += int(cat is not None)
            if cat is None:
                cat = cats.get((ttype, "other"))
            t = Transaction(user=user, type=ttype, amount=q(amount), account=acc, category=cat, date=d, description=desc,
                            payment_method=(get("payment_method") if get("payment_method") in dict(Transaction.METHODS) else "other"),
                            notes=get("notes"))
            fp = t.compute_fingerprint()
            seen_in_file[fp] += 1
            if not allow_duplicates and seen_in_file[fp] <= existing[fp]:
                duplicates.append({"row": i, "description": desc, "amount": str(t.amount), "date": str(d)})
                continue
            valid.append(t)
        except ValueError as exc:
            errors.append({"row": i, "error": str(exc)})
    if not dry_run and valid:
        with db_tx.atomic():
            for t in valid:
                t.save()
    return {"dry_run": dry_run, "created": len(valid), "duplicates": len(duplicates), "duplicate_rows": duplicates[:50],
            "errors": errors[:100], "error_count": len(errors), "auto_categorized": auto_cat,
            "preview": [{"date": str(t.date), "description": t.description, "amount": str(t.amount), "type": t.type,
                         "category": t.category.name if t.category else None, "account": t.account.name}
                        for t in valid[:10]]}
