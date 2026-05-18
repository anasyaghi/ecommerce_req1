from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework import status
from .models import Inventory

@api_view(['GET'])
@permission_classes([IsAuthenticated])
def inventory_list(request):
    items = Inventory.objects.select_related('product').all()
    return Response([{
        'product_id':   i.product_id,
        'product_name': i.product.name,
        'quantity':     i.quantity,
        'last_updated': i.last_updated,
    } for i in items])

@api_view(['GET'])
@permission_classes([IsAuthenticated])
def inventory_detail(request, product_id):
    try:
        inv = Inventory.objects.select_related('product').get(product_id=product_id)
    except Inventory.DoesNotExist:
        return Response({'error': 'غير موجود'}, status=status.HTTP_404_NOT_FOUND)
    return Response({'product_id': inv.product_id, 'product_name': inv.product.name, 'quantity': inv.quantity})
