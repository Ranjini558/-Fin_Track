# expenses/ml_utils.py

from .models import Expense
from django.db.models import Sum
from datetime import datetime
from sklearn.linear_model import LinearRegression
import numpy as np

import matplotlib
matplotlib.use('Agg')  
import matplotlib.pyplot as plt




def predict_next_month_expense(user):
    """
    Predict next month's expense based on historical data from the same month in previous years.
    For example: To predict November 2025, use November data from 2024, 2023, 2022, etc.
    """
    expenses = Expense.objects.filter(user=user).order_by('date')
    
    if not expenses.exists():
        return "Not enough data"

    today = datetime.now()
    next_month = today.month + 1 if today.month < 12 else 1
    next_year = today.year if today.month < 12 else today.year + 1
    
    same_month_data = {}
    for exp in expenses:
        if exp.date.month == next_month:
            year = exp.date.year
            same_month_data[year] = same_month_data.get(year, 0) + float(exp.amount)
    
    if len(same_month_data) < 2:
        return "Not enough data"
    
    years = sorted(same_month_data.keys())
    X = np.array(years).reshape(-1, 1)  
    y = np.array([same_month_data[year] for year in years])  
    
    model = LinearRegression()
    model.fit(X, y)
    
    predicted = model.predict(np.array([[next_year]]))
    
    return round(predicted[0], 2)
