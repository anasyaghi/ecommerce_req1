from rest_framework import serializers
from .models import Product, Category

class ProductSerializer(serializers.ModelSerializer):
    category_name = serializers.CharField(source='category.name', read_only=True)
    class Meta:
        model  = Product
        fields = ['id','name','description','price','category','category_name','is_active','created_at']
