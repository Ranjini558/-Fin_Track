# expenses/views.py

from django.shortcuts import render, redirect
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from .forms import ExpenseForm, BudgetForm, CustomUserCreationForm, UserProfileForm, PasswordChangeForm
from .models import Expense, Budget
from .ml_utils import predict_next_month_expense
from datetime import datetime,timedelta
from django.db.models import Sum
import calendar
import matplotlib.pyplot as plt
import io
import json

import base64
from decimal import Decimal
from django.http import JsonResponse
from django.utils.dateparse import parse_date
from django.utils.dateformat import DateFormat
from django.views.decorators.csrf import csrf_exempt
from django.shortcuts import render, get_object_or_404, redirect
from django.contrib.auth.views import LoginView
from .forms import CustomLoginForm
from django.contrib.auth.forms import UserCreationForm


def landing_page(request):
    """Landing page view - first page users see"""
    if request.user.is_authenticated:
        return redirect('dashboard')
    return render(request, 'landing.html')

def register_view(request):
    if request.method == 'POST':
        form = CustomUserCreationForm(request.POST)
        if form.is_valid():
            form.save()
            messages.success(request, 'Registration successful! You can now log in.')
            return redirect('login')
        else:
            messages.error(request, 'Please correct the errors below.')
    else:
        form = CustomUserCreationForm()
    return render(request, 'register.html', {'form': form})

def login_view(request):
    if request.method == 'POST':
        username = request.POST.get("username")
        password = request.POST.get("password")

        # Try authentication
        user = authenticate(request, username=username, password=password)

        if user is not None:
            login(request, user)
            return redirect('dashboard') 
        else:
            messages.error(request, "Invalid username or password.")

    return render(request, 'login.html')


class CustomLoginView(LoginView):
    authentication_form = CustomLoginForm
    template_name = 'login.html'  # your styled login page

def logout_view(request):
    logout(request)
    return redirect('landing')

@login_required
def profile_view(request):
    """View and edit user profile"""
    from .models import UserProfile
    
    # Get or create profile for existing users
    profile, created = UserProfile.objects.get_or_create(user=request.user)
    
    if request.method == 'POST':
        # Check which form was submitted
        if 'update_profile' in request.POST:
            form = UserProfileForm(request.POST, request.FILES, instance=profile)
            password_form = PasswordChangeForm(user=request.user)
            
            if form.is_valid():
                form.save()
                messages.success(request, 'Profile updated successfully!')
                return redirect('profile')
            else:
                messages.error(request, 'Please correct the errors below.')
        
        elif 'change_password' in request.POST:
            form = UserProfileForm(instance=profile)
            password_form = PasswordChangeForm(user=request.user, data=request.POST)
            
            if password_form.is_valid():
                password_form.save()
                # Update session to prevent logout after password change
                from django.contrib.auth import update_session_auth_hash
                update_session_auth_hash(request, request.user)
                messages.success(request, 'Password changed successfully!')
                return redirect('profile')
            else:
                messages.error(request, 'Please correct the password errors below.')
    else:
        form = UserProfileForm(instance=profile)
        password_form = PasswordChangeForm(user=request.user)
    
    # Calculate active time (first unit only)
    from django.utils.timesince import timesince
    active_time = timesince(request.user.date_joined).split(',')[0]
    
    context = {
        'form': form,
        'password_form': password_form,
        'profile': profile,
        'active_time': active_time,
    }
    return render(request, 'profile.html', context)


@login_required
def dashboard(request):
    user = request.user
    today = datetime.today()
    current_month = today.month
    current_year = today.year

    expenses = Expense.objects.filter(user=user)
    this_month_expenses = expenses.filter(date__month=current_month, date__year=current_year)
    total = this_month_expenses.aggregate(Sum('amount'))['amount__sum'] or 0

    # Budget & alert
    budget = Budget.objects.filter(user=user).first()
    alert = ""
    if budget and total > budget.monthly_limit:
        alert = "Warning: You've exceeded your budget!"
    elif budget and total > Decimal('0.8') * budget.monthly_limit:
        alert = "Caution: You're approaching your budget limit."

    # Predicted expense (if you have model)
    predicted = predict_next_month_expense(user)

    # --- Prepare data for Chart.js donut chart ---
    categories = this_month_expenses.values('category').annotate(total=Sum('amount'))
    category_labels = [c['category'] for c in categories]
    category_data = [float(c['total']) for c in categories]

    # --- Bar chart for expenses over last 5 months ---
    month_labels = []
    month_values = []
    for i in range(5, -1, -1):
        month_date = today - timedelta(days=i * 30)
        label = month_date.strftime("%b %Y")
        month_total = expenses.filter(date__year=month_date.year, date__month=month_date.month).aggregate(Sum('amount'))['amount__sum'] or 0
        month_labels.append(label)
        month_values.append(float(month_total))

    # Get current and next month names
    current_month_name = today.strftime("%B")  # e.g., "November"
    next_month_date = today.replace(day=28) + timedelta(days=4)  # Move to next month
    next_month_name = next_month_date.strftime("%B")  # e.g., "December"
    
    # Dynamic greeting based on time of day
    current_hour = datetime.now().hour
    if current_hour < 12:
        greeting = "Good Morning"
    elif current_hour < 17:
        greeting = "Good Afternoon"
    else:
        greeting = "Good Evening"
    
    context = {
        'user': request.user,
        'total': total,
        'alert': alert,
        'predicted': predicted,
        'category_labels': json.dumps(category_labels),
        'category_data': json.dumps(category_data),
        'month_labels': json.dumps(month_labels),
        'month_values': json.dumps(month_values),
        'current_month_name': current_month_name,
        'next_month_name': next_month_name,
        'greeting': greeting,
    }

    return render(request, 'expenseapp/dashboard.html', context)
   


@login_required
def add_expense(request):
    if request.method == 'POST':
        print("POST request received")
        form = ExpenseForm(request.POST)
        print(f"Form data: {request.POST}")
        print(f"Form is valid: {form.is_valid()}")
        if form.is_valid():
            expense = form.save(commit=False)
            expense.user = request.user
            expense.save()
            messages.success(request, "Expense added successfully!!!")
            next_url = request.GET.get('next', 'add_expense')
            return redirect(next_url)
        else:
            print(f"Form errors: {form.errors}")
            messages.error(request, f"Form validation failed. Errors: {form.errors}")
    else:
        form = ExpenseForm()
    
    # Calculate real statistics for insights panel
    user = request.user
    today = datetime.now().date()
    current_month = today.month
    current_year = today.year
    
    # Get this month's expenses
    expenses = Expense.objects.filter(user=user)
    this_month_expenses = expenses.filter(date__month=current_month, date__year=current_year)
    
    # 1. Total expenses count this month
    total_expenses = this_month_expenses.count()
    
    # 2. Total amount spent this month
    month_total = this_month_expenses.aggregate(Sum('amount'))['amount__sum'] or 0
    
    # 3. Budget calculation
    budget = Budget.objects.filter(user=user).first()
    if budget:
        budget_left = budget.monthly_limit - month_total
        budget_percentage = (month_total / budget.monthly_limit * 100) if budget.monthly_limit > 0 else 0
    else:
        budget_left = 0
        budget_percentage = 0
    
    # 4. Calculate last 7 days spending for trend chart
    daily_spending = []
    daily_amounts = []
    for i in range(6, -1, -1):  # Last 7 days
        day = today - timedelta(days=i)
        day_total = expenses.filter(date=day).aggregate(Sum('amount'))['amount__sum'] or 0
        daily_amounts.append(float(day_total))
    
    # Calculate max for scaling bars (avoid division by zero)
    max_amount = max(daily_amounts) if max(daily_amounts) > 0 else 1
    
    # Create daily spending with scaled heights
    for i in range(6, -1, -1):
        day = today - timedelta(days=i)
        day_total = expenses.filter(date=day).aggregate(Sum('amount'))['amount__sum'] or 0
        day_name = day.strftime('%a') if i > 0 else 'Today'
        
        # Calculate height as percentage (10% minimum, 100% maximum)
        if day_total > 0:
            height = int((float(day_total) / max_amount) * 100)
            height = max(10, min(100, height))  # Clamp between 10 and 100
        else:
            height = 5
        
        daily_spending.append({
            'day': day_name,
            'amount': float(day_total),
            'date': day.strftime('%d %b'),
            'height': height
        })
    
    # 5. Calculate spending trend (compare this month to last month)
    last_month = (today.replace(day=1) - timedelta(days=1))
    last_month_expenses = expenses.filter(date__month=last_month.month, date__year=last_month.year)
    last_month_total = last_month_expenses.aggregate(Sum('amount'))['amount__sum'] or 0
    
    if last_month_total > 0:
        trend_percentage = ((month_total - last_month_total) / last_month_total * 100)
    else:
        trend_percentage = 0
    
    # 6. Average daily spending
    days_in_month = today.day  # Current day of month
    avg_per_day = month_total / days_in_month if days_in_month > 0 else 0
    
    context = {
        'form': form,
        'total_expenses': total_expenses,
        'month_total': round(month_total, 2),
        'budget_left': round(budget_left, 2),
        'budget_percentage': round(budget_percentage, 1),
        'daily_spending': daily_spending,
        'trend_percentage': round(trend_percentage, 1),
        'avg_per_day': round(avg_per_day, 2),
    }
    
    return render(request, 'add_expense.html', context)


@login_required
def edit_expense(request, expense_id):
    expense = Expense.objects.get(id=expense_id, user=request.user)
    if request.method == 'POST':
        form = ExpenseForm(request.POST, instance=expense)
        if form.is_valid():
            form.save()
            messages.success(request, "Expense edited successfully!!!!.")
            next_url = request.GET.get('next', 'transactions')
            return redirect(next_url)
    else:
        form = ExpenseForm(instance=expense)
    return render(request, 'add_expense.html', {'form': form})


@login_required
def delete_expense(request, expense_id):
    expense = Expense.objects.get(id=expense_id, user=request.user)
    
    # Get the "next" parameter from the URL (default: dashboard)
    next_page = request.GET.get('next', 'dashboard')
    
    if request.method == 'POST':
        expense.delete()
        messages.success(request, "Expense deleted successfully!")
        
        # Redirect back to transactions if next=transactions
        if next_page == 'transactions':
            return redirect('transactions')
        else:
            return redirect('dashboard')

    return render(request, 'delete_confirm.html', {'expense': expense})


@login_required
def expenses_by_date(request, date):
    try:
        parsed_date = datetime.strptime(date, "%Y-%m-%d").date()
    except ValueError:
        return JsonResponse({"error": "Invalid date"}, status=400)
    
    expenses = Expense.objects.filter(user=request.user, date=parsed_date)
    data = [
        {
            'id': e.id,
            'date': str(e.date),
            'amount': float(e.amount),
            'category': e.category,
            'description': e.description,
        }
        for e in expenses
    ]
    return JsonResponse({'expenses': data})

@login_required
def expenses_by_day_page(request, date):
    expenses = Expense.objects.filter(user=request.user, date=date).order_by('date')
    return render(request, 'expenseapp/expenses_by_day.html', {
        'expenses': expenses,
        'date': date,
    })

@login_required
def expenses_by_month(request, month):
    year, month = map(int, month.split('-'))
    expenses = Expense.objects.filter(date__year=year, date__month=month, user=request.user)
    data = list(expenses.values('id', 'date', 'amount', 'category', 'description'))
    total_amount = sum(exp.amount for exp in expenses)
    return JsonResponse({'expenses': data, 'total_amount': total_amount})

def transactions(request):
    # Get year data for chart
    user = request.user
    current_year = datetime.now().year
    
    # Get all expenses for current year grouped by category and month
    year_expenses = Expense.objects.filter(
        user=user,
        date__year=current_year
    ).values('category', 'date__month').annotate(
        total=Sum('amount')
    ).order_by('date__month', 'category')
    
    # Organize data by category and month
    categories = list(Expense.objects.filter(user=user).values_list('category', flat=True).distinct())
    month_data = {cat: [0] * 12 for cat in categories}
    
    for expense in year_expenses:
        cat = expense['category']
        month = expense['date__month'] - 1  # 0-indexed
        if cat in month_data:
            month_data[cat][month] = float(expense['total'])
    
    context = {
        'year_categories': json.dumps(categories),
        'year_data': json.dumps(month_data),
        'current_year': current_year,
    }
    
    return render(request, 'expenseapp/transactions.html', context)

@login_required
def set_budget(request):
    try:
        budget = Budget.objects.get(user=request.user)
    except Budget.DoesNotExist:
        budget = None

    if request.method == 'POST':
        form = BudgetForm(request.POST, instance=budget)
        if form.is_valid():
            budget = form.save(commit=False)
            budget.user = request.user
            budget.save()
            messages.success(request, "Set Budget successfully!!.")
            return redirect('dashboard')
    else:
        form = BudgetForm(instance=budget)
    
    # Calculate real data for the insights panel
    user = request.user
    today = datetime.now().date()
    current_month = today.month
    current_year = today.year
    
    # Get expenses
    expenses = Expense.objects.filter(user=user)
    this_month_expenses = expenses.filter(date__month=current_month, date__year=current_year)
    
    # Current budget and spending
    current_budget = budget.monthly_limit if budget else 0
    month_spent = this_month_expenses.aggregate(Sum('amount'))['amount__sum'] or 0
    budget_remaining = current_budget - month_spent
    
    # Budget history (last 3 months)
    last_month = (today.replace(day=1) - timedelta(days=1))
    two_months_ago = (last_month.replace(day=1) - timedelta(days=1))
    
    # For simplicity, showing current budget for history (you can enhance this to track historical budgets)
    last_month_budget = current_budget
    two_months_budget = current_budget
    
    # Budget impact metrics
    total_expenses_count = this_month_expenses.count()
    days_in_month = today.day
    avg_daily = month_spent / days_in_month if days_in_month > 0 else 0
    days_left = (today.replace(day=28) + timedelta(days=4)).replace(day=1) - timedelta(days=1)
    days_left = (days_left - today).days
    budget_usage = (month_spent / current_budget * 100) if current_budget > 0 else 0
    
    context = {
        'form': form,
        'current_budget': round(current_budget, 2),
        'month_spent': round(month_spent, 2),
        'budget_remaining': round(budget_remaining, 2),
        'last_month_budget': round(last_month_budget, 2),
        'two_months_budget': round(two_months_budget, 2),
        'total_expenses': total_expenses_count,
        'avg_daily': round(avg_daily, 2),
        'days_left': days_left,
        'budget_usage': round(budget_usage, 1),
    }

    return render(request, 'set_budget.html', context)


