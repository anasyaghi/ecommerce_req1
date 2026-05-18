from django.urls import path
from . import views
urlpatterns = [
    path('cart/',                         views.cart_view,        name='cart'),
    path('cart/add/',                     views.add_to_cart,      name='add-to-cart'),
    path('cart/remove/<int:product_id>/', views.remove_from_cart, name='remove-from-cart'),
    path('checkout/',                     views.checkout,         name='checkout'),
    path('',                              views.order_list,       name='order-list'),
    path('<int:pk>/',                     views.order_detail,     name='order-detail'),
]
