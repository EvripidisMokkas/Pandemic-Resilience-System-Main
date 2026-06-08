from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.http import HttpResponseForbidden, JsonResponse, HttpResponse
from django.utils import timezone
from django.db.models import Sum, Count, Avg, Q, F, Case, When, Value, IntegerField
from django.urls import reverse
from django.core.paginator import Paginator

from users.permissions import role_required
from users.models import User
from supply_chain.models import MerchantLocation, Inventory, Purchase, CriticalItem, PurchaseLimit
from .models import (MerchantRegistration, MerchantProfile, MerchantDocument, MerchantStaff,
                    ItemCategory, Item, InventoryItem, InventoryHistory,
                    CustomerVerification, EligibilityCheck, PurchaseRecord)
from .forms import (
    MerchantRegistrationForm, MerchantProfileForm, MerchantStaffForm,
    LocationForm, DocumentUploadForm, RegistrationUpdateForm
)

import csv
import uuid
import re
from datetime import datetime


# Merchant Registration and Onboarding Views
@login_required
def merchant_registration(request):
    """View for merchant registration"""
    # Check if user already has a registration or profile
    try:
        registration = MerchantRegistration.objects.get(user=request.user)
        return redirect('merchant:registration_status')
    except MerchantRegistration.DoesNotExist:
        pass
    
    try:
        profile = MerchantProfile.objects.get(user=request.user)
        return redirect('merchant:dashboard')
    except MerchantProfile.DoesNotExist:
        pass
    
    if request.method == 'POST':
        form = MerchantRegistrationForm(request.POST, request.FILES)
        if form.is_valid():
            registration = form.save(commit=False)
            registration.user = request.user
            registration.save()
            
            messages.success(request, 'Your merchant registration has been submitted successfully. We will review your application shortly.')
            return redirect('merchant:registration_status')
    else:
        form = MerchantRegistrationForm()
    
    return render(request, 'merchant/registration/registration_form.html', {
        'form': form,
        'title': 'Merchant Registration'
    })


@login_required
def registration_status(request):
    """View to check merchant registration status"""
    try:
        registration = MerchantRegistration.objects.get(user=request.user)
    except MerchantRegistration.DoesNotExist:
        return redirect('merchant:registration')
    
    # If already approved and profile exists, redirect to dashboard
    if registration.status == 'approved' and hasattr(request.user, 'merchant_profile'):
        return redirect('merchant:dashboard')
    
    return render(request, 'merchant/registration/registration_status.html', {
        'registration': registration,
        'title': 'Registration Status'
    })


@login_required
def update_registration(request, registration_id):
    """View to update registration with additional information"""
    registration = get_object_or_404(MerchantRegistration, id=registration_id, user=request.user)
    
    # Only allow updates for registrations requiring additional information
    if registration.status != 'additional_info':
        messages.error(request, 'This registration cannot be updated at this time.')
        return redirect('merchant:registration_status')
    
    if request.method == 'POST':
        form = RegistrationUpdateForm(request.POST, request.FILES, instance=registration)
        if form.is_valid():
            updated_registration = form.save(commit=False)
            updated_registration.status = 'pending'  # Reset to pending for review
            updated_registration.save()
            
            messages.success(request, 'Your registration has been updated successfully and will be reviewed again.')
            return redirect('merchant:registration_status')
    else:
        form = RegistrationUpdateForm(instance=registration)
    
    return render(request, 'merchant/registration/update_registration.html', {
        'form': form,
        'registration': registration,
        'title': 'Update Registration'
    })


# Merchant Dashboard and Profile Views
@login_required
@role_required('is_merchant')
def merchant_dashboard(request):
    """Main dashboard for merchant portal"""
    try:
        profile = MerchantProfile.objects.get(user=request.user)
    except MerchantProfile.DoesNotExist:
        return redirect('merchant:registration')
    
    # Get merchant locations
    locations = MerchantLocation.objects.filter(merchant=profile)
    
    # Get inventory statistics
    total_inventory = Inventory.objects.filter(location__in=locations).aggregate(
        total_items=Count('item', distinct=True),
        total_quantity=Sum('quantity'),
        low_stock_items=Count('item', filter=Q(quantity__lt=F('min_stock_level')))
    )
    
    # Get sales statistics for the last 30 days
    thirty_days_ago = timezone.now() - timezone.timedelta(days=30)
    recent_sales = Purchase.objects.filter(
        location__in=locations,
        purchase_date__gte=thirty_days_ago
    ).aggregate(
        total_sales=Count('id'),
        total_revenue=Sum('total_amount'),
        avg_transaction=Avg('total_amount')
    )
    
    # Get staff count
    staff_count = MerchantStaff.objects.filter(merchant=profile, is_active=True).count()
    
    context = {
        'profile': profile,
        'locations_count': locations.count(),
        'total_inventory': total_inventory,
        'recent_sales': recent_sales,
        'staff_count': staff_count,
        'title': 'Merchant Dashboard'
    }
    
    return render(request, 'merchant/dashboard/dashboard.html', context)


@login_required
@role_required('is_merchant')
def merchant_profile(request):
    """View merchant profile details"""
    try:
        profile = MerchantProfile.objects.get(user=request.user)
    except MerchantProfile.DoesNotExist:
        return redirect('merchant:registration')
    
    # Get merchant documents
    documents = MerchantDocument.objects.filter(merchant=profile)
    
    # Get merchant staff
    staff = MerchantStaff.objects.filter(merchant=profile)
    
    # Get merchant locations
    locations = MerchantLocation.objects.filter(merchant=profile)
    
    context = {
        'profile': profile,
        'documents': documents,
        'staff': staff,
        'locations': locations,
        'title': 'Merchant Profile'
    }
    
    return render(request, 'merchant/profile/profile_detail.html', context)


@login_required
@role_required('is_merchant')
def edit_merchant_profile(request):
    """Edit merchant profile"""
    try:
        profile = MerchantProfile.objects.get(user=request.user)
    except MerchantProfile.DoesNotExist:
        return redirect('merchant:registration')
    
    if request.method == 'POST':
        form = MerchantProfileForm(request.POST, instance=profile)
        if form.is_valid():
            form.save()
            messages.success(request, 'Your profile has been updated successfully.')
            return redirect('merchant:profile')
    else:
        form = MerchantProfileForm(instance=profile)
    
    return render(request, 'merchant/profile/edit_profile.html', {
        'form': form,
        'profile': profile,
        'title': 'Edit Profile'
    })


# Staff Management Views
@login_required
@role_required('is_merchant')
def staff_management(request):
    """View for managing merchant staff"""
    try:
        profile = MerchantProfile.objects.get(user=request.user)
    except MerchantProfile.DoesNotExist:
        return redirect('merchant:registration')
    
    # Check if user is a manager
    try:
        staff_record = MerchantStaff.objects.get(merchant=profile, user=request.user)
        if not staff_record.is_manager:
            messages.error(request, 'You do not have permission to manage staff.')
            return redirect('merchant:dashboard')
    except MerchantStaff.DoesNotExist:
        # This shouldn't happen normally, but as a fallback
        messages.error(request, 'Staff record not found.')
        return redirect('merchant:dashboard')
    
    staff = MerchantStaff.objects.filter(merchant=profile).order_by('-is_manager', 'position')
    
    return render(request, 'merchant/staff/staff_management.html', {
        'staff': staff,
        'profile': profile,
        'title': 'Staff Management'
    })


@login_required
@role_required('is_merchant')
def add_staff_member(request):
    """Add a new staff member"""
    try:
        profile = MerchantProfile.objects.get(user=request.user)
    except MerchantProfile.DoesNotExist:
        return redirect('merchant:registration')
    
    # Check if user is a manager
    try:
        staff_record = MerchantStaff.objects.get(merchant=profile, user=request.user)
        if not staff_record.is_manager:
            messages.error(request, 'You do not have permission to add staff.')
            return redirect('merchant:staff_management')
    except MerchantStaff.DoesNotExist:
        messages.error(request, 'Staff record not found.')
        return redirect('merchant:dashboard')
    
    if request.method == 'POST':
        form = MerchantStaffForm(request.POST)
        if form.is_valid():
            staff = form.save(commit=False)
            staff.merchant = profile
            staff.save()
            messages.success(request, f'Staff member {staff.user.full_name} added successfully.')
            return redirect('merchant:staff_management')
    else:
        form = MerchantStaffForm()
    
    return render(request, 'merchant/staff/add_staff.html', {
        'form': form,
        'profile': profile,
        'title': 'Add Staff Member'
    })


@login_required
@role_required('is_merchant')
def edit_staff_member(request, staff_id):
    """Edit a staff member"""
    try:
        profile = MerchantProfile.objects.get(user=request.user)
    except MerchantProfile.DoesNotExist:
        return redirect('merchant:registration')
    
    # Check if user is a manager
    try:
        user_staff_record = MerchantStaff.objects.get(merchant=profile, user=request.user)
        if not user_staff_record.is_manager:
            messages.error(request, 'You do not have permission to edit staff.')
            return redirect('merchant:staff_management')
    except MerchantStaff.DoesNotExist:
        messages.error(request, 'Staff record not found.')
        return redirect('merchant:dashboard')
    
    staff = get_object_or_404(MerchantStaff, id=staff_id, merchant=profile)
    
    if request.method == 'POST':
        form = MerchantStaffForm(request.POST, instance=staff)
        if form.is_valid():
            form.save()
            messages.success(request, f'Staff member {staff.user.full_name} updated successfully.')
            return redirect('merchant:staff_management')
    else:
        form = MerchantStaffForm(instance=staff)
    
    return render(request, 'merchant/staff/edit_staff.html', {
        'form': form,
        'staff': staff,
        'profile': profile,
        'title': 'Edit Staff Member'
    })


@login_required
@role_required('is_merchant')
def deactivate_staff_member(request, staff_id):
    """Deactivate a staff member"""
    try:
        profile = MerchantProfile.objects.get(user=request.user)
    except MerchantProfile.DoesNotExist:
        return redirect('merchant:registration')
    
    # Check if user is a manager
    try:
        user_staff_record = MerchantStaff.objects.get(merchant=profile, user=request.user)
        if not user_staff_record.is_manager:
            messages.error(request, 'You do not have permission to deactivate staff.')
            return redirect('merchant:staff_management')
    except MerchantStaff.DoesNotExist:
        messages.error(request, 'Staff record not found.')
        return redirect('merchant:dashboard')
    
    staff = get_object_or_404(MerchantStaff, id=staff_id, merchant=profile)
    
    # Don't allow deactivating self
    if staff.user == request.user:
        messages.error(request, 'You cannot deactivate your own account.')
        return redirect('merchant:staff_management')
    
    staff.is_active = False
    staff.save()
    
    messages.success(request, f'Staff member {staff.user.full_name} has been deactivated.')
    return redirect('merchant:staff_management')


# Location Management Views
@login_required
@role_required('is_merchant')
def location_management(request):
    """View for managing merchant locations"""
    try:
        profile = MerchantProfile.objects.get(user=request.user)
    except MerchantProfile.DoesNotExist:
        return redirect('merchant:registration')
    
    locations = MerchantLocation.objects.filter(merchant=profile)
    
    return render(request, 'merchant/locations/location_management.html', {
        'locations': locations,
        'profile': profile,
        'title': 'Location Management'
    })


@login_required
@role_required('is_merchant')
def add_location(request):
    """Add a new merchant location"""
    try:
        profile = MerchantProfile.objects.get(user=request.user)
    except MerchantProfile.DoesNotExist:
        return redirect('merchant:registration')
    
    if request.method == 'POST':
        form = LocationForm(request.POST)
        if form.is_valid():
            location = form.save(commit=False)
            location.merchant = profile
            location.save()
            messages.success(request, f'Location {location.name} added successfully.')
            return redirect('merchant:locations')
    else:
        form = LocationForm()
    
    return render(request, 'merchant/locations/add_location.html', {
        'form': form,
        'profile': profile,
        'title': 'Add Location'
    })


@login_required
@role_required('is_merchant')
def edit_location(request, location_id):
    """Edit a merchant location"""
    try:
        profile = MerchantProfile.objects.get(user=request.user)
    except MerchantProfile.DoesNotExist:
        return redirect('merchant:registration')
    
    location = get_object_or_404(MerchantLocation, id=location_id, merchant=profile)
    
    if request.method == 'POST':
        form = LocationForm(request.POST, instance=location)
        if form.is_valid():
            form.save()
            messages.success(request, f'Location {location.name} updated successfully.')
            return redirect('merchant:locations')
    else:
        form = LocationForm(instance=location)
    
    return render(request, 'merchant/locations/edit_location.html', {
        'form': form,
        'location': location,
        'profile': profile,
        'title': 'Edit Location'
    })


@login_required
@role_required('is_merchant')
def deactivate_location(request, location_id):
    """Deactivate a merchant location"""
    try:
        profile = MerchantProfile.objects.get(user=request.user)
    except MerchantProfile.DoesNotExist:
        return redirect('merchant:registration')
    
    location = get_object_or_404(MerchantLocation, id=location_id, merchant=profile)
    
    location.is_active = False
    location.save()
    
    messages.success(request, f'Location {location.name} has been deactivated.')
    return redirect('merchant:locations')


# Document Management Views
@login_required
@role_required('is_merchant')
def document_management(request):
    """View for managing merchant documents"""
    try:
        profile = MerchantProfile.objects.get(user=request.user)
    except MerchantProfile.DoesNotExist:
        return redirect('merchant:registration')
    
    documents = MerchantDocument.objects.filter(merchant=profile)
    
    return render(request, 'merchant/documents/document_management.html', {
        'documents': documents,
        'profile': profile,
        'title': 'Document Management'
    })


@login_required
@role_required('is_merchant')
def upload_document(request):
    """Upload a new merchant document"""
    try:
        profile = MerchantProfile.objects.get(user=request.user)
    except MerchantProfile.DoesNotExist:
        return redirect('merchant:registration')
    
    if request.method == 'POST':
        form = DocumentUploadForm(request.POST, request.FILES)
        if form.is_valid():
            document = form.save(commit=False)
            document.merchant = profile
            document.save()
            messages.success(request, f'Document {document.title} uploaded successfully.')
            return redirect('merchant:documents')
    else:
        form = DocumentUploadForm()
    
    return render(request, 'merchant/documents/upload_document.html', {
        'form': form,
        'profile': profile,
        'title': 'Upload Document'
    })


@login_required
@role_required('is_merchant')
def view_document(request, document_id):
    """View document details"""
    try:
        profile = MerchantProfile.objects.get(user=request.user)
    except MerchantProfile.DoesNotExist:
        return redirect('merchant:registration')
    
    document = get_object_or_404(MerchantDocument, id=document_id, merchant=profile)
    
    return render(request, 'merchant/documents/view_document.html', {
        'document': document,
        'profile': profile,
        'title': f'Document: {document.title}'
    })


# Inventory Management Views
@login_required
@role_required('is_merchant')
def inventory_management(request):
    """View for managing inventory items"""
    try:
        merchant = MerchantProfile.objects.get(user=request.user)
    except MerchantProfile.DoesNotExist:
        return redirect('merchant:registration')
    
    # Get all merchant locations
    locations = merchant.get_locations()
    
    # Get filter parameters
    category_id = request.GET.get('category')
    location_id = request.GET.get('location')
    status = request.GET.get('status')
    critical = request.GET.get('critical')
    
    # Base query
    inventory_query = InventoryItem.objects.filter(merchant=merchant)
    
    # Apply filters
    if category_id:
        inventory_query = inventory_query.filter(item__category_id=category_id)
    
    if location_id:
        inventory_query = inventory_query.filter(location_id=location_id)
    
    if status == 'in_stock':
        inventory_query = inventory_query.filter(
            quantity__gt=F('item__low_stock_threshold')
        )
    elif status == 'low_stock':
        inventory_query = inventory_query.filter(
            quantity__gt=0, 
            quantity__lte=F('item__low_stock_threshold')
        )
    elif status == 'out_of_stock':
        inventory_query = inventory_query.filter(quantity=0)
    
    if critical == 'critical':
        inventory_query = inventory_query.filter(item__is_critical=True)
    elif critical == 'non_critical':
        inventory_query = inventory_query.filter(item__is_critical=False)
    
    # Paginate results
    paginator = Paginator(inventory_query.order_by('item__name'), 20)
    page = request.GET.get('page')
    inventory_items = paginator.get_page(page)
    
    # Get categories for the filter
    categories = ItemCategory.objects.filter(merchant=merchant, is_active=True)
    
    # Get all items for the add item modal
    all_items = Item.objects.filter(merchant=merchant, is_active=True)
    
    # Calculate inventory statistics
    total_items = Item.objects.filter(merchant=merchant, is_active=True).count()
    
    # Count items by status
    in_stock_items = inventory_query.filter(
        quantity__gt=F('item__low_stock_threshold')
    ).values('item').distinct().count()
    
    low_stock_items = inventory_query.filter(
        quantity__gt=0, 
        quantity__lte=F('item__low_stock_threshold')
    ).values('item').distinct().count()
    
    out_of_stock_items = inventory_query.filter(
        quantity=0
    ).values('item').distinct().count()
    
    # Calculate percentages for progress bars
    in_stock_percentage = int((in_stock_items / total_items * 100) if total_items > 0 else 0)
    low_stock_percentage = int((low_stock_items / total_items * 100) if total_items > 0 else 0)
    out_of_stock_percentage = int((out_of_stock_items / total_items * 100) if total_items > 0 else 0)
    
    context = {
        'inventory_items': inventory_items,
        'locations': locations,
        'categories': categories,
        'all_items': all_items,
        'total_items': total_items,
        'in_stock_items': in_stock_items,
        'low_stock_items': low_stock_items,
        'out_of_stock_items': out_of_stock_items,
        'in_stock_percentage': in_stock_percentage,
        'low_stock_percentage': low_stock_percentage,
        'out_of_stock_percentage': out_of_stock_percentage,
        'title': 'Inventory Management'
    }
    
    return render(request, 'merchant/inventory/inventory_management.html', context)


@login_required
@role_required('is_merchant')
def add_inventory(request):
    """Add a new inventory item"""
    try:
        merchant = MerchantProfile.objects.get(user=request.user)
    except MerchantProfile.DoesNotExist:
        return redirect('merchant:registration')
    
    if request.method == 'POST':
        item_id = request.POST.get('item_id')
        location_id = request.POST.get('location_id')
        quantity = request.POST.get('quantity')
        notes = request.POST.get('notes', '')
        
        # Validate inputs
        if not all([item_id, location_id, quantity]):
            messages.error(request, 'All fields are required')
            return redirect('merchant:inventory')
        
        try:
            item = Item.objects.get(id=item_id, merchant=merchant)
            location = MerchantLocation.objects.get(id=location_id, merchant__user=request.user)
            quantity = int(quantity)
            
            # Check if inventory item already exists
            inventory_item, created = InventoryItem.objects.get_or_create(
                merchant=merchant,
                item=item,
                location=location,
                defaults={'quantity': 0}
            )
            
            # Update quantity and create history record
            inventory_item.update_quantity(
                quantity, 
                'restock' if created else 'inventory_count', 
                notes,
                request.user
            )
            
            if created:
                messages.success(request, f'Added {item.name} to inventory at {location.name}')
            else:
                messages.success(request, f'Updated quantity for {item.name} at {location.name}')
                
        except (Item.DoesNotExist, MerchantLocation.DoesNotExist, ValueError) as e:
            messages.error(request, f'Error adding inventory item: {str(e)}')
    
    return redirect('merchant:inventory')


@login_required
@role_required('is_merchant')
def update_inventory(request, inventory_id):
    """Update inventory quantity"""
    try:
        merchant = MerchantProfile.objects.get(user=request.user)
    except MerchantProfile.DoesNotExist:
        return redirect('merchant:registration')
    
    inventory_item = get_object_or_404(InventoryItem, id=inventory_id, merchant=merchant)
    
    if request.method == 'POST':
        quantity = request.POST.get('quantity')
        reason = request.POST.get('reason')
        notes = request.POST.get('notes', '')
        
        try:
            quantity = int(quantity)
            
            # Update quantity and create history record
            inventory_item.update_quantity(quantity, reason, notes, request.user)
            
            messages.success(request, f'Updated quantity for {inventory_item.item.name}')
            
        except ValueError:
            messages.error(request, 'Invalid quantity value')
    
    return redirect('merchant:inventory')


@login_required
@role_required('is_merchant')
def export_inventory(request):
    """Export inventory data to CSV"""
    try:
        merchant = MerchantProfile.objects.get(user=request.user)
    except MerchantProfile.DoesNotExist:
        return redirect('merchant:registration')
    
    # Get filter parameters (same as in inventory_management view)
    category_id = request.GET.get('category')
    location_id = request.GET.get('location')
    status = request.GET.get('status')
    critical = request.GET.get('critical')
    
    # Base query
    inventory_query = InventoryItem.objects.filter(merchant=merchant)
    
    # Apply filters (same logic as in inventory_management view)
    if category_id:
        inventory_query = inventory_query.filter(item__category_id=category_id)
    
    if location_id:
        inventory_query = inventory_query.filter(location_id=location_id)
    
    if status == 'in_stock':
        inventory_query = inventory_query.filter(
            quantity__gt=F('item__low_stock_threshold')
        )
    elif status == 'low_stock':
        inventory_query = inventory_query.filter(
            quantity__gt=0, 
            quantity__lte=F('item__low_stock_threshold')
        )
    elif status == 'out_of_stock':
        inventory_query = inventory_query.filter(quantity=0)
    
    if critical == 'critical':
        inventory_query = inventory_query.filter(item__is_critical=True)
    elif critical == 'non_critical':
        inventory_query = inventory_query.filter(item__is_critical=False)
    
    # Create the HttpResponse with CSV content
    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    response = HttpResponse(content_type='text/csv')
    response['Content-Disposition'] = f'attachment; filename="inventory_export_{timestamp}.csv"'
    
    # Create CSV writer
    writer = csv.writer(response)
    
    # Write header
    writer.writerow([
        'Item Name', 'SKU', 'Category', 'Location', 'Quantity', 'Status',
        'Critical Item', 'Last Updated'
    ])
    
    # Write data
    for item in inventory_query.select_related('item', 'item__category', 'location'):
        status = 'Out of Stock' if item.quantity <= 0 else \
                'Low Stock' if item.quantity <= item.item.low_stock_threshold else \
                'In Stock'
                
        writer.writerow([
            item.item.name,
            item.item.sku,
            item.item.category.name if item.item.category else 'Uncategorized',
            item.location.name,
            item.quantity,
            status,
            'Yes' if item.item.is_critical else 'No',
            item.last_updated.strftime('%Y-%m-%d %H:%M')
        ])
    
    return response


# Item Management Views
@login_required
@role_required('is_merchant')
def item_management(request):
    """View for managing inventory items"""
    try:
        merchant = MerchantProfile.objects.get(user=request.user)
    except MerchantProfile.DoesNotExist:
        return redirect('merchant:registration')
    
    # Get filter parameters
    category_id = request.GET.get('category')
    status = request.GET.get('status')
    search = request.GET.get('search', '')
    
    # Base query
    items_query = Item.objects.filter(merchant=merchant)
    
    # Apply filters
    if category_id:
        items_query = items_query.filter(category_id=category_id)
    
    if status == 'active':
        items_query = items_query.filter(is_active=True)
    elif status == 'inactive':
        items_query = items_query.filter(is_active=False)
    
    if search:
        items_query = items_query.filter(
            Q(name__icontains=search) | 
            Q(sku__icontains=search) | 
            Q(description__icontains=search)
        )
    
    # Paginate results
    paginator = Paginator(items_query.order_by('name'), 20)
    page = request.GET.get('page')
    items = paginator.get_page(page)
    
    # Get categories for the filter
    categories = ItemCategory.objects.filter(merchant=merchant, is_active=True)
    
    # Get critical items for linking
    critical_items = CriticalItem.objects.all()
    
    context = {
        'items': items,
        'categories': categories,
        'critical_items': critical_items,
        'search_term': search,
        'title': 'Item Management'
    }
    
    return render(request, 'merchant/inventory/item_management.html', context)


@login_required
@role_required('is_merchant')
def create_item(request):
    """Create a new inventory item"""
    try:
        merchant = MerchantProfile.objects.get(user=request.user)
    except MerchantProfile.DoesNotExist:
        return redirect('merchant:registration')
    
    if request.method == 'POST':
        name = request.POST.get('name')
        sku = request.POST.get('sku')
        category_id = request.POST.get('category_id')
        description = request.POST.get('description', '')
        low_stock_threshold = request.POST.get('low_stock_threshold', 5)
        is_critical = request.POST.get('is_critical') == 'on'
        
        # Validate inputs
        if not all([name, sku]):
            messages.error(request, 'Item name and SKU are required')
            return redirect('merchant:items')
        
        # Check if SKU already exists
        if Item.objects.filter(merchant=merchant, sku=sku).exists():
            messages.error(request, f'An item with SKU {sku} already exists')
            return redirect('merchant:items')
        
        try:
            # Get category if specified
            category = None
            if category_id:
                category = ItemCategory.objects.get(id=category_id, merchant=merchant)
            
            # Create the item
            item = Item.objects.create(
                merchant=merchant,
                name=name,
                sku=sku,
                category=category,
                description=description,
                low_stock_threshold=int(low_stock_threshold),
                is_critical=is_critical
            )
            
            messages.success(request, f'Created new item: {item.name}')
            
            # Check if this was called from the inventory add modal
            if request.POST.get('from_inventory'):
                return redirect('merchant:inventory')
                
        except Exception as e:
            messages.error(request, f'Error creating item: {str(e)}')
    
    return redirect('merchant:items')


@login_required
@role_required('is_merchant')
def edit_item(request, item_id):
    """Edit an inventory item"""
    try:
        merchant = MerchantProfile.objects.get(user=request.user)
    except MerchantProfile.DoesNotExist:
        return redirect('merchant:registration')
    
    item = get_object_or_404(Item, id=item_id, merchant=merchant)
    
    if request.method == 'POST':
        name = request.POST.get('name')
        sku = request.POST.get('sku')
        category_id = request.POST.get('category_id')
        description = request.POST.get('description', '')
        low_stock_threshold = request.POST.get('low_stock_threshold', 5)
        is_critical = request.POST.get('is_critical') == 'on'
        critical_item_id = request.POST.get('critical_item_id')
        
        # Validate inputs
        if not all([name, sku]):
            messages.error(request, 'Item name and SKU are required')
            return redirect('merchant:items')
        
        # Check if SKU already exists for another item
        if Item.objects.filter(merchant=merchant, sku=sku).exclude(id=item_id).exists():
            messages.error(request, f'Another item with SKU {sku} already exists')
            return redirect('merchant:items')
        
        try:
            # Get category if specified
            category = None
            if category_id:
                category = ItemCategory.objects.get(id=category_id, merchant=merchant)
            
            # Get critical item if specified and is_critical is True
            critical_item = None
            if is_critical and critical_item_id:
                critical_item = CriticalItem.objects.get(id=critical_item_id)
            
            # Update the item
            item.name = name
            item.sku = sku
            item.category = category
            item.description = description
            item.low_stock_threshold = int(low_stock_threshold)
            item.is_critical = is_critical
            item.critical_item = critical_item
            item.save()
            
            messages.success(request, f'Updated item: {item.name}')
                
        except Exception as e:
            messages.error(request, f'Error updating item: {str(e)}')
    
    return redirect('merchant:items')


@login_required
@role_required('is_merchant')
def deactivate_item(request, item_id):
    """Deactivate (or reactivate) an inventory item"""
    try:
        merchant = MerchantProfile.objects.get(user=request.user)
    except MerchantProfile.DoesNotExist:
        return redirect('merchant:registration')
    
    item = get_object_or_404(Item, id=item_id, merchant=merchant)
    
    # Toggle active status
    item.is_active = not item.is_active
    item.save()
    
    status = 'activated' if item.is_active else 'deactivated'
    messages.success(request, f'Item {item.name} has been {status}')
    
    return redirect('merchant:items')


# Category Management Views
@login_required
@role_required('is_merchant')
def category_management(request):
    """View for managing item categories"""
    try:
        merchant = MerchantProfile.objects.get(user=request.user)
    except MerchantProfile.DoesNotExist:
        return redirect('merchant:registration')
    
    categories = ItemCategory.objects.filter(merchant=merchant).order_by('name')
    
    context = {
        'categories': categories,
        'title': 'Category Management'
    }
    
    return render(request, 'merchant/inventory/category_management.html', context)


@login_required
@role_required('is_merchant')
def create_category(request):
    """Create a new item category"""
    try:
        merchant = MerchantProfile.objects.get(user=request.user)
    except MerchantProfile.DoesNotExist:
        return redirect('merchant:registration')
    
    if request.method == 'POST':
        name = request.POST.get('name')
        description = request.POST.get('description', '')
        
        # Validate inputs
        if not name:
            messages.error(request, 'Category name is required')
            return redirect('merchant:categories')
        
        # Check if category already exists
        if ItemCategory.objects.filter(merchant=merchant, name=name).exists():
            messages.error(request, f'A category named {name} already exists')
            return redirect('merchant:categories')
        
        try:
            # Create the category
            category = ItemCategory.objects.create(
                merchant=merchant,
                name=name,
                description=description
            )
            
            messages.success(request, f'Created new category: {category.name}')
                
        except Exception as e:
            messages.error(request, f'Error creating category: {str(e)}')
    
    return redirect('merchant:categories')


@login_required
@role_required('is_merchant')
def edit_category(request, category_id):
    """Edit an item category"""
    try:
        profile = MerchantProfile.objects.get(user=request.user)
    except MerchantProfile.DoesNotExist:
        return redirect('merchant:registration')
    
    category = get_object_or_404(ItemCategory, id=category_id, merchant=profile)
    
    if request.method == 'POST':
        name = request.POST.get('name')
        description = request.POST.get('description')
        is_critical = request.POST.get('is_critical') == 'on'
        
        if not name:
            messages.error(request, 'Category name is required.')
            return redirect('merchant:edit_category', category_id=category.id)
        
        # Check if category name is unique for this merchant
        if ItemCategory.objects.filter(merchant=profile, name=name).exclude(id=category.id).exists():
            messages.error(request, f'A category with the name "{name}" already exists.')
            return redirect('merchant:edit_category', category_id=category.id)
        
        # Update category
        category.name = name
        category.description = description
        category.is_critical = is_critical
        category.save()
        
        messages.success(request, f'Category "{category.name}" has been updated successfully.')
        return redirect('merchant:categories')
    
    return render(request, 'merchant/inventory/edit_category.html', {
        'category': category,
        'title': 'Edit Category'
    })


# Customer Verification Views
@login_required
@role_required('is_merchant')
def customer_verification(request):
    """Main customer verification view"""
    try:
        merchant = MerchantProfile.objects.get(user=request.user)
    except MerchantProfile.DoesNotExist:
        return redirect('merchant:registration')
    
    # Get merchant locations
    locations = merchant.get_locations()
    
    # Get all critical items for eligibility checking
    critical_items = CriticalItem.objects.filter(is_active=True).select_related('category')
    
    context = {
        'merchant': merchant,
        'locations': locations,
        'critical_items': critical_items,
        'title': 'Customer Verification'
    }
    
    return render(request, 'merchant/verification/customer_verification.html', context)


@login_required
@role_required('is_merchant')
def verify_customer(request):
    """Verify a customer's PRS-ID"""
    if request.method != 'POST':
        return redirect('merchant:customer_verification')
    
    try:
        merchant = MerchantProfile.objects.get(user=request.user)
    except MerchantProfile.DoesNotExist:
        return redirect('merchant:registration')
    
    # Get merchant locations
    locations = merchant.get_locations()
    critical_items = CriticalItem.objects.filter(is_active=True).select_related('category')
    
    # Get the first location as default (can be improved in the future)
    default_location = locations.first()
    if not default_location:
        messages.error(request, 'You need to set up at least one location before verifying customers.')
        return redirect('merchant:locations')
    
    # Get the PRS-ID from the form
    prs_id = request.POST.get('prs_id', '').strip()
    
    # Create the context with basic information
    context = {
        'merchant': merchant,
        'locations': locations,
        'critical_items': critical_items,
        'title': 'Customer Verification'
    }
    
    # Validate PRS-ID format
    prs_id_pattern = r'^PRS-\d{8}-\d{4}$'
    if not re.match(prs_id_pattern, prs_id):
        # Record failed verification attempt
        verification = CustomerVerification.objects.create(
            merchant=merchant,
            location=default_location,
            prs_id=prs_id,
            status='invalid_id',
            verified_by=request.user,
            notes='Invalid PRS-ID format'
        )
        
        context['verification_error'] = 'Invalid PRS-ID format. Please enter a valid PRS-ID (PRS-YYYYMMDD-XXXX).'
        return render(request, 'merchant/verification/customer_verification.html', context)
    
    # Try to find the customer
    try:
        customer = User.objects.get(prs_id=prs_id)
        
        # Record successful verification
        verification = CustomerVerification.objects.create(
            merchant=merchant,
            location=default_location,
            prs_id=prs_id,
            status='verified',
            verified_by=request.user,
            customer=customer
        )
        
        # Get recent purchases for this customer
        recent_purchases = Purchase.objects.filter(
            user=customer
        ).select_related('item', 'merchant_location').order_by('-purchase_date')[:5]
        
        context.update({
            'customer': customer,
            'recent_purchases': recent_purchases,
        })
        
        return render(request, 'merchant/verification/customer_verification.html', context)
        
    except User.DoesNotExist:
        # Record failed verification attempt
        verification = CustomerVerification.objects.create(
            merchant=merchant,
            location=default_location,
            prs_id=prs_id,
            status='not_found',
            verified_by=request.user,
            notes='Customer not found'
        )
        
        context['verification_error'] = 'No customer found with this PRS-ID. Please check and try again.'
        return render(request, 'merchant/verification/customer_verification.html', context)


@login_required
@role_required('is_merchant')
def check_eligibility(request):
    """Check if a customer is eligible to purchase a critical item"""
    if request.method != 'POST':
        return redirect('merchant:customer_verification')
    
    try:
        merchant = MerchantProfile.objects.get(user=request.user)
    except MerchantProfile.DoesNotExist:
        return redirect('merchant:registration')
    
    # Get form data
    prs_id = request.POST.get('prs_id', '').strip()
    item_id = request.POST.get('item_id')
    quantity = request.POST.get('quantity', 1)
    
    # Validate inputs
    if not all([prs_id, item_id, quantity]):
        messages.error(request, 'All fields are required')
        return redirect('merchant:customer_verification')
    
    try:
        quantity = float(quantity)
        item = CriticalItem.objects.get(id=item_id)
    except (ValueError, CriticalItem.DoesNotExist):
        messages.error(request, 'Invalid item or quantity')
        return redirect('merchant:customer_verification')
    
    # Find the customer
    try:
        customer = User.objects.get(prs_id=prs_id)
    except User.DoesNotExist:
        messages.error(request, 'Customer not found. Please verify the customer first.')
        return redirect('merchant:customer_verification')
    
    # Get the latest verification for this customer
    try:
        verification = CustomerVerification.objects.filter(
            merchant=merchant,
            prs_id=prs_id,
            status='verified'
        ).latest('timestamp')
    except CustomerVerification.DoesNotExist:
        messages.error(request, 'Please verify the customer first.')
        return redirect('merchant:customer_verification')
    
    # Get purchase limits for this item
    purchase_limits = PurchaseLimit.objects.filter(
        item=item,
        active_from__lte=timezone.now()
    ).filter(
        Q(active_until__isnull=True) | Q(active_until__gt=timezone.now())
    )
    
    # Check eligibility against each limit
    can_purchase = True
    eligibility_message = "No purchase restrictions apply."
    
    for limit in purchase_limits:
        can_purchase_this_limit, message = limit.can_purchase(customer, quantity)
        if not can_purchase_this_limit:
            can_purchase = False
            eligibility_message = message
            break
    
    # Record the eligibility check
    eligibility_check = EligibilityCheck.objects.create(
        verification=verification,
        item=item,
        quantity_requested=quantity,
        result='eligible' if can_purchase else 'quantity_limit',
        message=eligibility_message,
        checked_by=request.user
    )
    
    # Get recent purchases for this customer
    recent_purchases = Purchase.objects.filter(
        user=customer
    ).select_related('item', 'merchant_location').order_by('-purchase_date')[:5]
    
    # Get merchant locations
    locations = merchant.get_locations()
    critical_items = CriticalItem.objects.filter(is_active=True).select_related('category')
    
    context = {
        'merchant': merchant,
        'locations': locations,
        'critical_items': critical_items,
        'customer': customer,
        'selected_item': item,
        'purchase_limits': purchase_limits,
        'can_purchase': can_purchase,
        'eligibility_message': eligibility_message,
        'quantity': quantity,
        'recent_purchases': recent_purchases,
        'title': 'Customer Verification'
    }
    
    return render(request, 'merchant/verification/customer_verification.html', context)


@login_required
@role_required('is_merchant')
def record_purchase(request):
    """Record a purchase for a customer"""
    if request.method != 'POST':
        return redirect('merchant:customer_verification')
    
    try:
        merchant = MerchantProfile.objects.get(user=request.user)
    except MerchantProfile.DoesNotExist:
        return redirect('merchant:registration')
    
    # Get form data
    prs_id = request.POST.get('prs_id', '').strip()
    item_id = request.POST.get('item_id')
    quantity = request.POST.get('quantity', 1)
    location_id = request.POST.get('location_id')
    notes = request.POST.get('notes', '')
    
    # Validate inputs
    if not all([prs_id, item_id, quantity, location_id]):
        messages.error(request, 'All fields are required')
        return redirect('merchant:customer_verification')
    
    try:
        quantity = float(quantity)
        item = CriticalItem.objects.get(id=item_id)
        location = MerchantLocation.objects.get(id=location_id)
        customer = User.objects.get(prs_id=prs_id)
    except (ValueError, CriticalItem.DoesNotExist, MerchantLocation.DoesNotExist, User.DoesNotExist):
        messages.error(request, 'Invalid data provided')
        return redirect('merchant:customer_verification')
    
    # Get the latest verification and eligibility check
    try:
        verification = CustomerVerification.objects.filter(
            merchant=merchant,
            prs_id=prs_id,
            status='verified'
        ).latest('timestamp')
        
        eligibility_check = EligibilityCheck.objects.filter(
            verification=verification,
            item=item,
            result='eligible'
        ).latest('timestamp')
    except (CustomerVerification.DoesNotExist, EligibilityCheck.DoesNotExist):
        messages.error(request, 'Please verify customer eligibility first')
        return redirect('merchant:customer_verification')
    
    # Generate a unique transaction reference
    transaction_reference = str(uuid.uuid4())
    
    # Create the purchase record in the supply_chain app
    purchase = Purchase.objects.create(
        user=customer,
        item=item,
        merchant_location=location,
        quantity=quantity,
        transaction_reference=transaction_reference,
        notes=notes
    )
    
    # Create the purchase record in the merchant app
    purchase_record = PurchaseRecord.objects.create(
        merchant=merchant,
        purchase=purchase,
        eligibility_check=eligibility_check,
        recorded_by=request.user
    )
    
    messages.success(
        request, 
        f'Purchase recorded successfully. Transaction ID: {purchase_record.transaction_id}'
    )
    
    # Redirect back to the verification page with the customer pre-verified
    return redirect(f'merchant:verify_customer?prs_id={prs_id}')


@login_required
@role_required('is_merchant')
def verification_history(request):
    """View verification history"""
    try:
        merchant = MerchantProfile.objects.get(user=request.user)
    except MerchantProfile.DoesNotExist:
        return redirect('merchant:registration')
    
    # Get all verifications for this merchant
    verifications = CustomerVerification.objects.filter(
        merchant=merchant
    ).select_related('customer', 'location', 'verified_by').order_by('-timestamp')
    
    # Pagination could be added here
    
    context = {
        'merchant': merchant,
        'verifications': verifications,
        'title': 'Verification History'
    }
    
    return render(request, 'merchant/verification/verification_history.html', context)
