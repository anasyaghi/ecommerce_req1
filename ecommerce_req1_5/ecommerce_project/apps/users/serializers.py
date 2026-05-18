from rest_framework import serializers
from .models import User

class RegisterSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True, min_length=8)
    class Meta:
        model  = User
        fields = ['id','username','email','password','phone','address']
    def create(self, validated_data):
        return User.objects.create_user(
            username=validated_data['username'],
            email=validated_data['email'],
            password=validated_data['password'],
            phone=validated_data.get('phone',''),
            address=validated_data.get('address',''),
        )

class UserSerializer(serializers.ModelSerializer):
    class Meta:
        model  = User
        fields = ['id','username','email','phone','address','created_at']
        read_only_fields = ['id','created_at']
