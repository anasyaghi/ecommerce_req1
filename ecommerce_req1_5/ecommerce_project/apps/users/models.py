from django.contrib.auth.models import AbstractUser
from django.db import models

class User(AbstractUser):
    email    = models.EmailField(unique=True)
    phone    = models.CharField(max_length=20, blank=True)
    address  = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    USERNAME_FIELD  = 'email'
    REQUIRED_FIELDS = ['username']
    class Meta:
        db_table = 'users'
    def __str__(self):
        return self.email
