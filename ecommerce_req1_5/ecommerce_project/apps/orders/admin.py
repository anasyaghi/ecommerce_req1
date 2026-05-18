from django.contrib import admin
from .models import Order, OrderItem

class OrderItemInline(admin.TabularInline):
    model = OrderItem
    extra = 0

@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display  = ['id','user','status','total_amount','payment_id','created_at']
    list_filter   = ['status']
    inlines       = [OrderItemInline]
    readonly_fields = ['created_at','updated_at','paid_at']
