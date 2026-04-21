from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from .models import User, Crop, Order, ChatMessage, PaymentHistory, CartItem

@admin.register(User)
class CustomUserAdmin(UserAdmin):
    list_display = ['username', 'email', 'role', 'is_staff']
    list_filter = ['role', 'is_staff', 'is_active']
    fieldsets = UserAdmin.fieldsets + (
        ('Additional Info', {'fields': ('role', 'phone', 'address')}),
    )
    add_fieldsets = UserAdmin.add_fieldsets + (
        ('Additional Info', {'fields': ('role', 'phone', 'address')}),
    )

@admin.register(Crop)
class CropAdmin(admin.ModelAdmin):
    list_display = ['name', 'type', 'farmer', 'price', 'quantity', 'created_at']
    list_filter = ['type', 'created_at']
    search_fields = ['name', 'description', 'farmer__username']
    readonly_fields = ['created_at', 'updated_at']

@admin.register(CartItem)
class CartItemAdmin(admin.ModelAdmin):
    list_display = ['buyer', 'crop', 'quantity', 'total_price', 'added_at']
    list_filter = ['added_at']
    search_fields = ['buyer__username', 'crop__name']
    readonly_fields = ['added_at']

@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = ['id', 'buyer', 'crop', 'quantity', 'total_price', 'payment_method', 'status', 'tracking_status', 'created_at']
    list_filter = ['status', 'payment_method', 'tracking_status', 'created_at']
    search_fields = ['buyer__username', 'crop__name']
    readonly_fields = ['created_at', 'updated_at']
    list_editable = ['tracking_status']

@admin.register(ChatMessage)
class ChatMessageAdmin(admin.ModelAdmin):
    list_display = ['sender', 'receiver', 'crop', 'created_at', 'is_read']
    list_filter = ['is_read', 'created_at']
    search_fields = ['sender__username', 'receiver__username', 'message']
    readonly_fields = ['created_at']

@admin.register(PaymentHistory)
class PaymentHistoryAdmin(admin.ModelAdmin):
    list_display = ['farmer', 'order', 'amount', 'payment_method', 'payment_date']
    list_filter = ['payment_method', 'payment_date']
    search_fields = ['farmer__username', 'order__id']
    readonly_fields = ['payment_date']