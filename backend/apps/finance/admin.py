from django.contrib import admin

from .models import Account, Category, RecurringTransaction, Transaction

admin.site.register(Account)
admin.site.register(Category)
admin.site.register(RecurringTransaction)


@admin.register(Transaction)
class TransactionAdmin(admin.ModelAdmin):
    list_display = ("date", "type", "amount", "category", "account", "user")
    list_filter = ("type",)
    search_fields = ("description",)
