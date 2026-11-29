from ast import Add
from gettext import install
import re
from decimal import Decimal, InvalidOperation
from django.db import transaction
from django.db.models import F
from django.shortcuts import get_object_or_404, render, redirect
from .models import Product, Cart, Cartitems, Category, SavedItem
from django.http import JsonResponse
from django.core import serializers
from . forms import AddressForm
from django.contrib import messages
from django.contrib.auth.decorators import login_required
import json
import uuid
from UserProfile.models import Address
from .forms import UpdateUserForm
from django.db.models import Q
# Create your views here.
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from .models import Cart
from api.services import OrderService
from api.payments.factory import PaymentFactory
from api.discounts.factory import DiscountFactory
from api.repositories import OrderRepository


def order_page(request):
    orders = Cart.objects.filter(user=request.user, completed=True)
    return render(request, 'storeapp/order.html', {'orders': orders})


def checkout_view(request, cart_id):
    cart = get_object_or_404(Cart, cart_id=cart_id, completed=False)

    if request.method == 'POST' and 'payment_method' in request.POST:
        payment_method = request.POST.get('payment_method', 'cod')
        promo_code = request.POST.get('promo_code', '')

        try:
            payment_strategy = PaymentFactory.get_strategy(payment_method)
            discount_strategy = DiscountFactory.get_discount_strategy(promo_code)
            order_repository = OrderRepository()

            order_service = OrderService(
                payment_strategy=payment_strategy,
                discount_strategy=discount_strategy,
                order_repository=order_repository
            )

            result = order_service.complete_order(cart)

            messages.success(
                request,
                f"{result['message']} | Paid: ${result['final_total']} (Original: ${result['original_total']})"
            )
            return redirect('order')

        except ValueError as e:
            messages.error(request, str(e))
            return redirect('checkout', cart_id=cart.cart_id)

    return render(request, 'storeapp/checkout.html', {'cart': cart})



def index(request):
    # try:
    #     cart = Cart.objects.get(session_id = request.session['nonuser'], completed=False)
    # except:
    #     request.session['nonuser'] = str(uuid.uuid4())
    #     cart = Cart.objects.create(session_id = request.session['nonuser'], completed=False)
        
    top_deal = Product.objects.filter(discount=True)
    categories = Category.objects.all()
    products = Product.objects.all()
    context = {'top_deals': top_deal, 'categories':categories, 'products':products }
    
    return render(request, 'storeapp/index.html', context)

def category(request, slug):
    category = Category.objects.get(slug=slug)
    products = Product.objects.filter(category=category)
    context = {'category': category, 'products': products}
    return render(request, 'storeapp/category.html', context)
    

def detail(request, slug):
    cart = Cart.objects.get(session_id = request.session['nonuser'], completed=False)
    product = Product.objects.get(slug=slug)
    similar_products = Product.objects.filter(category= product.category).exclude(slug=product.slug)
    counter = 0
    recently_viewed_products = None
    try:
        saveitem = SavedItem.objects.get(product=product)
        counter = 1
    except:
        saveitem = None
    if 'recently_viewed' in request.session:
        if slug in request.session['recently_viewed']:
            request.session['recently_viewed'].remove(slug)
        
        recently_viewed_products = Product.objects.filter(slug__in = request.session['recently_viewed'])
        request.session['recently_viewed'].insert(0, slug)
        if len(request.session['recently_viewed']) > 5:
            request.session['recently_viewed'].pop()
    
    else:
        request.session['recently_viewed'] = [slug]
    
    request.session.modified = True
    print(counter)
    cartitem = cart.items.filter(product=product).first()
    cart_quantity = cartitem.quantity if cartitem else 0
    available_stock = max(product.inventory - cart_quantity, 0)
    context = {
        'product': product,
        'cart': cart,
        'saveitem': saveitem,
        'counter': counter,
        'recently_viewed_products': recently_viewed_products,
        'similar_products': similar_products,
        'available_stock': available_stock,
    }
    return render(request, 'storeapp/detail.html', context)


def cart(request):
    cart = Cart.objects.get(session_id = request.session['nonuser'], completed=False)
    cartitems = cart.items.all()
    context = {'cart':cart, 'cartitems': cartitems}
    return render(request, 'storeapp/cart.html', context)


def updateCart(request):
    if request.method != 'POST':
        return JsonResponse({'error': 'POST required.'}, status=405)

    try:
        data = json.loads(request.body)
        product_id = data['p_id']
        action = data['action']
    except (json.JSONDecodeError, KeyError, TypeError):
        return JsonResponse({'error': 'Invalid request.'}, status=400)

    if action != 'add':
        return JsonResponse({'error': 'Unsupported cart action.'}, status=400)

    session_id = request.session.get('nonuser')
    if not session_id:
        return JsonResponse({'error': 'Your shopping session has expired.'}, status=400)

    with transaction.atomic():
        product = get_object_or_404(Product.objects.select_for_update(), pk=product_id)
        cart = get_object_or_404(Cart, session_id=session_id, completed=False)
        cartitem = Cartitems.objects.select_for_update().filter(cart=cart, product=product).first()
        current_quantity = cartitem.quantity if cartitem else 0

        if current_quantity >= product.inventory:
            return JsonResponse({
                'error': 'Not enough stock available.',
                'available': max(product.inventory - current_quantity, 0),
            }, status=409)

        if cartitem:
            cartitem.quantity += 1
            cartitem.save(update_fields=['quantity'])
        else:
            Cartitems.objects.create(cart=cart, product=product, quantity=1)

    return JsonResponse({
        'num_of_items': cart.num_of_items,
        'available': product.inventory - current_quantity - 1,
    })

def updateQuantity(request):
    if request.method != 'POST':
        return JsonResponse({'error': 'POST required.'}, status=405)

    try:
        data = json.loads(request.body)
        product_id = data['id']
        raw_quantity = data['qty']
        quantity = int(raw_quantity)
        if isinstance(raw_quantity, bool) or (
            isinstance(raw_quantity, float) and not raw_quantity.is_integer()
        ):
            raise ValueError
    except (json.JSONDecodeError, KeyError, TypeError, ValueError):
        return JsonResponse({'error': 'Invalid quantity.'}, status=400)

    if quantity < 0:
        return JsonResponse({'error': 'Quantity cannot be negative.'}, status=400)

    session_id = request.session.get('nonuser')
    if not session_id:
        return JsonResponse({'error': 'Your shopping session has expired.'}, status=400)

    with transaction.atomic():
        product = get_object_or_404(Product.objects.select_for_update(), pk=product_id)
        cart = get_object_or_404(Cart, session_id=session_id, completed=False)
        cartitem = Cartitems.objects.select_for_update().filter(cart=cart, product=product).first()

        if quantity > product.inventory:
            return JsonResponse({
                'error': 'Requested quantity exceeds available stock.',
                'available': product.inventory,
                'qty': cartitem.quantity if cartitem else 0,
            }, status=409)

        if quantity == 0:
            if cartitem:
                cartitem.delete()
        elif cartitem:
            cartitem.quantity = quantity
            cartitem.save(update_fields=['quantity'])
        else:
            Cartitems.objects.create(cart=cart, product=product, quantity=quantity)

    return JsonResponse({
        'num': cart.num_of_items,
        'qty': quantity,
        'price': product.price,
        'total': cart.cart_total,
    })

def deleteCartitems(request):
    data = json.loads(request.body)
    # customer = request.user.customer
    product_id = data['id']
    product = Product.objects.get(id=product_id)
    # cart, created = Cart.objects.get_or_create(owner=customer, completed=False)
    # cartitems, created = Cartitems.objects.get_or_create(product=product, cart=cart)
    
    cart = Cart.objects.get(session_id = request.session['nonuser'], completed=False)
    cartitems = Cartitems.objects.filter(product=product, cart=cart)
    print(cartitems)
    cartitems.delete()
    # cartitems.save()    # if cartitems:
    #     print('mmmdkd')
    #     cartitems.delete()
    #     cartitems.save()
    return JsonResponse(str(cartitems), safe=False)

@login_required(login_url='signin')
def checkout(request):
    form = None
    cart = Cart.objects.get(session_id = request.session['nonuser'], completed=False)
    cartitems = cart.items.all()
    out_of_stock_items = [
        item for item in cartitems
        if item.product is None or item.quantity > item.product.inventory
    ]
    customer = request.user.customer
    customer_address = Address.objects.filter(customer=customer)
    if customer_address:
        print(customer_address)
    else:
        form = AddressForm()
        if request.method == 'POST':
            form = AddressForm(request.POST)
            if form.is_valid():
                address = form.save(commit=False)
                address.customer = request.user.customer
                address.save()
                
                messages.info(request, 'Shipping info saved')
    
    context = {
        'cart': cart,
        'form': form,
        'cartitems': cartitems,
        'customer_address': customer_address,
        'out_of_stock_items': out_of_stock_items,
    }
    return render(request, 'storeapp/checkout.html', context)

@login_required(login_url='signin')
def account(request):
    customer = request.user.customer
    address = Address.objects.filter(customer=customer)
    context = {'customer': customer, 'address':address}
    return render(request, 'storeapp/account.html', context)

@login_required(login_url='signin')
def confirmPayment(request):
    if request.method != 'POST':
        return JsonResponse({'error': 'POST required.'}, status=405)

    try:
        data = json.loads(request.body)
        total = Decimal(str(data['total'])).quantize(Decimal('0.01'))
    except (json.JSONDecodeError, KeyError, TypeError, InvalidOperation):
        return JsonResponse({'error': 'Invalid payment total.'}, status=400)
    if not total.is_finite() or total < 0:
        return JsonResponse({'error': 'Invalid payment total.'}, status=400)

    session_id = request.session.get('nonuser')
    if not session_id:
        return JsonResponse({'error': 'Your shopping session has expired.'}, status=400)

    with transaction.atomic():
        cart = get_object_or_404(
            Cart.objects.select_for_update().prefetch_related('items__product'),
            session_id=session_id,
            completed=False,
        )
        cartitems = list(cart.items.all())
        expected_total = Decimal(str(cart.cart_total)).quantize(Decimal('0.01'))
        if not cartitems or total != expected_total:
            return JsonResponse({'error': 'There is an issue with your purchase.'}, status=400)

        if any(item.product_id is None for item in cartitems):
            return JsonResponse({
                'error': 'A cart item is no longer available. Remove it and try again.',
            }, status=409)

        quantities = {}
        for item in cartitems:
            quantities[item.product_id] = quantities.get(item.product_id, 0) + item.quantity

        products = Product.objects.select_for_update().in_bulk(quantities)
        unavailable = [
            products[product_id].name if product_id in products else 'Unavailable product'
            for product_id, quantity in quantities.items()
            if product_id not in products or products[product_id].inventory < quantity
        ]
        if unavailable:
            return JsonResponse({
                'error': 'Some items no longer have enough stock.',
                'products': unavailable,
            }, status=409)

        for product_id, quantity in quantities.items():
            Product.objects.filter(pk=product_id).update(inventory=F('inventory') - quantity)

        cart.completed = True
        cart.save(update_fields=['completed'])

    return JsonResponse({'success': True})

@login_required(login_url='signin')
def saveItems(request):
    customer = request.user.customer
    saveitems = SavedItem.objects.filter(owner=customer)
    context = {'saveitems':saveitems}
    return render(request, 'storeapp/saveitem.html', context)


@login_required(login_url='signin')
def order(request):
    customer = request.user.customer
    orders = Cart.objects.filter(owner=customer)
    context = {'orders':orders}
    return render(request, 'storeapp/order.html', context)


@login_required(login_url='signin')
def addSavedItems(request):
    if request.method=='POST':
        saveitems = None
        customer = request.user.customer
        data = json.loads(request.body)
        counter = data['counter']
        product_id = data['d']
        product = Product.objects.get(id=product_id)
        saveitems, created= SavedItem.objects.get_or_create(owner=customer, product=product)
        saveitems.added = 1
        saveitems.save()
        
        if counter == 0:
            new_counter = 0
            saveitems = SavedItem.objects.filter(owner=customer, product=product)
            saveitems.delete()
  
    if saveitems:
        print('mmmmmm')
        new_counter = 1
    else:
        print('00000000')
        new_counter = 0
    # print(new_counter)
    return JsonResponse(new_counter, safe=False)
 
def update_user_info(request):
    customer = request.user.customer
    form = UpdateUserForm(instance=customer)
    if request.method == 'POST':
        form = UpdateUserForm(request.POST, instance=customer)
        if form.is_valid():
            form.save()
            return redirect ('account')
    context = {'form': form}
    return render(request, 'storeapp/update_user.html', context)
    

def search(request):
    search_query = request.GET.get('search_query')
    products = Product.objects.filter(Q(name__icontains=search_query) | Q(category__title__icontains = search_query))
    context = {'products': products, 'search_query':search_query}
    return render(request, 'storeapp/search.html', context)