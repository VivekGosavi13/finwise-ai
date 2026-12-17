from datetime import date, timedelta
from decimal import Decimal

from django.test import TestCase

from apps.analytics import services as an
from apps.core.utils import add_months, month_start
from apps.budgets.models import Budget

from .base import account, cat, client_for, make_user, txn


class DashboardTests(TestCase):
    def setUp(self):
        self.u = make_user()
        self.c = client_for(self.u)

    def test_empty_account(self):
        r = self.c.get("/api/dashboard/summary/")
        self.assertEqual(r.status_code, 200)
        d = r.json()
        self.assertFalse(d["has_data"])
        self.assertEqual(Decimal(d["income"]), 0)
        self.assertIsNone(d["savings_rate"])  # no division by zero
        self.assertEqual(d["recent_transactions"], [])
        self.assertIsNone(d["health"]["score"])

    def test_zero_income_savings_rate_is_none(self):
        a = account(self.u)
        txn(self.u, a, "expense", 40, cat(self.u, "Food"))
        t = an.totals(self.u, month_start(date.today()), date.today())
        self.assertIsNone(t["savings_rate"])
        self.assertEqual(t["savings"], Decimal("-40.00"))

    def test_totals_exclude_transfers_and_match_db(self):
        a, b = account(self.u, "A", "100"), account(self.u, "B", "0")
        txn(self.u, a, "income", 1000, cat(self.u, "Salary", "income"))
        txn(self.u, a, "expense", 250, cat(self.u, "Food"))
        txn(self.u, a, "transfer", 300, to_account=b)
        d = self.c.get("/api/dashboard/summary/?period=month").json()
        self.assertEqual(Decimal(d["income"]), Decimal("1000"))
        self.assertEqual(Decimal(d["expense"]), Decimal("250"))
        self.assertEqual(d["savings_rate"], 75.0)
        self.assertEqual(Decimal(d["total_balance"]), Decimal("850.00"))
        self.assertEqual(sum(Decimal(x["total"]) for x in d["category_breakdown"]), Decimal("250"))

    def test_ranges_and_invalid_params(self):
        a = account(self.u)
        txn(self.u, a, "expense", 10, cat(self.u, "Food"), date.today())
        txn(self.u, a, "expense", 20, cat(self.u, "Food"), date(date.today().year, 1, 1))
        yr = self.c.get("/api/dashboard/summary/?period=year").json()
        self.assertEqual(Decimal(yr["expense"]), Decimal("30"))
        self.assertEqual(self.c.get("/api/dashboard/summary/?period=custom").status_code, 400)
        self.assertEqual(self.c.get("/api/dashboard/summary/?period=custom&start=2026-05-01&end=2026-01-01").status_code, 400)
        self.assertEqual(self.c.get("/api/dashboard/summary/?period=custom&start=nope&end=2026-01-01").status_code, 400)

    def test_budget_exceeded_creates_notification_once(self):
        a = account(self.u)
        Budget.objects.create(user=self.u, month=month_start(date.today()), category=cat(self.u, "Food"), amount=50)
        txn(self.u, a, "expense", 60, cat(self.u, "Food"))
        self.c.get("/api/dashboard/summary/")
        self.c.get("/api/dashboard/summary/")
        n = self.c.get("/api/notifications/").json()["results"]
        self.assertEqual(len([x for x in n if x["kind"] == "budget_exceeded"]), 1)
        self.assertEqual(self.c.post("/api/notifications/mark-all-read/").status_code, 204)
        self.assertEqual(self.c.get("/api/notifications/unread-count/").json()["count"], 0)


class HealthAnomalyTests(TestCase):
    def setUp(self):
        self.u = make_user()
        self.a = account(self.u, opening="5000")

    def test_health_score_components_and_bounds(self):
        last = add_months(month_start(date.today()), -1)
        txn(self.u, self.a, "income", 4000, cat(self.u, "Salary", "income"), last.replace(day=2))
        txn(self.u, self.a, "expense", 2800, cat(self.u, "Rent"), last.replace(day=3))
        h = an.health_score(self.u)
        self.assertTrue(0 <= h["score"] <= 100)
        keys = {c["key"] for c in h["components"]}
        self.assertIn("savings_rate", keys)
        self.assertIn("emergency_fund", keys)
        self.assertEqual(sum(c["weight"] for c in h["components"]), 100 if sum(c["weight"] for c in h["components"]) in (99, 100, 101) else 100) 

    def test_anomaly_detection_flags_outlier_only(self):
        food = cat(self.u, "Food")
        for i in range(10):
            txn(self.u, self.a, "expense", 20 + (i % 3), food, date.today() - timedelta(days=100 + i * 7))
        txn(self.u, self.a, "expense", 21, food, date.today() - timedelta(days=3), "normal")
        big = txn(self.u, self.a, "expense", 400, food, date.today() - timedelta(days=2), "big")
        flagged = an.detect_anomalies(self.u)
        self.assertEqual([f["id"] for f in flagged], [big.id])

    def test_no_anomalies_without_history(self):
        txn(self.u, self.a, "expense", 9999, cat(self.u, "Food"))
        self.assertEqual(an.detect_anomalies(self.u), [])

    def test_recurring_detection(self):
        base = month_start(date.today())
        for i in range(1, 5):
            txn(self.u, self.a, "expense", 12.99, cat(self.u, "Subscriptions"), add_months(base, -i).replace(day=9), "StreamCo 123")
        found = an.detect_recurring_patterns(self.u)
        self.assertEqual(len(found), 1)
        self.assertEqual(found[0]["months_seen"], 4)

    def test_emergency_fund(self):
        base = month_start(date.today())
        for i in range(1, 4):
            txn(self.u, self.a, "expense", 1000, cat(self.u, "Rent"), add_months(base, -i).replace(day=1))
        ef = an.emergency_fund(self.u)
        self.assertEqual(ef["average_monthly_expense"], Decimal("1000.00"))
        self.assertEqual(ef["target_amount"], Decimal("6000.00"))


class ReportExportTests(TestCase):
    def setUp(self):
        self.u = make_user()
        self.c = client_for(self.u)
        a = account(self.u)
        txn(self.u, a, "income", 1000, cat(self.u, "Salary", "income"))
        txn(self.u, a, "expense", 100, cat(self.u, "Food"), desc="=HYPERLINK(\"http://evil\")")

    def test_reports(self):
        m = self.c.get("/api/reports/monthly/").json()
        self.assertEqual(Decimal(m["totals"]["expense"]), Decimal("100"))
        y = self.c.get("/api/reports/yearly/").json()
        self.assertEqual(len(y["periods"]), 12)
        self.assertEqual(self.c.get("/api/reports/yearly/?year=abc").status_code, 400)
        self.assertEqual(self.c.get("/api/reports/monthly/?month=2026-13").status_code, 400)

    def test_csv_is_formula_safe_and_pdf_valid(self):
        r = self.c.get("/api/reports/export/?file_format=csv&scope=transactions")
        self.assertEqual(r["Content-Type"].split(";")[0], "text/csv")
        self.assertIn("'=HYPERLINK", r.content.decode())
        p = self.c.get("/api/reports/export/?file_format=pdf&scope=monthly")
        self.assertEqual(p.content[:4], b"%PDF")
        self.assertEqual(self.c.get("/api/reports/export/?file_format=xml").status_code, 400)

    def test_calendar_and_subscriptions(self):
        self.assertEqual(self.c.get("/api/analytics/calendar/").status_code, 200)
        self.assertEqual(self.c.get("/api/subscriptions/").json()["monthly_total"], "0.00")
