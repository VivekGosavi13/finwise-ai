"""Create a clearly-labelled DEMO account with realistic sample data (only when you run this command)."""
import random
from datetime import date, timedelta
from decimal import Decimal

from django.core.management.base import BaseCommand
from django.db import transaction

from apps.budgets.models import Budget
from apps.core.utils import add_months, month_start
from apps.finance.models import Account, Category, RecurringTransaction, Transaction
from apps.finance.services import generate_due_transactions, recompute_schedule
from apps.savings.models import GoalContribution, SavingsGoal
from apps.users.models import User

DEMO_EMAIL = "demo@finwise.ai"
DEMO_PASSWORD = "Demo@12345"


class Command(BaseCommand):
    help = "Seed a demo user (demo@finwise.ai / Demo@12345) with ~6 months of sample data. Use --reset to recreate."

    def add_arguments(self, parser):
        parser.add_argument("--reset", action="store_true", help="Delete and recreate the demo user")

    @transaction.atomic
    def handle(self, *args, **opts):
        existing = User.objects.filter(email=DEMO_EMAIL).first()
        if existing and not opts["reset"]:
            self.stdout.write(self.style.WARNING("Demo user already exists. Use --reset to recreate."))
            return
        if existing:
            existing.delete()
        rnd = random.Random(42)
        today = date.today()
        user = User.objects.create_user(DEMO_EMAIL, DEMO_PASSWORD, first_name="Demo", last_name="User")
        user.profile.currency = "USD"
        user.profile.low_balance_threshold = Decimal("300")
        user.profile.save()
        cat = lambda n, t="expense": Category.objects.get(user=user, name=n, type=t)
        checking = Account.objects.create(user=user, name="Main Checking", type="current", opening_balance=Decimal("2500"), color="#FFB627")
        savings = Account.objects.create(user=user, name="Savings", type="savings", opening_balance=Decimal("6000"), color="#22C55E")
        card = Account.objects.create(user=user, name="Credit Card", type="credit_card", opening_balance=Decimal("0"), color="#EF4444")
        cash = Account.objects.create(user=user, name="Cash Wallet", type="cash", opening_balance=Decimal("150"), color="#38BDF8")

        def add(d, ttype, amount, account, category, desc, method="card"):
            if d <= today:
                Transaction.objects.create(user=user, type=ttype, amount=Decimal(str(round(amount, 2))), account=account,
                                           category=category, date=d, description=desc, payment_method=method)

        first = add_months(month_start(today), -5)
        for i in range(6):
            m = add_months(first, i)
            add(m.replace(day=1), "income", 5200, checking, cat("Salary", "income"), "Monthly salary", "bank_transfer")
            if i in (1, 3, 4):
                add(m.replace(day=18), "income", rnd.choice([450, 600, 750]), checking, cat("Freelancing", "income"), "Freelance project payment", "bank_transfer")
            add(m.replace(day=2), "expense", 1400, checking, cat("Rent"), "Apartment rent", "bank_transfer")
            add(m.replace(day=6), "expense", round(rnd.uniform(70, 110), 2), checking, cat("Utilities"), "Electricity bill", "bank_transfer")
            add(m.replace(day=8), "expense", 60, checking, cat("Utilities"), "Internet broadband", "bank_transfer")
            for wk in range(4):
                add(m.replace(day=3 + wk * 7), "expense", round(rnd.uniform(65, 125), 2), card, cat("Groceries"), "Supermarket groceries")
            for _ in range(rnd.randint(7, 11)):
                add(m.replace(day=rnd.randint(1, 28)), "expense", round(rnd.uniform(9, 45), 2), card, cat("Food"), rnd.choice(["Cafe coffee", "Lunch restaurant", "Pizza dinner", "Burger takeaway"]))
            for _ in range(rnd.randint(4, 7)):
                add(m.replace(day=rnd.randint(1, 28)), "expense", round(rnd.uniform(8, 40), 2), card, cat("Transportation"), rnd.choice(["Uber ride", "Fuel station", "Metro pass"]))
            add(m.replace(day=rnd.randint(9, 25)), "expense", round(rnd.uniform(40, 220) * (1.8 if i == 5 else 1), 2), card, cat("Shopping"), rnd.choice(["Amazon order", "Clothes store", "Shoes"]))
            for _ in range(rnd.randint(1, 3)):
                add(m.replace(day=rnd.randint(1, 28)), "expense", round(rnd.uniform(12, 55), 2), card, cat("Entertainment"), rnd.choice(["Cinema tickets", "Concert", "Steam game"]))
            if i in (2, 4):
                add(m.replace(day=14), "expense", round(rnd.uniform(60, 140), 2), card, cat("Healthcare"), "Pharmacy and doctor")
            # credit card payment (transfer) from checking
            if m < month_start(today):
                Transaction.objects.create(user=user, type="transfer", amount=Decimal("650"), account=checking, to_account=card,
                                           date=m.replace(day=27), description="Credit card payment", payment_method="bank_transfer")
            if i < 5:
                Transaction.objects.create(user=user, type="transfer", amount=Decimal("400"), account=checking, to_account=savings,
                                           date=m.replace(day=28), description="Move to savings", payment_method="bank_transfer")
        # one clearly unusual purchase so the anomaly detector has something genuine to flag
        add(today - timedelta(days=9), "expense", 890, card, cat("Shopping"), "Electronics store purchase")
        # tracked recurring subscriptions
        for name, amt, day in [("Netflix", 15.49, 5), ("Spotify", 10.99, 12), ("Gym membership", 39.0, 1)]:
            r = RecurringTransaction.objects.create(user=user, type="expense", amount=Decimal(str(amt)), account=card, category=cat("Subscriptions"),
                                                    description=name, frequency="monthly", start_date=first.replace(day=day),
                                                    is_subscription=True)
            recompute_schedule(r)
            r.save()
        r = RecurringTransaction.objects.create(user=user, type="income", amount=Decimal("5200"), account=checking, category=cat("Salary", "income"),
                                                description="Salary (recurring reminder)", frequency="monthly",
                                                start_date=add_months(month_start(today), 1).replace(day=1))
        recompute_schedule(r)
        r.save()
        generate_due_transactions(user, today)
        # budgets this and last month
        for m in (month_start(today), add_months(month_start(today), -1)):
            Budget.objects.create(user=user, month=m, category=None, amount=Decimal("3600"))
            for name, amt in [("Food", 300), ("Groceries", 420), ("Transportation", 130), ("Shopping", 250), ("Entertainment", 100), ("Subscriptions", 70)]:
                Budget.objects.create(user=user, month=m, category=cat(name), amount=Decimal(amt))
        # goals
        g1 = SavingsGoal.objects.create(user=user, name="Emergency fund", target_amount=Decimal("10000"), target_date=add_months(today, 10), icon="shield", color="#22C55E",
                                        description="Six months of essential expenses")
        g2 = SavingsGoal.objects.create(user=user, name="New laptop", target_amount=Decimal("1800"), target_date=add_months(today, 4), icon="laptop", color="#38BDF8")
        for i in range(5):
            GoalContribution.objects.create(goal=g1, amount=Decimal("400"), date=add_months(first, i).replace(day=28) if add_months(first, i).replace(day=28) <= today else today, note="Monthly transfer")
        for i in range(2, 5):
            GoalContribution.objects.create(goal=g2, amount=Decimal("250"), date=min(add_months(first, i).replace(day=20), today), note="Laptop fund")
        self.stdout.write(self.style.SUCCESS(f"Demo user ready: {DEMO_EMAIL} / {DEMO_PASSWORD}  ({Transaction.objects.filter(user=user).count()} transactions)"))
