from django.contrib import admin
from .models import Expense, Budget  # import your models

admin.site.register(Expense)
admin.site.register(Budget)
