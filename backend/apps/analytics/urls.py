from django.urls import path

from . import views

urlpatterns = [
    path("dashboard/summary/", views.DashboardSummaryView.as_view()),
    path("dashboard/analytics/", views.DashboardAnalyticsView.as_view()),
    path("analytics/health-score/", views.HealthScoreView.as_view()),
    path("analytics/emergency-fund/", views.EmergencyFundView.as_view()),
    path("analytics/anomalies/", views.AnomaliesView.as_view()),
    path("analytics/calendar/", views.CalendarView.as_view()),
    path("subscriptions/", views.SubscriptionsView.as_view()),
    path("reports/monthly/", views.MonthlyReportView.as_view()),
    path("reports/yearly/", views.YearlyReportView.as_view()),
    path("reports/export/", views.ExportView.as_view()),
]
