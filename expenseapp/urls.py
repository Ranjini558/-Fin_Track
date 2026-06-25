# expenseapp/urls.py

from django.urls import path
from . import views
from .views import CustomLoginView

urlpatterns = [
    path('', views.landing_page, name='landing'),
    path('register/', views.register_view, name='register'),
    path('login/', views.login_view, name='login'),
    path('dashboard/', views.dashboard, name='dashboard'),
    path('logout/', views.logout_view, name='logout'),
    path('profile/', views.profile_view, name='profile'),
    path('add/', views.add_expense, name='add_expense'),
    path('edit/<int:expense_id>/', views.edit_expense, name='edit_expense'),
    path('delete/<int:expense_id>/', views.delete_expense, name='delete_expense'),
    path('budget/', views.set_budget, name='set_budget'),
    path('expenses-by-date/<date>/', views.expenses_by_date, name='expenses_by_date'),
    path('expenses/date/<date>/', views.expenses_by_day_page, name='expenses_by_day_page'),
    path('expenses-by-month/<str:month>/', views.expenses_by_month, name='expenses_by_month'),
    path('transactions/', views.transactions, name='transactions'),
]
