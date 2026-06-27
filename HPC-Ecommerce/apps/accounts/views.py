from rest_framework import generics, permissions

from .serializers import RegisterSerializer


class RegisterView(generics.CreateAPIView):
    """Functional requirement: user registration. POST {username, email, password}."""

    serializer_class = RegisterSerializer
    permission_classes = [permissions.AllowAny]
