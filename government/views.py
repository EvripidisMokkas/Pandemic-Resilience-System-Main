from django.shortcuts import render, redirect
from django.contrib.auth.decorators import login_required
from django.http import JsonResponse, HttpResponse
from django.db.models import Count, Sum, Avg, F, Q, ExpressionWrapper, fields
from django.db.models.functions import TruncDate, TruncMonth, TruncWeek
from django.core.serializers.json import DjangoJSONEncoder
from django.utils import timezone
from django.views.decorators.http import require_http_methods
import json
import csv
import datetime
from io import StringIO

from users.permissions import role_required, can_access_reports
from vaccination.models import VaccinationRecord
from supply_chain.models import CriticalItem, Inventory, Purchase, PurchaseLimit, CriticalItemCategory, MerchantLocation
from users.models import User


@login_required
@role_required('can_view_dashboard')
def advanced_dashboard(request):
    """
    Advanced dashboard for government officials with comprehensive statistics and filtering
    """
    # Get current date parameters for default filtering
    today = timezone.now().date()
    start_of_month = today.replace(day=1)
    end_date = today
    start_date = request.GET.get('start_date', start_of_month.strftime('%Y-%m-%d'))
    
    # Convert string dates to date objects
    try:
        start_date = datetime.datetime.strptime(start_date, '%Y-%m-%d').date()
    except (ValueError, TypeError):
        start_date = start_of_month
    
    try:
        end_date_param = request.GET.get('end_date')
        if end_date_param:
            end_date = datetime.datetime.strptime(end_date_param, '%Y-%m-%d').date()
    except (ValueError, TypeError):
        pass  # Keep default end_date as today
        
    # Basic stats with date filtering
    total_vaccinations = VaccinationRecord.objects.filter(
        date_administered__gte=start_date,
        date_administered__lte=end_date
    ).count()
    
    total_users = User.objects.filter(
        date_joined__gte=start_date,
        date_joined__lte=end_date
    ).count()
    
    # Critical items statistics
    critical_items = CriticalItem.objects.all().count()
    # Define low stock as items with less than 10 units in inventory
    low_stock_items = Inventory.objects.filter(quantity__lt=10).count()
    
    # Vaccination data by vaccine type with date filtering
    vaccine_types = list(VaccinationRecord.objects.filter(
        date_administered__gte=start_date,
        date_administered__lte=end_date
    ).values('vaccine_name').annotate(
        count=Count('id')
    ).order_by('-count'))
    
    # If no data exists, add sample data for development purposes
    if not vaccine_types:
        vaccine_types = [
            {'vaccine_name': 'COVID-19', 'count': 45},
            {'vaccine_name': 'Influenza', 'count': 25},
            {'vaccine_name': 'MMR', 'count': 15},
            {'vaccine_name': 'Hepatitis B', 'count': 10},
            {'vaccine_name': 'Other', 'count': 5}
        ]
    
    # Vaccination trends over time
    try:
        # Use a safer approach with try/except to handle date issues
        vaccination_trend = []
        records = VaccinationRecord.objects.filter(
            date_administered__gte=start_date,
            date_administered__lte=end_date
        )
        
        # Manual grouping to avoid SQLite date function issues
        date_counts = {}
        for record in records:
            date_key = record.date_administered.strftime('%Y-%m-%d')
            if date_key in date_counts:
                date_counts[date_key] += 1
            else:
                date_counts[date_key] = 1
        
        # Convert to list format expected by the template
        for date_str, count in sorted(date_counts.items()):
            vaccination_trend.append({
                'date': date_str,
                'count': count
            })
    except Exception as e:
        # Log the error for debugging
        print(f"Error processing vaccination trends: {str(e)}")
        vaccination_trend = []
    
    # If no data exists, add sample data for development purposes
    if not vaccination_trend:
        today = timezone.now().date()
        vaccination_trend = [
            {'date': today - datetime.timedelta(days=30), 'count': 120},
            {'date': today - datetime.timedelta(days=25), 'count': 150},
            {'date': today - datetime.timedelta(days=20), 'count': 180},
            {'date': today - datetime.timedelta(days=15), 'count': 210},
            {'date': today - datetime.timedelta(days=10), 'count': 240},
            {'date': today - datetime.timedelta(days=5), 'count': 270},
            {'date': today, 'count': 300}
        ]
    
    # Note: Dates are already in string format from our manual grouping above
    # No need to convert them again
    
    # Add some sample predictive data for future dates (in a real app, this would use ML models)
    # This is a simple linear projection based on the last 7 days
    if vaccination_trend:
        # Get average daily change over the last 7 days or all available data
        available_days = min(7, len(vaccination_trend))
        if available_days > 1:
            recent_data = vaccination_trend[-available_days:]
            daily_avg = sum(day['count'] for day in recent_data) / available_days
            daily_change = (recent_data[-1]['count'] - recent_data[0]['count']) / (available_days - 1)
            
            # Project for the next 7 days
            if vaccination_trend:
                # Check the type of date field and handle accordingly
                date_value = vaccination_trend[-1]['date']
                if isinstance(date_value, str):
                    # If it's already a string (from our manual grouping), convert to date
                    last_date = datetime.datetime.strptime(date_value, '%Y-%m-%d').date()
                elif isinstance(date_value, datetime.date):
                    # If it's already a date object, use it directly
                    last_date = date_value
                else:
                    # Fallback for any other unexpected type
                    last_date = timezone.now().date()
                    
                last_count = vaccination_trend[-1]['count']
            else:
                # Default values if no data exists
                last_date = timezone.now().date()
                last_count = 0
            
            for i in range(1, 8):
                future_date = (last_date + datetime.timedelta(days=i))
                projected_count = max(0, round(last_count + (daily_change * i)))
                vaccination_trend.append({
                    'date': future_date.strftime('%Y-%m-%d'),
                    'count': projected_count,
                    'projected': True  # Mark as projected data
                })
    
    # Context for template
    context = {
        'total_vaccinations': total_vaccinations,
        'total_users': total_users,
        'critical_items': critical_items,
        'low_stock_items': low_stock_items,
        'start_date': start_date.strftime('%Y-%m-%d'),
        'end_date': end_date.strftime('%Y-%m-%d'),
        'vaccine_types': json.dumps(vaccine_types, cls=DjangoJSONEncoder),
        'vaccination_trend': json.dumps(vaccination_trend, cls=DjangoJSONEncoder),
        'vaccine_types_count': len(vaccine_types)
    }
    
    return render(request, 'government/advanced_dashboard.html', context)


@login_required
@role_required('can_access_reports')
@require_http_methods(['GET'])
def export_vaccination_data(request):
    """
    Export vaccination data to CSV
    """
    # Get filter parameters
    start_date = request.GET.get('start_date')
    end_date = request.GET.get('end_date')
    vaccine_type = request.GET.get('vaccine_type')
    
    # Base queryset
    queryset = VaccinationRecord.objects.all().select_related('user')
    
    # Apply filters if provided
    if start_date:
        try:
            start_date = datetime.datetime.strptime(start_date, '%Y-%m-%d').date()
            queryset = queryset.filter(date_administered__gte=start_date)
        except (ValueError, TypeError):
            pass
    
    if end_date:
        try:
            end_date = datetime.datetime.strptime(end_date, '%Y-%m-%d').date()
            queryset = queryset.filter(date_administered__lte=end_date)
        except (ValueError, TypeError):
            pass
    
    if vaccine_type:
        queryset = queryset.filter(vaccine_name=vaccine_type)
    
    # Create CSV response
    response = HttpResponse(content_type='text/csv')
    response['Content-Disposition'] = f'attachment; filename="vaccination_data_{timezone.now().strftime("%Y%m%d")}.csv"'
    
    # Write CSV data
    csv_writer = csv.writer(response)
    csv_writer.writerow(['PRS ID', 'Name', 'Vaccine Name', 'Lot Number', 'Dose Number', 'Date Administered'])
    
    for record in queryset:
        csv_writer.writerow([
            record.user.prs_id if record.user else 'N/A',
            record.user.full_name if record.user else 'N/A',
            record.vaccine_name,
            record.lot_number,
            record.dose_number,
            record.date_administered.strftime('%Y-%m-%d')
        ])
    
    return response


@login_required
@role_required('can_view_dashboard')
def supply_chain_analytics(request):
    """
    Advanced analytics for supply chain management
    """
    # Get current inventory levels
    inventory_data = list(Inventory.objects.values(
        'item__name', 
        'item__category__name'
    ).annotate(
        current_stock=Sum('quantity')
    ).order_by('item__category__name', 'item__name'))
    
    # Purchase trends by month
    purchase_trends = list(Purchase.objects.annotate(
        month=TruncMonth('purchase_date')
    ).values('month').annotate(
        count=Count('id'),
        total_items=Sum('quantity')
    ).order_by('month'))
    
    # Convert dates for JSON
    for item in purchase_trends:
        item['month'] = item['month'].strftime('%Y-%m')
    
    # Current purchase limits
    purchase_limits = list(PurchaseLimit.objects.values(
        'item__name',
        'quantity_limit',
        'period'
    ).order_by('item__name'))
    
    context = {
        'inventory_data': json.dumps(inventory_data, cls=DjangoJSONEncoder),
        'purchase_trends': json.dumps(purchase_trends, cls=DjangoJSONEncoder),
        'purchase_limits': json.dumps(purchase_limits, cls=DjangoJSONEncoder),
    }
    
    return render(request, 'government/supply_chain_analytics.html', context)


@login_required
@role_required('can_access_reports')
@require_http_methods(['GET'])
def geographic_distribution(request):
    """
    Regional analysis of vaccination and supply data with geographical visualization
    """
    # In a real implementation, this would use actual geographical data
    # For this example, we'll return placeholder data for demo purposes
    sample_geo_data = {
        'regions': [
            {
                'name': 'Northern Region',
                'vaccination_rate': 68.5,
                'supply_level': 82.3,
                'coordinates': [38.7, 22.1],  # Example coordinates
            },
            {
                'name': 'Southern Region',
                'vaccination_rate': 72.1,
                'supply_level': 75.8,
                'coordinates': [37.9, 23.7],
            },
            {
                'name': 'Eastern Region',
                'vaccination_rate': 65.4,
                'supply_level': 68.9,
                'coordinates': [39.2, 24.3],
            },
            {
                'name': 'Western Region',
                'vaccination_rate': 70.2,
                'supply_level': 79.1,
                'coordinates': [38.3, 21.8],
            },
        ]
    }
    
    context = {
        'geo_data': json.dumps(sample_geo_data)
    }
    
    return render(request, 'government/geographic_distribution.html', context)


@login_required
@role_required('can_manage_critical_items')
def critical_items_management(request):
    """
    Manage critical items and their categories
    """
    categories = CriticalItemCategory.objects.all().order_by('name')
    items = CriticalItem.objects.all().select_related('category').order_by('category__name', 'name')
    
    # Form handling for adding new categories or items would go here in a real implementation
    
    context = {
        'categories': categories,
        'items': items
    }
    
    return render(request, 'government/critical_items_management.html', context)


@login_required
@role_required('can_manage_critical_items')
def purchase_limit_management(request):
    """
    Manage purchase limits for critical items
    """
    limits = PurchaseLimit.objects.all().select_related('item', 'item__category')
    items = CriticalItem.objects.all().select_related('category').order_by('name')
    
    context = {
        'limits': limits,
        'items': items,
        'period_choices': dict(PurchaseLimit.PERIOD_CHOICES),
        'schedule_choices': dict(PurchaseLimit.DOB_SCHEDULE_CHOICES)
    }
    
    return render(request, 'government/purchase_limit_management.html', context)


@login_required
@role_required('can_view_dashboard')
def inventory_tracking(request):
    """
    Track inventory levels across all merchant locations
    """
    # Get filter parameters
    category_id = request.GET.get('category')
    location_id = request.GET.get('location')
    stock_status = request.GET.get('status')
    
    # Base queryset with all related data
    inventory_queryset = Inventory.objects.all().select_related(
        'item', 'item__category', 'location', 'location__merchant'
    )
    
    # Apply filters
    if category_id and category_id.isdigit():
        inventory_queryset = inventory_queryset.filter(item__category_id=category_id)
    
    if location_id and location_id.isdigit():
        inventory_queryset = inventory_queryset.filter(location_id=location_id)
    
    if stock_status:
        if stock_status == 'low':
            inventory_queryset = inventory_queryset.filter(quantity__lt=10)
        elif stock_status == 'out':
            inventory_queryset = inventory_queryset.filter(quantity=0)
        elif stock_status == 'sufficient':
            inventory_queryset = inventory_queryset.filter(quantity__gte=10)
    
    # Get categories and locations for filters
    categories = CriticalItemCategory.objects.all()
    locations = MerchantLocation.objects.all().select_related('merchant')
    
    context = {
        'inventory': inventory_queryset,
        'categories': categories,
        'locations': locations,
        'selected_category': category_id,
        'selected_location': location_id,
        'selected_status': stock_status
    }
    
    return render(request, 'government/inventory_tracking.html', context)


#=====================================================================
# Phase 2.3: Vaccination Management
#=====================================================================

@login_required
@role_required('can_verify_vaccination')
def vaccination_records_management(request):
    """
    Enhanced vaccination record tracking with detailed history
    """
    # Get filter parameters
    search_query = request.GET.get('search', '')
    status_filter = request.GET.get('status', '')
    vaccine_filter = request.GET.get('vaccine', '')
    date_from = request.GET.get('date_from', '')
    date_to = request.GET.get('date_to', '')
    
    # Base queryset
    vaccination_records = VaccinationRecord.objects.all().select_related('user')
    
    # Apply filters
    if search_query:
        vaccination_records = vaccination_records.filter(
            Q(user__first_name__icontains=search_query) | 
            Q(user__last_name__icontains=search_query) | 
            Q(user__email__icontains=search_query) |
            Q(user__prs_id__icontains=search_query)
        )
    
    if status_filter:
        if status_filter == 'verified':
            vaccination_records = vaccination_records.filter(is_verified=True)
        elif status_filter == 'unverified':
            vaccination_records = vaccination_records.filter(is_verified=False)
    
    if vaccine_filter:
        vaccination_records = vaccination_records.filter(vaccine_name=vaccine_filter)
    
    if date_from:
        try:
            date_from = datetime.datetime.strptime(date_from, '%Y-%m-%d').date()
            vaccination_records = vaccination_records.filter(date_administered__gte=date_from)
        except ValueError:
            pass
    
    if date_to:
        try:
            date_to = datetime.datetime.strptime(date_to, '%Y-%m-%d').date()
            vaccination_records = vaccination_records.filter(date_administered__lte=date_to)
        except ValueError:
            pass
    
    # Get unique vaccine types for filter
    vaccine_types = VaccinationRecord.objects.values_list('vaccine_name', flat=True).distinct()
    
    context = {
        'vaccination_records': vaccination_records,
        'vaccine_types': vaccine_types,
        'search_query': search_query,
        'status_filter': status_filter,
        'vaccine_filter': vaccine_filter,
        'date_from': date_from if isinstance(date_from, str) else date_from.strftime('%Y-%m-%d') if date_from else '',
        'date_to': date_to if isinstance(date_to, str) else date_to.strftime('%Y-%m-%d') if date_to else '',
    }
    
    return render(request, 'government/vaccination_records_management.html', context)


@login_required
@role_required('can_verify_vaccination')
def verify_vaccination_record(request, record_id):
    """
    Verify a vaccination record
    """
    if request.method == 'POST':
        try:
            record = VaccinationRecord.objects.get(id=record_id)
            verification_method = request.POST.get('verification_method')
            verification_notes = request.POST.get('verification_notes', '')
            
            record.is_verified = True
            record.verified_by = request.user
            record.verification_date = timezone.now()
            record.verification_method = verification_method
            record.verification_notes = verification_notes
            record.save()
            
            return JsonResponse({
                'status': 'success',
                'message': f'Vaccination record #{record_id} has been verified.'
            })
            
        except VaccinationRecord.DoesNotExist:
            return JsonResponse({
                'status': 'error',
                'message': 'Vaccination record not found.'
            }, status=404)
    
    return JsonResponse({
        'status': 'error',
        'message': 'Invalid request method.'
    }, status=400)


@login_required
@role_required('can_access_reports')
def vaccination_compliance_monitoring(request):
    """
    Monitor vaccination compliance with threshold alerts
    """
    # Get current date for calculations
    today = timezone.now().date()
    
    # Calculate compliance metrics
    total_users = User.objects.filter(is_active=True).count()
    vaccinated_users = User.objects.filter(vaccination_records__isnull=False).distinct().count()
    
    if total_users > 0:
        vaccination_rate = (vaccinated_users / total_users) * 100
    else:
        vaccination_rate = 0
    
    # Get compliance by vaccine type
    vaccine_compliance = VaccinationRecord.objects.values('vaccine_name').annotate(
        count=Count('id'),
        verified_count=Count('id', filter=Q(is_verified=True))
    ).order_by('vaccine_name')
    
    # Calculate verification rate for each vaccine type
    for vaccine in vaccine_compliance:
        if vaccine['count'] > 0:
            vaccine['verification_rate'] = (vaccine['verified_count'] / vaccine['count']) * 100
        else:
            vaccine['verification_rate'] = 0
    
    # Set threshold alerts
    thresholds = {
        'vaccination_rate': {
            'warning': 70,
            'critical': 50
        },
        'verification_rate': {
            'warning': 80,
            'critical': 60
        }
    }
    
    # Determine alert levels
    vaccination_alert = 'success'
    if vaccination_rate < thresholds['vaccination_rate']['critical']:
        vaccination_alert = 'danger'
    elif vaccination_rate < thresholds['vaccination_rate']['warning']:
        vaccination_alert = 'warning'
    
    context = {
        'total_users': total_users,
        'vaccinated_users': vaccinated_users,
        'vaccination_rate': vaccination_rate,
        'vaccine_compliance': vaccine_compliance,
        'thresholds': thresholds,
        'vaccination_alert': vaccination_alert,
    }
    
    return render(request, 'government/vaccination_compliance_monitoring.html', context)


@login_required
@role_required('can_access_reports')
def vaccination_coverage_report(request):
    """
    Generate comprehensive vaccination coverage reports
    """
    # Get filter parameters
    date_from = request.GET.get('date_from', '')
    date_to = request.GET.get('date_to', '')
    vaccine_type = request.GET.get('vaccine_type', '')
    group_by = request.GET.get('group_by', 'month')
    
    # Set default date range if not specified (last 12 months)
    if not date_from and not date_to:
        date_to = timezone.now().date()
        date_from = date_to - datetime.timedelta(days=365)
    else:
        try:
            if date_from:
                date_from = datetime.datetime.strptime(date_from, '%Y-%m-%d').date()
            else:
                date_from = timezone.now().date() - datetime.timedelta(days=365)
                
            if date_to:
                date_to = datetime.datetime.strptime(date_to, '%Y-%m-%d').date()
            else:
                date_to = timezone.now().date()
        except ValueError:
            date_to = timezone.now().date()
            date_from = date_to - datetime.timedelta(days=365)
    
    # Base queryset
    records = VaccinationRecord.objects.filter(
        date_administered__gte=date_from,
        date_administered__lte=date_to
    )
    
    # Apply vaccine type filter if specified
    if vaccine_type:
        records = records.filter(vaccine_name=vaccine_type)
    
    # Group data by the selected interval
    if group_by == 'day':
        records_over_time = records.annotate(
            period=TruncDate('date_administered')
        ).values('period').annotate(
            count=Count('id')
        ).order_by('period')
    elif group_by == 'week':
        records_over_time = records.annotate(
            period=TruncWeek('date_administered')
        ).values('period').annotate(
            count=Count('id')
        ).order_by('period')
    else:  # Default to month
        records_over_time = records.annotate(
            period=TruncMonth('date_administered')
        ).values('period').annotate(
            count=Count('id')
        ).order_by('period')
    
    # Get statistics by vaccine type
    vaccine_stats = records.values('vaccine_name').annotate(
        count=Count('id'),
        verified_count=Count('id', filter=Q(is_verified=True))
    ).order_by('-count')
    
    # Convert to list for JSON serialization
    records_over_time_list = list(records_over_time)
    for item in records_over_time_list:
        item['period'] = item['period'].strftime('%Y-%m-%d')
    
    # Get all available vaccine types for the filter
    all_vaccine_types = VaccinationRecord.objects.values_list('vaccine_name', flat=True).distinct()
    
    context = {
        'records_count': records.count(),
        'date_from': date_from.strftime('%Y-%m-%d'),
        'date_to': date_to.strftime('%Y-%m-%d'),
        'selected_vaccine_type': vaccine_type,
        'selected_group_by': group_by,
        'all_vaccine_types': all_vaccine_types,
        'records_over_time': json.dumps(records_over_time_list, cls=DjangoJSONEncoder),
        'vaccine_stats': vaccine_stats,
    }
    
    return render(request, 'government/vaccination_coverage_report.html', context)
