from rest_framework import status
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from django.shortcuts import get_object_or_404

from .models import Order, Cart, CartItem
from .services import place_order
from apps.inventory.services import InsufficientStockError
from apps.products.models import Product


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def cart_view(request):
    cart, _ = Cart.objects.get_or_create(user=request.user)
    items = cart.items.select_related('product').all()
    return Response({
        'items': [{'product_id': i.product_id, 'product_name': i.product.name,
                   'quantity': i.quantity, 'subtotal': str(i.subtotal)} for i in items],
        'total': str(sum(i.subtotal for i in items)),
    })


@api_view(['POST'])
@permission_classes([IsAuthenticated])
def add_to_cart(request):
    product_id = request.data.get('product_id')
    quantity   = int(request.data.get('quantity', 1))
    if not product_id:
        return Response({'error': 'product_id مطلوب'}, status=400)
    try:
        product = Product.objects.get(pk=product_id, is_active=True)
    except Product.DoesNotExist:
        return Response({'error': 'المنتج غير موجود'}, status=404)
    cart, _ = Cart.objects.get_or_create(user=request.user)
    item, created = CartItem.objects.get_or_create(cart=cart, product=product)
    item.quantity = item.quantity + quantity if not created else quantity
    item.save()
    return Response({'message': 'تم الإضافة للسلة', 'product': product.name, 'quantity': item.quantity})


@api_view(['DELETE'])
@permission_classes([IsAuthenticated])
def remove_from_cart(request, product_id):
    try:
        cart = Cart.objects.get(user=request.user)
        CartItem.objects.filter(cart=cart, product_id=product_id).delete()
        return Response({'message': 'تم الحذف'})
    except Cart.DoesNotExist:
        return Response({'error': 'السلة فارغة'}, status=404)


@api_view(['POST'])
@permission_classes([IsAuthenticated])
def checkout(request):
    """
    إتمام الطلب.
    يستدعي place_order() الذي يطبق:
    - المتطلب #1: Pessimistic Locking على المخزون
    - المتطلب #3: Async Queue للفاتورة والإشعار
    """
    try:
        order = place_order(request.user)
        return Response({
            'message':    'تم إتمام الطلب بنجاح',
            'order_id':   order.id,
            'total':      str(order.total_amount),
            'payment_id': order.payment_id,
            'status':     order.status,
        }, status=201)
    except InsufficientStockError as e:
        return Response({'error': str(e)}, status=409)
    except ValueError as e:
        return Response({'error': str(e)}, status=400)
    except Exception as e:
        return Response({'error': 'خطأ داخلي', 'detail': str(e)}, status=500)


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def order_list(request):
    orders = Order.objects.filter(user=request.user).prefetch_related('items__product').order_by('-created_at')
    return Response([{
        'id': o.id, 'status': o.status, 'total': str(o.total_amount),
        'payment_id': o.payment_id, 'created_at': o.created_at,
        'items': [{'product': i.product.name, 'qty': i.quantity} for i in o.items.all()]
    } for o in orders])


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def order_detail(request, pk):
    order = get_object_or_404(Order, pk=pk, user=request.user)
    return Response({
        'id': order.id, 'status': order.status, 'total': str(order.total_amount),
        'payment_id': order.payment_id, 'paid_at': order.paid_at, 'created_at': order.created_at,
        'items': [{'product': i.product.name, 'qty': i.quantity,
                   'unit_price': str(i.unit_price), 'subtotal': str(i.subtotal)}
                  for i in order.items.select_related('product').all()],
    })
