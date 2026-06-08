from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required, permission_required
from django.http import JsonResponse, HttpResponseRedirect
from django.contrib import messages
from django.urls import reverse
from django.db.models import Sum, Count, Q
from django.utils import timezone
from datetime import timedelta
import json

from .models import (
    CriticalItemCategory, CriticalItem, PurchaseLimit, 
    Merchant, MerchantLocation, Inventory, Purchase
)
from .forms import (
    CriticalItemCategoryForm, CriticalItemForm, PurchaseLimitForm,
    MerchantForm, MerchantLocationForm, InventoryForm, PurchaseForm
)

# Critical Items Management Views
@login_required
@permission_required('supply_chain.view_criticalitem', raise_exception=True)
def critical_items_management(request):
    """View for managing critical items"""
    categories = CriticalItemCategory.objects.all()
    items = CriticalItem.objects.all().select_related('category')
    
    # Statistics
    total_categories = categories.count()
    total_items = items.count()
    active_items = items.filter(is_active=True).count()
    high_priority_items = items.filter(category__priority_level__gte=8).count()
    
    context = {
        'categories': categories,
        'items': items,
        'total_categories': total_categories,
        'total_items': total_items,
        'active_items': active_items,
        'high_priority_items': high_priority_items,
        'title': 'Critical Items Management'
    }
    
    return render(request, 'supply_chain/critical_items_management.html', context)

@login_required
@permission_required('supply_chain.add_criticalitemcategory', raise_exception=True)
def add_category(request):
    """View for adding a new critical item category"""
    if request.method == 'POST':
        form = CriticalItemCategoryForm(request.POST)
        if form.is_valid():
            category = form.save()
            messages.success(request, f'Category {category.name} added successfully.')
            return redirect('supply_chain:critical_items_management')
    else:
        form = CriticalItemCategoryForm()
    
    context = {
        'form': form,
        'title': 'Add Category'
    }
    
    return render(request, 'supply_chain/category_form.html', context)

@login_required
@permission_required('supply_chain.change_criticalitemcategory', raise_exception=True)
def edit_category(request, category_id):
    """View for editing a critical item category"""
    category = get_object_or_404(CriticalItemCategory, id=category_id)
    
    if request.method == 'POST':
        form = CriticalItemCategoryForm(request.POST, instance=category)
        if form.is_valid():
            form.save()
            messages.success(request, f'Category {category.name} updated successfully.')
            return redirect('supply_chain:critical_items_management')
    else:
        form = CriticalItemCategoryForm(instance=category)
    
    context = {
        'form': form,
        'category': category,
        'title': f'Edit Category: {category.name}'
    }
    
    return render(request, 'supply_chain/category_form.html', context)

@login_required
@permission_required('supply_chain.add_criticalitem', raise_exception=True)
def add_item(request):
    """View for adding a new critical item"""
    if request.method == 'POST':
        form = CriticalItemForm(request.POST, request.FILES)
        if form.is_valid():
            item = form.save()
            messages.success(request, f'Item {item.name} added successfully.')
            return redirect('supply_chain:critical_items_management')
    else:
        form = CriticalItemForm()
    
    context = {
        'form': form,
        'title': 'Add Critical Item'
    }
    
    return render(request, 'supply_chain/item_form.html', context)

@login_required
@permission_required('supply_chain.change_criticalitem', raise_exception=True)
def edit_item(request, item_id):
    """View for editing a critical item"""
    item = get_object_or_404(CriticalItem, id=item_id)
    
    if request.method == 'POST':
        form = CriticalItemForm(request.POST, request.FILES, instance=item)
        if form.is_valid():
            form.save()
            messages.success(request, f'Item {item.name} updated successfully.')
            return redirect('supply_chain:critical_items_management')
    else:
        form = CriticalItemForm(instance=item)
    
    context = {
        'form': form,
        'item': item,
        'title': f'Edit Item: {item.name}'
    }
    
    return render(request, 'supply_chain/item_form.html', context)

# Purchase Limits Management Views
@login_required
@permission_required('supply_chain.view_purchaselimit', raise_exception=True)
def purchase_limits(request):
    """View for managing purchase limits"""
    limits = PurchaseLimit.objects.all().select_related('item')
    items = CriticalItem.objects.filter(is_active=True)
    
    context = {
        'limits': limits,
        'items': items,
        'title': 'Purchase Limits Management'
    }
    
    return render(request, 'supply_chain/purchase_limits.html', context)

@login_required
@permission_required('supply_chain.add_purchaselimit', raise_exception=True)
def add_purchase_limit(request):
    """View for adding a new purchase limit"""
    if request.method == 'POST':
        form = PurchaseLimitForm(request.POST)
        if form.is_valid():
            limit = form.save()
            messages.success(request, f'Purchase limit for {limit.item.name} added successfully.')
            return redirect('supply_chain:purchase_limits')
    else:
        form = PurchaseLimitForm()
    
    context = {
        'form': form,
        'title': 'Add Purchase Limit'
    }
    
    return render(request, 'supply_chain/purchase_limit_form.html', context)

@login_required
@permission_required('supply_chain.change_purchaselimit', raise_exception=True)
def edit_purchase_limit(request, limit_id):
    """View for editing a purchase limit"""
    limit = get_object_or_404(PurchaseLimit, id=limit_id)
    
    if request.method == 'POST':
        form = PurchaseLimitForm(request.POST, instance=limit)
        if form.is_valid():
            form.save()
            messages.success(request, f'Purchase limit for {limit.item.name} updated successfully.')
            return redirect('supply_chain:purchase_limits')
    else:
        form = PurchaseLimitForm(instance=limit)
    
    context = {
        'form': form,
        'limit': limit,
        'title': f'Edit Purchase Limit: {limit.item.name}'
    }
    
    return render(request, 'supply_chain/purchase_limit_form.html', context)

# Inventory Tracking Views
@login_required
@permission_required('supply_chain.view_inventory', raise_exception=True)
def inventory_tracking(request):
    """View for tracking inventory across merchant locations"""
    inventories = Inventory.objects.all().select_related('item', 'location', 'location__merchant')
    merchants = Merchant.objects.filter(active=True)
    items = CriticalItem.objects.filter(is_active=True)
    
    # Filter by merchant if provided
    merchant_id = request.GET.get('merchant_id')
    if merchant_id:
        inventories = inventories.filter(location__merchant_id=merchant_id)
    
    # Filter by item if provided
    item_id = request.GET.get('item_id')
    if item_id:
        inventories = inventories.filter(item_id=item_id)
    
    # Low stock items (less than 10 units)
    low_stock = inventories.filter(quantity__lt=10).count()
    
    context = {
        'inventories': inventories,
        'merchants': merchants,
        'items': items,
        'low_stock': low_stock,
        'selected_merchant': merchant_id,
        'selected_item': item_id,
        'title': 'Inventory Tracking'
    }
    
    return render(request, 'supply_chain/inventory_tracking.html', context)

@login_required
@permission_required('supply_chain.add_inventory', raise_exception=True)
def update_inventory(request):
    """View for updating inventory"""
    if request.method == 'POST':
        form = InventoryForm(request.POST)
        if form.is_valid():
            inventory, created = Inventory.objects.update_or_create(
                location=form.cleaned_data['location'],
                item=form.cleaned_data['item'],
                defaults={'quantity': form.cleaned_data['quantity']}
            )
            action = 'added' if created else 'updated'
            messages.success(
                request, 
                f'Inventory for {inventory.item.name} at {inventory.location.name} {action} successfully.'
            )
            return redirect('supply_chain:inventory_tracking')
    else:
        form = InventoryForm()
    
    context = {
        'form': form,
        'title': 'Update Inventory'
    }
    
    return render(request, 'supply_chain/inventory_form.html', context)

# Purchase Records Views
@login_required
def purchase_records(request):
    """View for viewing and managing purchase records"""
    # For government officials - view all purchases
    if request.user.role.can_manage_critical_items:
        purchases = Purchase.objects.all().select_related('user', 'item', 'merchant_location')
    # For merchants - view only their purchases
    elif hasattr(request.user, 'merchant_profile'):
        merchant = request.user.merchant_profile
        purchases = Purchase.objects.filter(
            merchant_location__merchant=merchant
        ).select_related('user', 'item', 'merchant_location')
    # For regular users - view only their purchases
    else:
        purchases = Purchase.objects.filter(
            user=request.user
        ).select_related('item', 'merchant_location')
    
    # Filter by date range if provided
    start_date = request.GET.get('start_date')
    end_date = request.GET.get('end_date')
    
    if start_date and end_date:
        try:
            start_date = timezone.datetime.strptime(start_date, '%Y-%m-%d')
            end_date = timezone.datetime.strptime(end_date, '%Y-%m-%d')
            end_date = end_date.replace(hour=23, minute=59, second=59)
            
            purchases = purchases.filter(
                purchase_date__gte=start_date,
                purchase_date__lte=end_date
            )
        except ValueError:
            messages.error(request, 'Invalid date format. Please use YYYY-MM-DD.')
    
    context = {
        'purchases': purchases,
        'start_date': start_date,
        'end_date': end_date,
        'title': 'Purchase Records'
    }
    
    return render(request, 'supply_chain/purchase_records.html', context)

@login_required
@permission_required('supply_chain.add_purchase', raise_exception=True)
def record_purchase(request):
    """View for recording a new purchase"""
    if request.method == 'POST':
        form = PurchaseForm(request.POST)
        if form.is_valid():
            purchase = form.save(commit=False)
            
            # Check purchase limits
            item = purchase.item
            user = purchase.user
            quantity = purchase.quantity
            
            # Get active purchase limits for this item
            try:
                limit = PurchaseLimit.objects.get(
                    item=item,
                    active_from__lte=timezone.now(),
                    active_until__gte=timezone.now() if PurchaseLimit.active_until else True
                )
                
                # Check if purchase is allowed
                allowed, message = limit.can_purchase(user, quantity)
                
                if not allowed:
                    messages.error(request, message)
                    return redirect('supply_chain:record_purchase')
            except PurchaseLimit.DoesNotExist:
                # No limits set, purchase allowed
                pass
            
            # Save the purchase
            purchase.save()
            
            messages.success(request, f'Purchase of {quantity} {item.unit_of_measure}(s) of {item.name} recorded successfully.')
            return redirect('supply_chain:purchase_records')
    else:
        form = PurchaseForm()
    
    context = {
        'form': form,
        'title': 'Record Purchase'
    }
    
    return render(request, 'supply_chain/purchase_form.html', context)

# Merchant-specific Views
@login_required
def merchant_dashboard(request):
    """Dashboard for merchants"""
    # Ensure user is a merchant
    if not hasattr(request.user, 'merchant_profile'):
        messages.error(request, 'You do not have access to the merchant dashboard.')
        return redirect('dashboard:home')
    
    merchant = request.user.merchant_profile
    locations = MerchantLocation.objects.filter(merchant=merchant)
    
    # Recent inventory updates
    recent_inventory = Inventory.objects.filter(
        location__merchant=merchant
    ).select_related('item', 'location').order_by('-last_updated')[:10]
    
    # Recent purchases at merchant locations
    recent_purchases = Purchase.objects.filter(
        merchant_location__merchant=merchant
    ).select_related('user', 'item', 'merchant_location').order_by('-purchase_date')[:10]
    
    # Low stock alerts
    low_stock = Inventory.objects.filter(
        location__merchant=merchant,
        quantity__lt=10
    ).select_related('item', 'location')
    
    context = {
        'merchant': merchant,
        'locations': locations,
        'recent_inventory': recent_inventory,
        'recent_purchases': recent_purchases,
        'low_stock': low_stock,
        'title': 'Merchant Dashboard'
    }
    
    return render(request, 'supply_chain/merchant_dashboard.html', context)

# API Endpoints for AJAX
@login_required
def check_purchase_eligibility(request):
    """API endpoint to check if a user can purchase an item"""
    if request.method == 'POST':
        try:
            data = json.loads(request.body)
            user_id = data.get('user_id')
            item_id = data.get('item_id')
            quantity = float(data.get('quantity', 1))
            
            user = get_object_or_404(User, id=user_id)
            item = get_object_or_404(CriticalItem, id=item_id)
            
            # Get active purchase limits
            try:
                limit = PurchaseLimit.objects.get(
                    item=item,
                    active_from__lte=timezone.now(),
                    active_until__gte=timezone.now() if PurchaseLimit.active_until else True
                )
                
                allowed, message = limit.can_purchase(user, quantity)
                
                return JsonResponse({
                    'allowed': allowed,
                    'message': message
                })
            except PurchaseLimit.DoesNotExist:
                return JsonResponse({
                    'allowed': True,
                    'message': 'No purchase limits set for this item.'
                })
        except Exception as e:
            return JsonResponse({
                'error': str(e)
            }, status=400)
    
    return JsonResponse({'error': 'Invalid request method'}, status=405)

@login_required
def find_nearby_stock(request):
    """API endpoint to find nearby stores with stock of a specific item"""
    item_id = request.GET.get('item_id')
    postal_code = request.GET.get('postal_code')
    
    if not item_id or not postal_code:
        return JsonResponse({'error': 'Missing required parameters'}, status=400)
    
    # In a real application, we would use geocoding to find stores near the postal code
    # For this demo, we'll just return all stores with stock of the item
    item = get_object_or_404(CriticalItem, id=item_id)
    
    stores_with_stock = Inventory.objects.filter(
        item=item,
        quantity__gt=0
    ).select_related('location', 'location__merchant').order_by('-quantity')
    
    result = [{
        'store_name': inventory.location.name,
        'merchant': inventory.location.merchant.business_name,
        'address': inventory.location.address,
        'city': inventory.location.city,
        'postal_code': inventory.location.postal_code,
        'quantity': float(inventory.quantity),
        'unit': item.unit_of_measure,
        'last_updated': inventory.last_updated.strftime('%Y-%m-%d %H:%M')
    } for inventory in stores_with_stock]
    
    return JsonResponse({
        'item': item.name,
        'stores': result
    })
