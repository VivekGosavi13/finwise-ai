from datetime import date, timedelta
from decimal import Decimal

from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import IntegrityError, transaction
from django.test import TestCase, override_settings

from apps.finance import services
from apps.finance.models import Account, RecurringTransaction, Transaction

from .base import account, cat, client_for, make_user, txn


class AccountBalanceTests(TestCase):
    def test_balance_logic_with_transfers_and_credit_card(self):
        u = make_user()
        chk, sav, card = account(u, "Chk", "1000"), account(u, "Sav", "500", "savings"), account(u, "Card", "0", "credit_card")
        txn(u, chk, "income", 2000, cat(u, "Salary", "income"))
        txn(u, chk, "expense", 300, cat(u, "Rent"))
        txn(u, card, "expense", 120.50, cat(u, "Food"))
        txn(u, chk, "transfer", 400, to_account=sav)
        txn(u, chk, "transfer", 100, to_account=card)  # pay card
        b = services.account_balances(u)
        self.assertEqual(b[chk.id], Decimal("2200.00"))   # 1000+2000-300-400-100
        self.assertEqual(b[sav.id], Decimal("900.00"))    # 500+400
        self.assertEqual(b[card.id], Decimal("-20.50"))   # -120.50 + 100
        # transfers must not change net worth
        self.assertEqual(sum(b.values()), Decimal("1000") + Decimal("500") + 2000 - 300 - Decimal("120.50"))

    def test_zero_transactions(self):
        u = make_user()
        a = account(u, "A", "250")
        self.assertEqual(services.total_balance(u), Decimal("250.00"))
        self.assertEqual(services.account_balances(u)[a.id], Decimal("250.00"))


class TransactionApiTests(TestCase):
    def setUp(self):
        self.u = make_user()
        self.c = client_for(self.u)
        self.acc = account(self.u)

    def payload(self, **kw):
        base = {"type": "expense", "amount": "25.50", "account": self.acc.id, "category": cat(self.u, "Food").id,
                "date": str(date.today()), "description": "Lunch"}
        base.update(kw)
        return base

    def test_crud(self):
        r = self.c.post("/api/transactions/", self.payload())
        self.assertEqual(r.status_code, 201, r.content)
        tid = r.json()["id"]
        self.assertEqual(self.c.patch(f"/api/transactions/{tid}/", {"amount": "30.00"}).json()["amount"], "30.00")
        self.assertEqual(self.c.get(f"/api/transactions/{tid}/").json()["category_name"], "Food")
        self.assertEqual(self.c.delete(f"/api/transactions/{tid}/").status_code, 204)

    def test_rejects_invalid_amounts_and_dates(self):
        for amount in ["-5", "0", "abc"]:
            self.assertEqual(self.c.post("/api/transactions/", self.payload(amount=amount)).status_code, 400, amount)
        self.assertEqual(self.c.post("/api/transactions/", self.payload(date="2026-02-31")).status_code, 400)
        self.assertEqual(self.c.post("/api/transactions/", self.payload(date="1800-01-01")).status_code, 400)

    def test_category_must_match_type(self):
        r = self.c.post("/api/transactions/", self.payload(category=cat(self.u, "Salary", "income").id))
        self.assertEqual(r.status_code, 400)

    def test_transfer_rules(self):
        other = account(self.u, "Other")
        ok = self.c.post("/api/transactions/", {"type": "transfer", "amount": "10", "account": self.acc.id, "to_account": other.id, "date": str(date.today())})
        self.assertEqual(ok.status_code, 201, ok.content)
        same = self.c.post("/api/transactions/", {"type": "transfer", "amount": "10", "account": self.acc.id, "to_account": self.acc.id, "date": str(date.today())})
        self.assertEqual(same.status_code, 400)

    def test_db_constraint_blocks_non_positive_amount(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            Transaction.objects.create(user=self.u, type="expense", amount=Decimal("-1"), account=self.acc, category=cat(self.u, "Food"), date=date.today())

    def test_filters_search_sort_pagination(self):
        for i in range(25):
            txn(self.u, self.acc, "expense", i + 1, cat(self.u, "Food"), date.today() - timedelta(days=i), f"item {i}")
        txn(self.u, self.acc, "income", 500, cat(self.u, "Salary", "income"), desc="pay")
        r = self.c.get("/api/transactions/?type=expense&ordering=-amount&page_size=10").json()
        self.assertEqual(r["count"], 25)
        self.assertEqual(len(r["results"]), 10)
        self.assertEqual(r["results"][0]["amount"], "25.00")
        self.assertEqual(self.c.get("/api/transactions/?search=pay").json()["count"], 1)
        d = (date.today() - timedelta(days=2)).isoformat()
        self.assertEqual(self.c.get(f"/api/transactions/?date_from={d}&type=expense").json()["count"], 3)
        s = self.c.get("/api/transactions/summary/?type=expense").json()
        self.assertEqual(Decimal(s["expense"]), Decimal("325.00"))

    def test_receipt_validation_and_authenticated_download(self):
        bad = SimpleUploadedFile("evil.pdf", b"<html>not a pdf</html>", content_type="application/pdf")
        self.assertEqual(self.c.post("/api/transactions/", {**self.payload(), "receipt": bad}, format="multipart").status_code, 400)
        exe = SimpleUploadedFile("evil.exe", b"MZ....", content_type="application/octet-stream")
        self.assertEqual(self.c.post("/api/transactions/", {**self.payload(), "receipt": exe}, format="multipart").status_code, 400)
        good = SimpleUploadedFile("r.pdf", b"%PDF-1.4 test", content_type="application/pdf")
        with self.settings(MEDIA_ROOT="/tmp/finwise-test-media"):
            r = self.c.post("/api/transactions/", {**self.payload(), "receipt": good}, format="multipart")
            self.assertEqual(r.status_code, 201, r.content)
            tid = r.json()["id"]
            self.assertTrue(r.json()["has_receipt"])
            self.assertEqual(self.c.get(f"/api/transactions/{tid}/receipt/").status_code, 200)
            self.c.force_authenticate(None)
            self.assertEqual(self.c.get(f"/api/transactions/{tid}/receipt/").status_code, 401)


class CsvImportTests(TestCase):
    def setUp(self):
        self.u = make_user()
        self.c = client_for(self.u)
        self.acc = account(self.u)

    def upload(self, text, **extra):
        f = SimpleUploadedFile("t.csv", text.encode(), content_type="text/csv")
        return self.c.post("/api/transactions/import/", {"file": f, "account": self.acc.id, **extra}, format="multipart")

    def test_import_dry_run_then_real_then_duplicates_skipped(self):
        csv = "date,amount,description,category\n2026-01-05,-12.50,Starbucks coffee,\n2026-01-06,3000,Salary payroll,\n2026-01-07,-80,Weekly groceries,Groceries\n"
        r = self.upload(csv, dry_run="true")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()["created"], 3)
        self.assertEqual(Transaction.objects.count(), 0)
        r = self.upload(csv)
        self.assertEqual(r.status_code, 201, r.content)
        self.assertEqual(Transaction.objects.count(), 3)
        self.assertEqual(Transaction.objects.get(description="Starbucks coffee").category.name, "Food")  # auto-categorised
        again = self.upload(csv).json()
        self.assertEqual(again["created"], 0)
        self.assertEqual(again["duplicates"], 3)
        self.assertEqual(Transaction.objects.count(), 3)

    def test_bad_rows_reported(self):
        r = self.upload("date,amount,description\nnot-a-date,5,x\n2026-01-01,abc,y\n2026-01-01,0,z\n2026-01-02,-5,ok\n").json()
        self.assertEqual(r["created"], 1)
        self.assertEqual(r["error_count"], 3)

    def test_missing_columns_and_wrong_type(self):
        self.assertEqual(self.upload("foo,bar\n1,2\n").status_code, 400)
        f = SimpleUploadedFile("t.txt", b"a", content_type="text/plain")
        self.assertEqual(self.c.post("/api/transactions/import/", {"file": f}, format="multipart").status_code, 400)


class RecurringTests(TestCase):
    def setUp(self):
        self.u = make_user()
        self.c = client_for(self.u)
        self.acc = account(self.u)

    def make(self, **kw):
        data = {"type": "expense", "amount": "15.00", "account": self.acc.id, "category": cat(self.u, "Subscriptions").id,
                "description": "Netflix", "frequency": "monthly", "start_date": str(date.today() - timedelta(days=75)), "is_subscription": True}
        data.update(kw)
        return self.c.post("/api/recurring/", data)

    def test_backfills_due_occurrences_once(self):
        r = self.make()
        self.assertEqual(r.status_code, 201, r.content)
        n = Transaction.objects.filter(user=self.u, description="Netflix").count()
        self.assertGreaterEqual(n, 3)
        # running the generator repeatedly never duplicates
        for _ in range(3):
            services.generate_due_transactions(self.u)
        self.assertEqual(Transaction.objects.filter(user=self.u, description="Netflix").count(), n)
        dates = list(Transaction.objects.filter(user=self.u, description="Netflix").values_list("date", flat=True))
        self.assertEqual(len(dates), len(set(dates)))

    def test_db_prevents_duplicate_occurrence(self):
        r = RecurringTransaction.objects.get(pk=self.make().json()["id"])
        t = Transaction.objects.filter(recurring=r).first()
        with self.assertRaises(IntegrityError), transaction.atomic():
            Transaction.objects.create(user=self.u, type="expense", amount=Decimal("1"), account=self.acc, category=t.category, date=t.date, recurring=r)

    def test_month_end_anchor_does_not_drift(self):
        start = date(2026, 1, 31)
        self.assertEqual(services.occurrence(start, "monthly", 1), date(2026, 2, 28))
        self.assertEqual(services.occurrence(start, "monthly", 2), date(2026, 3, 31))

    def test_end_date_deactivates_and_validation(self):
        bad = self.make(end_date=str(date.today() - timedelta(days=200)))
        self.assertEqual(bad.status_code, 400)
        r = self.make(start_date=str(date.today() - timedelta(days=40)), end_date=str(date.today() - timedelta(days=5))).json()
        self.assertFalse(RecurringTransaction.objects.get(pk=r["id"]).is_active)

    def test_pause_resume_skips_missed(self):
        r = self.make(start_date=str(date.today()), frequency="daily").json()
        self.c.post(f"/api/recurring/{r['id']}/pause/")
        before = Transaction.objects.filter(recurring_id=r["id"]).count()
        rec = RecurringTransaction.objects.get(pk=r["id"])
        rec.run_count = 0
        rec.save()
        services.generate_due_transactions(self.u, date.today() + timedelta(days=5))
        self.assertEqual(Transaction.objects.filter(recurring_id=r["id"]).count(), before)  # paused: nothing generated
        self.assertEqual(self.c.post(f"/api/recurring/{r['id']}/resume/").status_code, 200)
        self.assertEqual(Transaction.objects.filter(recurring_id=r["id"], date__lt=date.today()).count(), 0)

    def test_weekly_and_yearly(self):
        s = date(2026, 2, 28)
        self.assertEqual(services.occurrence(s, "weekly", 2), date(2026, 3, 14))
        self.assertEqual(services.occurrence(date(2024, 2, 29), "yearly", 1), date(2025, 2, 28))


class CategoryAccountTests(TestCase):
    def setUp(self):
        self.u = make_user()
        self.c = client_for(self.u)
        self.acc = account(self.u)

    def test_custom_category_and_delete_with_reassign(self):
        r = self.c.post("/api/categories/", {"name": "Pets", "type": "expense", "icon": "tag", "color": "#112233"})
        self.assertEqual(r.status_code, 201)
        cid = r.json()["id"]
        self.assertEqual(self.c.post("/api/categories/", {"name": "pets", "type": "expense"}).status_code, 400)
        txn(self.u, self.acc, "expense", 10, cat(self.u, "Pets"))
        self.assertEqual(self.c.delete(f"/api/categories/{cid}/").status_code, 409)
        other = cat(self.u, "Other").id
        self.assertEqual(self.c.delete(f"/api/categories/{cid}/?reassign_to={other}").status_code, 204)
        self.assertEqual(Transaction.objects.filter(category_id=other).count(), 1)

    def test_default_category_cannot_be_deleted(self):
        self.assertEqual(self.c.delete(f"/api/categories/{cat(self.u, 'Food').id}/").status_code, 409)

    def test_account_with_transactions_must_be_archived(self):
        txn(self.u, self.acc, "expense", 5, cat(self.u, "Food"))
        self.assertEqual(self.c.delete(f"/api/accounts/{self.acc.id}/").status_code, 409)
        self.assertEqual(self.c.post(f"/api/accounts/{self.acc.id}/archive/").json()["is_archived"], True)
        r = self.c.post("/api/transactions/", {"type": "expense", "amount": "5", "account": self.acc.id, "category": cat(self.u, "Food").id, "date": str(date.today())})
        self.assertEqual(r.status_code, 400)

    def test_account_balance_in_api(self):
        a = self.c.post("/api/accounts/", {"name": "Wallet", "type": "wallet", "opening_balance": "40.00"}).json()
        self.assertEqual(a["balance"], "40.00")
