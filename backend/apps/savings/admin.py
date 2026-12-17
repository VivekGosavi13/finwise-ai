from django.contrib import admin

from .models import GoalContribution, SavingsGoal

admin.site.register(SavingsGoal)
admin.site.register(GoalContribution)
