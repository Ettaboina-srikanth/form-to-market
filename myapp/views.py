from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth import login, authenticate, logout
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.db.models import Q, Sum
from decimal import Decimal
from .models import User, Crop, Order, ChatMessage, PaymentHistory , CartItem
from .forms import UserRegistrationForm, CropForm, ChatMessageForm, CheckoutForm
from datetime import timedelta
from django.utils import timezone
import os
import requests

def home(request):
    return render(request, 'myapp/home.html')

def register(request):
    if request.method == 'POST':
        form = UserRegistrationForm(request.POST)
        if form.is_valid():
            user = form.save()
            login(request, user)
            messages.success(request, f'Account created successfully! Welcome {user.username}')
            if user.role == 'farmer':
                return redirect('farmer_dashboard')
            else:
                return redirect('buyer_dashboard')
    else:
        form = UserRegistrationForm()
    return render(request, 'myapp/register.html', {'form': form})

def user_login(request):
    if request.method == 'POST':
        username = request.POST.get('username')
        password = request.POST.get('password')
        user = authenticate(request, username=username, password=password)
        if user is not None:
            login(request, user)
            messages.success(request, f'Welcome back, {user.username}!')
            if user.role == 'farmer':
                return redirect('farmer_dashboard')
            else:
                return redirect('buyer_dashboard')
        else:
            messages.error(request, 'Invalid username or password')
    return render(request, 'myapp/login.html')

def user_logout(request):
    logout(request)
    messages.success(request, 'Logged out successfully!')
    return redirect('home')

@login_required
def farmer_dashboard(request):
    if request.user.role != 'farmer':
        messages.error(request, 'Access denied. Farmers only.')
        return redirect('home')
    
    crops = Crop.objects.filter(farmer=request.user)
    
    # Weather API integration
    city = request.GET.get('city', 'Warangal')  # Default city
    weather_data = None
    weather_error = None
    
    try:
        # OpenWeatherMap API (Free tier)
        api_key = 'f121246578074616956cfc29f2f18be8'  # Get from https://openweathermap.org/api
        url = f'http://api.openweathermap.org/data/2.5/weather?q={city}&appid={api_key}&units=metric'
        
        response = requests.get(url, timeout=5)
        
        if response.status_code == 200:
            data = response.json()
            weather_data = {
                'city': data['name'],
                'temperature': round(data['main']['temp'], 1),
                'description': data['weather'][0]['description'].title(),
                'pressure': data['main']['pressure'],
                'humidity': data['main']['humidity'],
                'icon': data['weather'][0]['icon'],
                'wind_speed': data['wind']['speed'],
                'feels_like': round(data['main']['feels_like'], 1),
            }
        else:
            weather_error = f"Unable to fetch weather data (Status: {response.status_code})"
    except requests.exceptions.Timeout:
        weather_error = "Weather service timeout. Please try again."
    except requests.exceptions.RequestException as e:
        weather_error = "Weather service temporarily unavailable."
    except Exception as e:
        weather_error = "Unable to fetch weather data."
    
    return render(request, 'myapp/farmer_dashboard.html', {
        'crops': crops,
        'weather_data': weather_data,
        'weather_error': weather_error,
        'current_city': city
    })

@login_required
def add_crop(request):
    if request.user.role != 'farmer':
        messages.error(request, 'Access denied. Farmers only.')
        return redirect('home')
    
    if request.method == 'POST':
        form = CropForm(request.POST, request.FILES)
        if form.is_valid():
            crop = form.save(commit=False)
            crop.farmer = request.user
            crop.save()
            messages.success(request, 'Crop added successfully!')
            return redirect('farmer_dashboard')
    else:
        form = CropForm()
    return render(request, 'myapp/add_crop.html', {'form': form})

@login_required
def update_crop(request, crop_id):
    crop = get_object_or_404(Crop, id=crop_id, farmer=request.user)
    
    if request.method == 'POST':
        form = CropForm(request.POST, request.FILES, instance=crop)
        if form.is_valid():
            form.save()
            messages.success(request, 'Crop updated successfully!')
            return redirect('farmer_dashboard')
    else:
        form = CropForm(instance=crop)
    return render(request, 'myapp/update_crop.html', {'form': form, 'crop': crop})

@login_required
def delete_crop(request, crop_id):
    crop = get_object_or_404(Crop, id=crop_id, farmer=request.user)
    if request.method == 'POST':
        crop.delete()
        messages.success(request, 'Crop deleted successfully!')
        return redirect('farmer_dashboard')
    return render(request, 'myapp/delete_crop.html', {'crop': crop})

@login_required
def payment_history(request):
    if request.user.role != 'farmer':
        messages.error(request, 'Access denied. Farmers only.')
        return redirect('home')
    
    payments = PaymentHistory.objects.filter(farmer=request.user)
    total_received = payments.aggregate(Sum('amount'))['amount__sum'] or 0
    
    return render(request, 'myapp/payment_history.html', {
        'payments': payments,
        'total_received': total_received
    })

@login_required
def buyer_dashboard(request):
    if request.user.role != 'buyer':
        messages.error(request, 'Access denied. Buyers only.')
        return redirect('home')
    
    crops = Crop.objects.all().select_related('farmer')
    crop_type = request.GET.get('type')
    search = request.GET.get('search')
    
    if crop_type:
        crops = crops.filter(type=crop_type)
    if search:
        crops = crops.filter(Q(name__icontains=search) | Q(description__icontains=search))
    
    return render(request, 'myapp/buyer_dashboard.html', {'crops': crops})

@login_required
def crop_detail(request, crop_id):
    crop = get_object_or_404(Crop, id=crop_id)
    return render(request, 'myapp/crop_detail.html', {'crop': crop})

@login_required
def chat(request, crop_id):
    crop = get_object_or_404(Crop, id=crop_id)
    
    if request.user.role == 'buyer':
        other_user = crop.farmer
    elif request.user.role == 'farmer' and crop.farmer == request.user:
        buyer_id = request.GET.get('buyer_id')
        if buyer_id:
            other_user = get_object_or_404(User, id=buyer_id, role='buyer')
        else:
            messages.error(request, 'Buyer not specified')
            return redirect('farmer_dashboard')
    else:
        messages.error(request, 'Access denied')
        return redirect('home')
    
    messages_list = ChatMessage.objects.filter(
        crop=crop
    ).filter(
        Q(sender=request.user, receiver=other_user) | 
        Q(sender=other_user, receiver=request.user)
    )
    
    ChatMessage.objects.filter(
        crop=crop, receiver=request.user, is_read=False
    ).update(is_read=True)
    
    if request.method == 'POST':
        form = ChatMessageForm(request.POST)
        if form.is_valid():
            chat_message = form.save(commit=False)
            chat_message.crop = crop
            chat_message.sender = request.user
            chat_message.receiver = other_user
            chat_message.save()
            messages.success(request, 'Message sent!')
            return redirect('chat', crop_id=crop_id)
    else:
        form = ChatMessageForm()
    
    return render(request, 'myapp/chat.html', {
        'crop': crop,
        'messages': messages_list,
        'form': form,
        'other_user': other_user
    })

@login_required
def checkout(request, crop_id):
    if request.user.role != 'buyer':
        messages.error(request, 'Access denied. Buyers only.')
        return redirect('home')
    
    crop = get_object_or_404(Crop, id=crop_id)
    
    # Check if crop has stock
    if crop.quantity <= 0:
        messages.error(request, f'Sorry! {crop.name} is out of stock.')
        return redirect('crop_detail', crop_id=crop_id)
    
    if request.method == 'POST':
        form = CheckoutForm(request.POST)
        if form.is_valid():
            quantity = form.cleaned_data['quantity']
            delivery_address = form.cleaned_data['delivery_address']
            payment_method = form.cleaned_data['payment_method']
            
            # Check if requested quantity is available
            if quantity > crop.quantity:
                messages.error(request, f'Out of Stock! Only {crop.quantity} {crop.unit} available. You tried to order {quantity} {crop.unit}.')
                return redirect('checkout', crop_id=crop_id)
            
            # Check for minimum order
            if quantity <= 0:
                messages.error(request, 'Please enter a valid quantity greater than 0.')
                return redirect('checkout', crop_id=crop_id)
            
            total_price = quantity * crop.price
            
            # Create order (but don't reduce stock yet - only after payment confirmation)
            order = Order.objects.create(
                buyer=request.user,
                crop=crop,
                quantity=quantity,
                total_price=total_price,
                payment_method=payment_method,
                delivery_address=delivery_address,
                status='pending'
            )
            
            if payment_method == 'upi':
                return redirect('payment_upi', order_id=order.id)
            else:
                # For COD, reduce stock immediately
                crop.quantity -= quantity
                crop.save()
                messages.success(request, f'Order placed successfully! Pay ₹{total_price} on delivery. Remaining stock: {crop.quantity} {crop.unit}')
                return redirect('buyer_dashboard')
    else:
        form = CheckoutForm(initial={'quantity': 1})
    
    return render(request, 'myapp/checkout.html', {'form': form, 'crop': crop})

@login_required
def payment_upi(request, order_id):
    order = get_object_or_404(Order, id=order_id, buyer=request.user)
    crop = order.crop
    
    # Get all pending orders from same checkout session (if from cart)
    related_orders = Order.objects.filter(
        buyer=request.user,
        status='pending',
        payment_method='upi',
        created_at__gte=order.created_at - timedelta(minutes=5)
    )
    
    total_payment = sum(o.total_price for o in related_orders)
    
    # Check if stock is still available
    for ord in related_orders:
        if ord.quantity > ord.crop.quantity:
            messages.error(request, f'Sorry! {ord.crop.name} stock updated. Only {ord.crop.quantity} {ord.crop.unit} available now.')
            related_orders.delete()
            return redirect('view_cart')
    
    if request.method == 'POST':
        # Process payment for all related orders
        for ord in related_orders:
            # Reduce crop quantity
            ord.crop.quantity -= ord.quantity
            ord.crop.save()
            
            ord.status = 'paid'
            ord.tracking_status = 'confirmed'
            ord.save()
            
            PaymentHistory.objects.create(
                farmer=ord.crop.farmer,
                order=ord,
                amount=ord.total_price,
                payment_method='upi',
                transaction_note=f'UPI Payment for {ord.crop.name} - Quantity: {ord.quantity} {ord.crop.unit}'
            )
        
        # Clear cart if items exist
        CartItem.objects.filter(buyer=request.user).delete()
        
        messages.success(request, f'Payment confirmed! Orders placed successfully. Total: ₹{total_payment}')
        return redirect('order_history')
    
    return render(request, 'myapp/payment_upi.html', {
        'order': order,
        'crop': crop,
        'related_orders': related_orders,
        'total_payment': total_payment
    })
# ============ CART VIEWS ============

@login_required
def add_to_cart(request, crop_id):
    if request.user.role != 'buyer':
        messages.error(request, 'Access denied. Buyers only.')
        return redirect('home')
    
    crop = get_object_or_404(Crop, id=crop_id)
    
    if crop.quantity <= 0:
        messages.error(request, f'{crop.name} is out of stock!')
        return redirect('crop_detail', crop_id=crop_id)
    
    if request.method == 'POST':
        quantity = Decimal(request.POST.get('quantity', 1))
        
        if quantity > crop.quantity:
            messages.error(request, f'Only {crop.quantity} {crop.unit} available!')
            return redirect('crop_detail', crop_id=crop_id)
        
        if quantity <= 0:
            messages.error(request, 'Please enter a valid quantity.')
            return redirect('crop_detail', crop_id=crop_id)
        
        # Check if item already in cart
        cart_item, created = CartItem.objects.get_or_create(
            buyer=request.user,
            crop=crop,
            defaults={'quantity': quantity}
        )
        
        if not created:
            # Update quantity if already exists
            cart_item.quantity = quantity
            cart_item.save()
            messages.success(request, f'Updated {crop.name} quantity in cart!')
        else:
            messages.success(request, f'Added {crop.name} to cart!')
        
        return redirect('view_cart')
    
    return redirect('crop_detail', crop_id=crop_id)

@login_required
def view_cart(request):
    if request.user.role != 'buyer':
        messages.error(request, 'Access denied. Buyers only.')
        return redirect('home')
    
    cart_items = CartItem.objects.filter(buyer=request.user).select_related('crop', 'crop__farmer')
    
    # Calculate totals
    total_amount = sum(item.total_price for item in cart_items)
    total_items = cart_items.count()
    
    return render(request, 'myapp/cart.html', {
        'cart_items': cart_items,
        'total_amount': total_amount,
        'total_items': total_items
    })

@login_required
def update_cart(request, item_id):
    if request.user.role != 'buyer':
        messages.error(request, 'Access denied.')
        return redirect('home')
    
    cart_item = get_object_or_404(CartItem, id=item_id, buyer=request.user)
    
    if request.method == 'POST':
        quantity = Decimal(request.POST.get('quantity', 0))
        
        if quantity > cart_item.crop.quantity:
            messages.error(request, f'Only {cart_item.crop.quantity} {cart_item.crop.unit} available!')
        elif quantity <= 0:
            messages.error(request, 'Please enter a valid quantity.')
        else:
            cart_item.quantity = quantity
            cart_item.save()
            messages.success(request, 'Cart updated!')
    
    return redirect('view_cart')

@login_required
def remove_from_cart(request, item_id):
    if request.user.role != 'buyer':
        messages.error(request, 'Access denied.')
        return redirect('home')
    
    cart_item = get_object_or_404(CartItem, id=item_id, buyer=request.user)
    crop_name = cart_item.crop.name
    cart_item.delete()
    messages.success(request, f'Removed {crop_name} from cart!')
    
    return redirect('view_cart')

@login_required
def cart_checkout(request):
    if request.user.role != 'buyer':
        messages.error(request, 'Access denied. Buyers only.')
        return redirect('home')
    
    if request.method != 'POST':
        # If someone tries to access this page directly without POST
        return redirect('view_cart')
    
    cart_items = CartItem.objects.filter(buyer=request.user).select_related('crop')
    
    if not cart_items.exists():
        messages.error(request, 'Your cart is empty!')
        return redirect('view_cart')
    
    # Get form data
    delivery_address = request.POST.get('delivery_address', '').strip()
    payment_method = request.POST.get('payment_method')
    
    # Validate delivery address
    if not delivery_address or len(delivery_address) < 10:
        messages.error(request, 'Please provide a complete delivery address (at least 10 characters).')
        return redirect('view_cart')
    
    # Check stock for all items
    for item in cart_items:
        if item.quantity > item.crop.quantity:
            messages.error(request, f'{item.crop.name}: Only {item.crop.quantity} {item.crop.unit} available!')
            return redirect('view_cart')
    
    # Create orders for each cart item
    orders_created = []
    total_amount = Decimal('0')
    
    for item in cart_items:
        order_total = item.quantity * item.crop.price
        total_amount += order_total
        
        # Calculate expected delivery (5-7 days from now)
        expected_date = timezone.now().date() + timedelta(days=6)
        
        order = Order.objects.create(
            buyer=request.user,
            crop=item.crop,
            quantity=item.quantity,
            total_price=order_total,
            payment_method=payment_method,
            delivery_address=delivery_address,
            status='pending',
            tracking_status='pending',
            expected_delivery_date=expected_date,
            tracking_notes='Order received and being processed.'
        )
        orders_created.append(order)
    
    if payment_method == 'upi':
        # Redirect to UPI payment page
        return redirect('payment_upi', order_id=orders_created[0].id)
    else:
        # COD - Reduce stock immediately and confirm orders
        for order in orders_created:
            order.crop.quantity -= order.quantity
            order.crop.save()
            order.status = 'pending'
            order.tracking_status = 'confirmed'
            order.save()
        
        # Clear cart
        cart_items.delete()
        
        messages.success(request, f'Orders placed successfully! Total: ₹{total_amount}. Pay on delivery.')
        return redirect('order_history')
# ============ CART VIEWS ============

@login_required
def add_to_cart(request, crop_id):
    if request.user.role != 'buyer':
        messages.error(request, 'Access denied. Buyers only.')
        return redirect('home')
    
    crop = get_object_or_404(Crop, id=crop_id)
    
    if crop.quantity <= 0:
        messages.error(request, f'{crop.name} is out of stock!')
        return redirect('crop_detail', crop_id=crop_id)
    
    if request.method == 'POST':
        quantity = Decimal(request.POST.get('quantity', 1))
        
        if quantity > crop.quantity:
            messages.error(request, f'Only {crop.quantity} {crop.unit} available!')
            return redirect('crop_detail', crop_id=crop_id)
        
        if quantity <= 0:
            messages.error(request, 'Please enter a valid quantity.')
            return redirect('crop_detail', crop_id=crop_id)
        
        # Check if item already in cart
        cart_item, created = CartItem.objects.get_or_create(
            buyer=request.user,
            crop=crop,
            defaults={'quantity': quantity}
        )
        
        if not created:
            cart_item.quantity = quantity
            cart_item.save()
            messages.success(request, f'Updated {crop.name} quantity in cart!')
        else:
            messages.success(request, f'Added {crop.name} to cart!')
        
        return redirect('view_cart')
    
    return redirect('crop_detail', crop_id=crop_id)

@login_required
def view_cart(request):
    if request.user.role != 'buyer':
        messages.error(request, 'Access denied. Buyers only.')
        return redirect('home')
    
    cart_items = CartItem.objects.filter(buyer=request.user).select_related('crop', 'crop__farmer')
    
    total_amount = sum(item.total_price for item in cart_items)
    total_items = cart_items.count()
    
    return render(request, 'myapp/cart.html', {
        'cart_items': cart_items,
        'total_amount': total_amount,
        'total_items': total_items
    })

@login_required
def update_cart(request, item_id):
    if request.user.role != 'buyer':
        messages.error(request, 'Access denied.')
        return redirect('home')
    
    cart_item = get_object_or_404(CartItem, id=item_id, buyer=request.user)
    
    if request.method == 'POST':
        quantity = Decimal(request.POST.get('quantity', 0))
        
        if quantity > cart_item.crop.quantity:
            messages.error(request, f'Only {cart_item.crop.quantity} {cart_item.crop.unit} available!')
        elif quantity <= 0:
            messages.error(request, 'Please enter a valid quantity.')
        else:
            cart_item.quantity = quantity
            cart_item.save()
            messages.success(request, 'Cart updated!')
    
    return redirect('view_cart')

@login_required
def remove_from_cart(request, item_id):
    if request.user.role != 'buyer':
        messages.error(request, 'Access denied.')
        return redirect('home')
    
    cart_item = get_object_or_404(CartItem, id=item_id, buyer=request.user)
    crop_name = cart_item.crop.name
    cart_item.delete()
    messages.success(request, f'Removed {crop_name} from cart!')
    
    return redirect('view_cart')

@login_required
def cart_checkout(request):
    if request.user.role != 'buyer':
        messages.error(request, 'Access denied. Buyers only.')
        return redirect('home')
    
    cart_items = CartItem.objects.filter(buyer=request.user).select_related('crop')
    
    if not cart_items.exists():
        messages.error(request, 'Your cart is empty!')
        return redirect('view_cart')
    
    for item in cart_items:
        if item.quantity > item.crop.quantity:
            messages.error(request, f'{item.crop.name}: Only {item.crop.quantity} {item.crop.unit} available!')
            return redirect('view_cart')
    
    if request.method == 'POST':
        delivery_address = request.POST.get('delivery_address')
        payment_method = request.POST.get('payment_method')
        
        if not delivery_address:
            messages.error(request, 'Please provide delivery address.')
            return redirect('view_cart')
        
        orders_created = []
        total_amount = Decimal('0')
        
        for item in cart_items:
            order_total = item.quantity * item.crop.price
            total_amount += order_total
            
            expected_date = timezone.now().date() + timedelta(days=6)
            
            order = Order.objects.create(
                buyer=request.user,
                crop=item.crop,
                quantity=item.quantity,
                total_price=order_total,
                payment_method=payment_method,
                delivery_address=delivery_address,
                status='pending'
            )
            orders_created.append(order)
        
        if payment_method == 'upi':
            return redirect('payment_upi', order_id=orders_created[0].id)
        else:
            for order in orders_created:
                order.crop.quantity -= order.quantity
                order.crop.save()
                order.status = 'pending'
                order.save()
            
            cart_items.delete()
            
            messages.success(request, f'Orders placed successfully! Total: ₹{total_amount}. Pay on delivery.')
            return redirect('order_history')
    
    total_amount = sum(item.total_price for item in cart_items)
    
    return render(request, 'myapp/cart_checkout.html', {
        'cart_items': cart_items,
        'total_amount': total_amount
    })

# ============ ORDER TRACKING VIEWS ============

@login_required
def order_history(request):
    if request.user.role != 'buyer':
        messages.error(request, 'Access denied. Buyers only.')
        return redirect('home')
    
    orders = Order.objects.filter(buyer=request.user).select_related('crop', 'crop__farmer').order_by('-created_at')
    
    return render(request, 'myapp/order_history.html', {'orders': orders})

@login_required
def track_order(request, order_id):
    order = get_object_or_404(Order, id=order_id, buyer=request.user)
    
    tracking_stages = [
        {'status': 'pending', 'label': 'Order Placed', 'icon': 'fa-shopping-cart'},
        {'status': 'confirmed', 'label': 'Confirmed', 'icon': 'fa-check-circle'},
        {'status': 'processing', 'label': 'Processing', 'icon': 'fa-cog'},
        {'status': 'shipped', 'label': 'Shipped', 'icon': 'fa-truck'},
        {'status': 'out_for_delivery', 'label': 'Out for Delivery', 'icon': 'fa-shipping-fast'},
        {'status': 'delivered', 'label': 'Delivered', 'icon': 'fa-box-open'},
    ]
    
    current_stage_index = 0
    for i, stage in enumerate(tracking_stages):
        if stage['status'] == order.tracking_status:
            current_stage_index = i
            break
    
    return render(request, 'myapp/track_order.html', {
        'order': order,
        'tracking_stages': tracking_stages,
        'current_stage_index': current_stage_index
    })    

def index(request):
    # allow ?city=CityName in the URL; default to New York
    city = request.GET.get("city", "warangal")

    # prefer an env var to avoid committing your API key
    api_key = os.environ.get("OPENWEATHER_API_KEY")

    url = "https://api.openweathermap.org/data/2.5/weather"
    params = {"q": city, "appid": api_key, "units": "metric"}  # use 'metric' for °C

    try:
        resp = requests.get(url, params=params, timeout=10)
        resp.raise_for_status()  # raises for 4xx/5xx
        data = resp.json()
    except requests.RequestException as exc:
        # render the template with an error message so you can see what went wrong
        return render(request, "weather.html", {"error": str(exc), "city": city})

    # Safely extract values (avoid KeyError if API shape changes)
    main = data.get("main", {})
    weather_item = data.get("weather", [{}])[0]

    city_weather = {
        "city": city,
        "temperature": main.get("temp"),
        "description": weather_item.get("description"),
        "icon": weather_item.get("icon"),
        "pressure" : main.get("pressure"),
        "humidity" : main.get("humidity")
    }

    # Logging helpful during development
    print(data)
    for k, v in city_weather.items():
        print(k, v)

    return render(request, "weather.html", {"city_weather": city_weather})

def adminDashboard(request) :
    return render(request,"AdminDashboard.html") 