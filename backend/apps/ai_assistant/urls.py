from django.urls import path

from . import views

urlpatterns = [
    path("status/", views.StatusView.as_view()),
    path("chat/", views.ChatView.as_view()),
    path("insights/", views.InsightsView.as_view()),
    path("monthly-summary/", views.MonthlySummaryView.as_view()),
]
