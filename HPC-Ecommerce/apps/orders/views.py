"""
Orders API: cart management, checkout, and a manual trigger for the daily batch.

The checkout view translates the service-layer exceptions into HTTP responses:
  * InsufficientStock  -> 409 Conflict
  * CapacityExceeded   -> 503 Service Unavailable (load shedding, requirement #2)
"""

from django.utils import timezone
from rest_framework import permissions, status
from rest_framework.decorators import api_view, permission_classes
from rest_framework.response import Response

from apps.catalog.models import Product
from apps.core.concurrency import CapacityExceeded

from .models import Cart, CartItem, Order
from .serializers import CartItemSerializer, OrderSerializer
from .services import InsufficientStock, checkout
from .tasks import process_daily_sales


@api_view(["GET", "POST"])
@permission_classes([permissions.IsAuthenticated])
def cart(request):
    """GET -> view cart. POST {product_id, quantity} -> add/update a cart line."""
    cart_obj, _ = Cart.objects.get_or_create(user=request.user)

    if request.method == "POST":
        product_id = request.data.get("product_id")
        quantity = int(request.data.get("quantity", 1))
        product = Product.objects.filter(pk=product_id).first()
        if product is None:
            return Response({"detail": "Product not found."}, status=404)
        item, created = CartItem.objects.get_or_create(
            cart=cart_obj, product=product, defaults={"quantity": quantity}
        )
        if not created:
            item.quantity = quantity
            item.save(update_fields=["quantity"])

    items = CartItem.objects.filter(cart=cart_obj).select_related("product")
    return Response(CartItemSerializer(items, many=True).data)


@api_view(["POST"])
@permission_classes([permissions.IsAuthenticated])
def checkout_view(request):
    """
    Complete an order. Body may contain explicit {"items": [{product_id, quantity}]};
    otherwise the authenticated user's cart is used.
    """
    payload_items = request.data.get("items")
    if payload_items:
        items = {int(i["product_id"]): int(i["quantity"]) for i in payload_items}
    else:
        cart_obj, _ = Cart.objects.get_or_create(user=request.user)
        items = {
            ci.product_id: ci.quantity
            for ci in CartItem.objects.filter(cart=cart_obj)
        }
        if not items:
            return Response({"detail": "Cart is empty."}, status=400)

    try:
        order = checkout(request.user, items)
    except InsufficientStock as exc:
        return Response(
            {"detail": str(exc), "product_id": exc.product_id},
            status=status.HTTP_409_CONFLICT,
        )
    except CapacityExceeded as exc:
        # Requirement #2: shed load instead of crashing under overload.
        return Response(
            {"detail": str(exc)}, status=status.HTTP_503_SERVICE_UNAVAILABLE
        )

    # Clear the cart after a successful checkout.
    CartItem.objects.filter(cart__user=request.user).delete()
    return Response(OrderSerializer(order).data, status=status.HTTP_201_CREATED)


@api_view(["POST"])
@permission_classes([permissions.IsAuthenticated])
def run_daily_batch(request):
    """
    Manually enqueue the daily-sales batch job (requirement #4) so it can be
    demonstrated live instead of waiting for the midnight schedule. We pass
    today's date explicitly so the demo aggregates the sales made today (the
    scheduled run, with no argument, aggregates the previous day).
    """
    today = str(timezone.now().date())
    async_result = process_daily_sales.delay(today)
    return Response({"task_id": async_result.id, "status": "queued", "date": today}, status=202)
