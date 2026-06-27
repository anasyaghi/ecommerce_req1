from django.contrib import admin

from .models import Cart, CartItem, DailySalesReport, Order, OrderItem


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = ("id", "user", "total", "status", "created_at")


@admin.register(DailySalesReport)
class DailySalesReportAdmin(admin.ModelAdmin):
    list_display = ("date", "product", "total_quantity", "total_revenue")


admin.site.register([Cart, CartItem, OrderItem])
