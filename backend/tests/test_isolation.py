"""Multi-user data isolation: user B must never see or modify user A's data."""
from datetime import date

from django.test import TestCase

from apps.budgets.models import Budget
from apps.savings.models import SavingsGoal

from .base import account, cat, client_for, make_user, txn


class IsolationTests(TestCase):
    def setUp(self):
        self.a, self.b = make_user("a@example.com"), make_user("b@example.com")
        self.ca, self.cb = client_for(self.a), client_for(self.b)
        self.acc_a = account(self.a, "A-acc", "100")
        self.t_a = txn(self.a, self.acc_a, "expense", 50, cat(self.a, "Food"))
        self.goal_a = SavingsGoal.objects.create(user=self.a, name="Secret", target_amount=100)
        self.budget_a = Budget.objects.create(user=self.a, month=date.today().replace(day=1), category=cat(self.a, "Food"), amount=100)

    def test_list_endpoints_are_scoped(self):
        self.assertEqual(self.cb.get("/api/transactions/").json()["count"], 0)
        self.assertEqual(self.cb.get("/api/accounts/").json(), [])
        self.assertEqual(self.cb.get("/api/goals/").json(), [])
        self.assertEqual(self.cb.get("/api/budgets/").json(), [])

    def test_detail_endpoints_404(self):
        for url in [f"/api/transactions/{self.t_a.id}/", f"/api/accounts/{self.acc_a.id}/", f"/api/goals/{self.goal_a.id}/",
                    f"/api/budgets/{self.budget_a.id}/", f"/api/goals/{self.goal_a.id}/contributions/"]:
            self.assertEqual(self.cb.get(url).status_code, 404, url)
        self.assertEqual(self.cb.delete(f"/api/transactions/{self.t_a.id}/").status_code, 404)
        self.assertEqual(self.cb.patch(f"/api/transactions/{self.t_a.id}/", {"amount": "1"}).status_code, 404)

    def test_cannot_reference_other_users_objects(self):
        acc_b = account(self.b, "B-acc")
        r = self.cb.post("/api/transactions/", {"type": "expense", "amount": "5", "account": self.acc_a.id,
                                               "category": cat(self.b, "Food").id, "date": str(date.today())})
        self.assertEqual(r.status_code, 400)
        r = self.cb.post("/api/transactions/", {"type": "expense", "amount": "5", "account": acc_b.id,
                                               "category": cat(self.a, "Food").id, "date": str(date.today())})
        self.assertEqual(r.status_code, 400)

    def test_dashboard_and_ai_only_use_own_data(self):
        s = self.cb.get("/api/dashboard/summary/?period=year").json()
        self.assertEqual(s["expense"], "0.00" if isinstance(s["expense"], str) else 0)
        r = self.cb.post("/api/ai/chat/", {"message": "How much did I spend this year?"}).json()
        self.assertEqual(float(r["data"]["expense"]), 0.0)
        self.assertEqual(self.cb.get("/api/reports/export/?file_format=csv&scope=transactions").content.decode().count("\n"), 1)
