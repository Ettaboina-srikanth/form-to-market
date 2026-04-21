
from django.urls import path
from . import views

urlpatterns = [
    path('', views.home, name='home'),
    path('register/', views.register, name='register'),
    path('login/', views.user_login, name='login'),
    path('logout/', views.user_logout, name='logout'),
    
    # Farmer URLs
    path('farmer/dashboard/', views.farmer_dashboard, name='farmer_dashboard'),
    path('farmer/crop/add/', views.add_crop, name='add_crop'),
    path('farmer/crop/<int:crop_id>/update/', views.update_crop, name='update_crop'),
    path('farmer/crop/<int:crop_id>/delete/', views.delete_crop, name='delete_crop'),
    path('farmer/payment-history/', views.payment_history, name='payment_history'),
    
    # Buyer URLs
    path('buyer/dashboard/', views.buyer_dashboard, name='buyer_dashboard'),
    path('crop/<int:crop_id>/', views.crop_detail, name='crop_detail'),
    path('crop/<int:crop_id>/chat/', views.chat, name='chat'),
    path('crop/<int:crop_id>/checkout/', views.checkout, name='checkout'),
    
    # Cart URLs (NEW)
    path('cart/', views.view_cart, name='view_cart'),
    path('cart/add/<int:crop_id>/', views.add_to_cart, name='add_to_cart'),
    path('cart/update/<int:item_id>/', views.update_cart, name='update_cart'),
    path('cart/remove/<int:item_id>/', views.remove_from_cart, name='remove_from_cart'),
    path('cart/checkout/', views.cart_checkout, name='cart_checkout'),
    
    # Order & Payment URLs (MODIFIED)
    path('order/<int:order_id>/payment/upi/', views.payment_upi, name='payment_upi'),
    path('orders/', views.order_history, name='order_history'),
    path('order/<int:order_id>/track/', views.track_order, name='track_order'),
]