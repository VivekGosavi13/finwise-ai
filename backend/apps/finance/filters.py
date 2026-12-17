import django_filters as df
from django.db.models import Q

from .models import Transaction


class TransactionFilter(df.FilterSet):
    date_from = df.DateFilter(field_name="date", lookup_expr="gte")
    date_to = df.DateFilter(field_name="date", lookup_expr="lte")
    amount_min = df.NumberFilter(field_name="amount", lookup_expr="gte")
    amount_max = df.NumberFilter(field_name="amount", lookup_expr="lte")
    account = df.NumberFilter(method="filter_account")
    category = df.NumberFilter(field_name="category_id")
    type = df.ChoiceFilter(choices=Transaction.TYPES)
    payment_method = df.ChoiceFilter(choices=Transaction.METHODS)

    class Meta:
        model = Transaction
        fields = []

    def filter_account(self, qs, name, value):
        return qs.filter(Q(account_id=value) | Q(to_account_id=value))
