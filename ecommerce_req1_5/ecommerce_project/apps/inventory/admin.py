from django.contrib import admin
from .models import Inventory
@admin.register(Inventory)
class InventoryAdmin(admin.ModelAdmin):
    list_display = ['product','quantity','last_updated']
    readonly_fields = ['last_updated']
