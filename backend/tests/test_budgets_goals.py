from datetime import date, timedelta
from decimal import Decimal

from django.test import TestCase

from apps.core.utils import add_months, month_start
from apps.budgets import services as bsvc
from apps.budgets.models import Budget
from apps.savings.models import GoalContribution, SavingsGoal
from apps.savings.services import current_amount, goal_progress

from .base import account, cat, client_for, make_user, txn


class BudgetTests(TestCase):
    def setUp(self):
        self.u = make_user()
        self.c = client_for(self.u)
        self.acc = account(self.u)
        self.m = month_start(date.today())

    def test_status_thresholds(self):
        Budget.objects.create(user=self.u, month=self.m, category=cat(self.u, "Food"), amount=100)
        Budget.objects.create(user=self.u, month=self.m, category=None, amount=1000)
        txn(self.u, self.acc, "expense", 79, cat(self.u, "Food"))
        s = bsvc.budget_status(self.u, self.m)
        self.assertEqual(s["categories"][0]["status"], "ok")
        txn(self.u, self.acc, "expense", 2, cat(self.u, "Food"))
        self.assertEqual(bsvc.budget_status(self.u, self.m)["categories"][0]["status"], "warning")
        txn(self.u, self.acc, "expense", 30, cat(self.u, "Food"))
        s = bsvc.budget_status(self.u, self.m)
        self.assertEqual(s["categories"][0]["status"], "exceeded")
        self.assertEqual(s["categories"][0]["remaining"], Decimal("-11.00"))
        self.assertEqual(s["overall"]["spent"], Decimal("111.00"))

    def test_unique_and_validation(self):
        payload = {"month": str(self.m), "category": cat(self.u, "Food").id, "amount": "100"}
        self.assertEqual(self.c.post("/api/budgets/", payload).status_code, 201)
        self.assertEqual(self.c.post("/api/budgets/", payload).status_code, 400)
        self.assertEqual(self.c.post("/api/budgets/", {**payload, "category": cat(self.u, "Salary", "income").id}).status_code, 400)
        self.assertEqual(self.c.post("/api/budgets/", {"month": str(self.m), "amount": "-5"}).status_code, 400)
        self.assertEqual(self.c.post("/api/budgets/", {"month": str(self.m), "amount": "500"}).status_code, 201)  # overall
        self.assertEqual(self.c.post("/api/budgets/", {"month": str(self.m), "amount": "600"}).status_code, 400)

    def test_recommendations_and_bulk_upsert(self):
        for i in (1, 2, 3):
            txn(self.u, self.acc, "expense", 200, cat(self.u, "Food"), add_months(self.m, -i).replace(day=5))
        rec = self.c.get("/api/budgets/recommendations/").json()
        self.assertEqual(rec["basis_months"], 3)
        self.assertEqual(rec["items"][0]["category_name"], "Food")
        self.assertEqual(Decimal(rec["items"][0]["average_monthly"]), Decimal("200.00"))
        self.assertEqual(Decimal(rec["items"][0]["suggested"]), Decimal("190"))
        r = self.c.post("/api/budgets/bulk/", {"month": f"{self.m:%Y-%m}", "items": [{"category": cat(self.u, "Food").id, "amount": 190}]})
        self.assertEqual(r.status_code, 200, r.content)
        self.c.post("/api/budgets/bulk/", {"month": f"{self.m:%Y-%m}", "items": [{"category": cat(self.u, "Food").id, "amount": 250}]})
        self.assertEqual(Budget.objects.filter(user=self.u).count(), 1)
        self.assertEqual(Budget.objects.get(user=self.u).amount, Decimal("250.00"))

    def test_no_history_no_recommendations(self):
        self.assertEqual(self.c.get("/api/budgets/recommendations/").json()["items"], [])


class GoalTests(TestCase):
    def setUp(self):
        self.u = make_user()
        self.c = client_for(self.u)

    def test_contributions_and_progress_do_not_touch_expenses(self):
        acc = account(self.u, opening="1000")
        g = self.c.post("/api/goals/", {"name": "Laptop", "target_amount": "1000", "target_date": str(date.today() + timedelta(days=200))}).json()
        r = self.c.post(f"/api/goals/{g['id']}/contributions/", {"kind": "deposit", "amount": "250", "date": str(date.today())})
        self.assertEqual(r.status_code, 201)
        self.assertEqual(r.json()["goal"]["progress"]["percent"], 25.0)
        from apps.finance.services import total_balance
        from apps.analytics.services import totals
        self.assertEqual(total_balance(self.u), Decimal("1000.00"))  # unchanged
        self.assertEqual(totals(self.u, date(2000, 1, 1), date(2100, 1, 1))["expense"], Decimal("0.00"))

    def test_withdrawal_cannot_exceed_saved(self):
        g = SavingsGoal.objects.create(user=self.u, name="G", target_amount=100)
        GoalContribution.objects.create(goal=g, amount=30, date=date.today())
        r = self.c.post(f"/api/goals/{g.id}/contributions/", {"kind": "withdrawal", "amount": "50", "date": str(date.today())})
        self.assertEqual(r.status_code, 400)
        self.assertEqual(self.c.post(f"/api/goals/{g.id}/contributions/", {"kind": "withdrawal", "amount": "10", "date": str(date.today())}).status_code, 201)
        self.assertEqual(current_amount(g), Decimal("20.00"))

    def test_delete_contribution_and_validation(self):
        g = SavingsGoal.objects.create(user=self.u, name="G", target_amount=100)
        c = GoalContribution.objects.create(goal=g, amount=30, date=date.today())
        self.assertEqual(self.c.post(f"/api/goals/{g.id}/contributions/", {"kind": "deposit", "amount": "-1", "date": str(date.today())}).status_code, 400)
        self.assertEqual(self.c.delete(f"/api/goals/{g.id}/contributions/{c.id}/").status_code, 200)
        self.assertEqual(current_amount(g), Decimal("0.00"))
        self.assertEqual(self.c.post("/api/goals/", {"name": "x", "target_amount": "0"}).status_code, 400)

    def test_estimated_completion(self):
        g = SavingsGoal.objects.create(user=self.u, name="G", target_amount=1000)
        for i in range(3):
            GoalContribution.objects.create(goal=g, amount=100, date=date.today() - timedelta(days=60 - 30 * i))
        p = goal_progress(g)
        self.assertEqual(p["current_amount"], Decimal("300.00"))
        self.assertIsNotNone(p["estimated_completion"])
        self.assertGreater(p["estimated_completion"], date.today())
        g2 = SavingsGoal.objects.create(user=self.u, name="Empty", target_amount=10)
        self.assertIsNone(goal_progress(g2)["estimated_completion"])
