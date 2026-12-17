from datetime import date
from decimal import Decimal

from rest_framework.test import APIClient

from apps.finance.models import Account, Category, Transaction
from apps.users.models import User


def make_user(email="a@example.com", password="Str0ng!Passw0rd"):
    return User.objects.create_user(email, password, first_name="Test")


def client_for(user):
    c = APIClient()
    c.force_authenticate(user)
    return c


def cat(user, name, ttype="expense"):
    return Category.objects.get(user=user, name=name, type=ttype)


def account(user, name="Main", opening="0", type="current"):
    return Account.objects.create(user=user, name=name, type=type, opening_balance=Decimal(opening))


def txn(user, acc, ttype, amount, category=None, d=None, desc="x", to_account=None):
    return Transaction.objects.create(user=user, type=ttype, amount=Decimal(str(amount)), account=acc, category=category,
                                      date=d or date.today(), description=desc, to_account=to_account)
