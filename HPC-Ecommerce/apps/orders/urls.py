from django.urls import path

from . import views

urlpatterns = [
    path("cart/", views.cart, name="cart"),
    path("checkout/", views.checkout_view, name="checkout"),
    path("run-daily-batch/", views.run_daily_batch, name="run-daily-batch"),
]
