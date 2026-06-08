from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from django.contrib.auth.decorators import login_required, permission_required
from django.http import HttpResponse, JsonResponse
from django.utils import timezone
from django.core.paginator import Paginator
from django.db.models import Count, Q
from django.views.decorators.http import require_POST
from django.core.exceptions import ValidationError
import json
import io
import qrcode
import datetime
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm

from users.models import User
from .models import (
    Vaccine, 
    VaccinationRecord, 
    FHIRVaccinationRecord, 
    VaccinationCertificate, 
    VaccinationVerificationRequest
)
from .forms import (
    VaccineForm, 
    VaccinationRecordForm, 
    VaccinationRecordSearchForm,
    FHIRUploadForm,
    VerificationRequestForm,
    CertificateGenerationForm
)

# ----- VACCINE MANAGEMENT VIEWS -----

@login_required
@permission_required('vaccination.view_vaccine')
def vaccine_list(request):
    """View for listing all vaccines"""
    vaccines = Vaccine.objects.all().order_by('name')
    
    # Count records per vaccine
    vaccine_stats = VaccinationRecord.objects.values('vaccine').annotate(
        record_count=Count('id')
    )
    
    # Create a dictionary for quick lookup
    stats_dict = {stat['vaccine']: stat['record_count'] for stat in vaccine_stats}
    
    # Add record count to each vaccine
    for vaccine in vaccines:
        vaccine.record_count = stats_dict.get(vaccine.id, 0)
    
    context = {
        'vaccines': vaccines,
        'page_title': 'Vaccine Management',
        'active_tab': 'vaccines'
    }
    return render(request, 'vaccination/vaccine_list.html', context)

@login_required
@permission_required('vaccination.add_vaccine')
def add_vaccine(request):
    """View for adding a new vaccine"""
    if request.method == 'POST':
        form = VaccineForm(request.POST)
        if form.is_valid():
            vaccine = form.save()
            messages.success(request, f'Vaccine "{vaccine.name}" has been added successfully.')
            return redirect('vaccination:vaccine_list')
    else:
        form = VaccineForm()
    
    context = {
        'form': form,
        'page_title': 'Add Vaccine',
        'active_tab': 'vaccines',
        'is_add': True
    }
    return render(request, 'vaccination/vaccine_form.html', context)

@login_required
@permission_required('vaccination.change_vaccine')
def edit_vaccine(request, vaccine_id):
    """View for editing an existing vaccine"""
    vaccine = get_object_or_404(Vaccine, id=vaccine_id)
    
    if request.method == 'POST':
        form = VaccineForm(request.POST, instance=vaccine)
        if form.is_valid():
            form.save()
            messages.success(request, f'Vaccine "{vaccine.name}" has been updated successfully.')
            return redirect('vaccination:vaccine_list')
    else:
        form = VaccineForm(instance=vaccine)
    
    context = {
        'form': form,
        'vaccine': vaccine,
        'page_title': f'Edit Vaccine: {vaccine.name}',
        'active_tab': 'vaccines',
        'is_add': False
    }
    return render(request, 'vaccination/vaccine_form.html', context)

@login_required
@permission_required('vaccination.delete_vaccine')
def toggle_vaccine_status(request, vaccine_id):
    """View for toggling vaccine active status"""
    vaccine = get_object_or_404(Vaccine, id=vaccine_id)
    
    # Check if the vaccine has records before deactivating
    if vaccine.is_active and vaccine.records.exists():
        messages.warning(
            request,
            f'Cannot deactivate "{vaccine.name}" as it has associated vaccination records.'
        )
    else:
        vaccine.is_active = not vaccine.is_active
        vaccine.save()
        status = "activated" if vaccine.is_active else "deactivated"
        messages.success(request, f'Vaccine "{vaccine.name}" has been {status}.')
    
    return redirect('vaccination:vaccine_list')

# ----- VACCINATION RECORD MANAGEMENT VIEWS -----

@login_required
def vaccination_dashboard(request):
    """Main dashboard for vaccination management"""
    # Get statistics
    total_records = VaccinationRecord.objects.count()
    verified_records = VaccinationRecord.objects.filter(is_verified=True).count()
    verification_rate = (verified_records / total_records * 100) if total_records > 0 else 0
    
    # Recent records (last 30 days)
    thirty_days_ago = timezone.now().date() - datetime.timedelta(days=30)
    recent_records = VaccinationRecord.objects.filter(
        date_administered__gte=thirty_days_ago
    ).count()
    
    # Records by vaccine
    records_by_vaccine = VaccinationRecord.objects.values(
        'vaccine__name'
    ).annotate(
        count=Count('id')
    ).order_by('-count')[:5]
    
    # Pending verification requests
    pending_requests = VaccinationVerificationRequest.objects.filter(
        status='pending'
    ).count()
    
    context = {
        'total_records': total_records,
        'verified_records': verified_records,
        'verification_rate': round(verification_rate, 1),
        'recent_records': recent_records,
        'records_by_vaccine': records_by_vaccine,
        'pending_requests': pending_requests,
        'page_title': 'Vaccination Dashboard',
        'active_tab': 'dashboard'
    }
    return render(request, 'vaccination/dashboard.html', context)

@login_required
def vaccination_records(request):
    """View for listing and searching vaccination records"""
    form = VaccinationRecordSearchForm(request.GET or None)
    
    records = VaccinationRecord.objects.select_related(
        'user', 'vaccine', 'verified_by'
    ).order_by('-date_administered')
    
    # Apply filters if form is valid
    if form.is_valid() and request.GET:
        data = form.cleaned_data
        
        if data.get('user'):
            records = records.filter(user=data['user'])
        
        if data.get('vaccine'):
            records = records.filter(vaccine=data['vaccine'])
        
        if data.get('date_from'):
            records = records.filter(date_administered__gte=data['date_from'])
        
        if data.get('date_to'):
            records = records.filter(date_administered__lte=data['date_to'])
        
        if data.get('verification_status') == 'verified':
            records = records.filter(is_verified=True)
        elif data.get('verification_status') == 'unverified':
            records = records.filter(is_verified=False)
    
    # Pagination
    paginator = Paginator(records, 20)  # 20 records per page
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)
    
    context = {
        'page_obj': page_obj,
        'form': form,
        'page_title': 'Vaccination Records',
        'active_tab': 'records',
        'total_records': records.count()
    }
    return render(request, 'vaccination/vaccination_records.html', context)

@login_required
def add_vaccination_record(request):
    """View for adding a new vaccination record"""
    if request.method == 'POST':
        form = VaccinationRecordForm(request.POST, request.FILES)
        if form.is_valid():
            record = form.save(commit=False)
            
            # Check if this is a duplicate record
            existing_record = VaccinationRecord.objects.filter(
                user=record.user,
                vaccine=record.vaccine,
                dose_number=record.dose_number
            ).first()
            
            if existing_record:
                messages.error(
                    request, 
                    f'A record for dose {record.dose_number} of {record.vaccine.name} '
                    f'already exists for {record.user.full_name}.'
                )
            else:
                # Government officials can create verified records directly
                if request.user.has_perm('vaccination.can_verify_records'):
                    record.is_verified = True
                    record.verified_by = request.user
                    record.verification_date = timezone.now()
                    record.verification_method = 'government_official'
                
                record.save()
                messages.success(
                    request, 
                    f'Vaccination record for {record.user.full_name} has been added successfully.'
                )
                return redirect('vaccination:vaccination_records')
        else:
            messages.error(request, 'Please correct the errors in the form.')
    else:
        form = VaccinationRecordForm()
    
    context = {
        'form': form,
        'page_title': 'Add Vaccination Record',
        'active_tab': 'records',
        'is_add': True
    }
    return render(request, 'vaccination/vaccination_record_form.html', context)

@login_required
def edit_vaccination_record(request, record_id):
    """View for editing a vaccination record"""
    record = get_object_or_404(VaccinationRecord, id=record_id)
    
    # Check permissions: only government officials or the record owner can edit
    if not (request.user.has_perm('vaccination.change_vaccinationrecord') or 
            request.user == record.user):
        messages.error(request, 'You do not have permission to edit this vaccination record.')
        return redirect('vaccination:vaccination_records')
    
    if request.method == 'POST':
        form = VaccinationRecordForm(request.POST, request.FILES, instance=record)
        if form.is_valid():
            # If record was verified and vaccine/dose was changed, reset verification
            if record.is_verified and (
                form.cleaned_data['vaccine'] != record.vaccine or
                form.cleaned_data['dose_number'] != record.dose_number
            ):
                record.is_verified = False
                record.verified_by = None
                record.verification_date = None
                messages.warning(
                    request,
                    'The record has been unverified because critical information was changed.'
                )
            
            form.save()
            messages.success(request, 'Vaccination record has been updated successfully.')
            return redirect('vaccination:vaccination_records')
    else:
        form = VaccinationRecordForm(instance=record)
    
    context = {
        'form': form,
        'record': record,
        'page_title': 'Edit Vaccination Record',
        'active_tab': 'records',
        'is_add': False
    }
    return render(request, 'vaccination/vaccination_record_form.html', context)

@login_required
@permission_required('vaccination.can_verify_records')
def verify_vaccination_record(request, record_id):
    """View for verifying a vaccination record by government official"""
    record = get_object_or_404(VaccinationRecord, id=record_id)
    
    if record.is_verified:
        messages.info(request, 'This vaccination record is already verified.')
        return redirect('vaccination:vaccination_records')
    
    if request.method == 'POST':
        verification_notes = request.POST.get('verification_notes', '')
        verification_method = request.POST.get('verification_method', 'manual_verification')
        
        record.is_verified = True
        record.verified_by = request.user
        record.verification_date = timezone.now()
        record.verification_method = verification_method
        record.verification_notes = verification_notes
        record.save()
        
        # Check for pending verification requests and approve them
        pending_requests = VaccinationVerificationRequest.objects.filter(
            record=record,
            status='pending'
        )
        for req in pending_requests:
            req.approve(request.user, verification_notes)
        
        messages.success(request, f'Vaccination record for {record.user.full_name} has been verified.')
        return redirect('vaccination:vaccination_records')
    
    context = {
        'record': record,
        'page_title': 'Verify Vaccination Record',
        'active_tab': 'records'
    }
    return render(request, 'vaccination/verify_record.html', context)

# ----- FHIR INTEGRATION VIEWS -----

@login_required
@permission_required('vaccination.add_fhirvaccinationrecord')
def upload_fhir_record(request):
    """View for uploading and processing FHIR vaccination records"""
    if request.method == 'POST':
        form = FHIRUploadForm(request.POST, request.FILES)
        if form.is_valid():
            try:
                # Process the FHIR data
                user = form.cleaned_data['user']
                fhir_format = form.cleaned_data['fhir_format']
                
                if 'fhir_file' in request.FILES:
                    fhir_data = request.FILES['fhir_file'].read().decode('utf-8')
                else:
                    fhir_data = form.cleaned_data['fhir_data']
                
                # Create FHIR record
                if fhir_format == 'json':
                    # Validate JSON format
                    try:
                        parsed_data = json.loads(fhir_data)
                    except json.JSONDecodeError:
                        messages.error(request, 'Invalid JSON format in FHIR data.')
                        return render(request, 'vaccination/upload_fhir.html', {'form': form})
                
                # Create a new vaccination record
                vaccine = form.cleaned_data['vaccine']
                dose_number = form.cleaned_data['dose_number']
                date_administered = form.cleaned_data['date_administered']
                
                # Check if record already exists
                existing_record = VaccinationRecord.objects.filter(
                    user=user,
                    vaccine=vaccine,
                    dose_number=dose_number
                ).first()
                
                if existing_record:
                    messages.error(
                        request, 
                        f'A record for dose {dose_number} of {vaccine.name} '
                        f'already exists for {user.full_name}.'
                    )
                    return render(request, 'vaccination/upload_fhir.html', {'form': form})
                
                # Create new record
                record = VaccinationRecord.objects.create(
                    user=user,
                    vaccine=vaccine,
                    dose_number=dose_number,
                    date_administered=date_administered,
                    provider=form.cleaned_data.get('provider'),
                    record_type='json' if fhir_format == 'json' else 'xml',
                    is_verified=True,  # FHIR uploads from officials are auto-verified
                    verified_by=request.user,
                    verification_date=timezone.now(),
                    verification_method='fhir_import'
                )
                
                # Create associated FHIR record
                fhir_record = FHIRVaccinationRecord.objects.create(
                    vaccination_record=record,
                    fhir_format=fhir_format,
                    raw_data=fhir_data,
                    parsed_data=parsed_data if fhir_format == 'json' else None
                )
                
                messages.success(
                    request, 
                    f'FHIR vaccination record for {user.full_name} imported successfully.'
                )
                return redirect('vaccination:vaccination_records')
                
            except Exception as e:
                messages.error(request, f'Error processing FHIR data: {str(e)}')
    else:
        form = FHIRUploadForm()
    
    context = {
        'form': form,
        'page_title': 'Upload FHIR Vaccination Record',
        'active_tab': 'fhir'
    }
    return render(request, 'vaccination/upload_fhir.html', context)

# ----- VERIFICATION REQUEST VIEWS -----

@login_required
def request_verification(request, record_id):
    """View for users to request verification of their vaccination records"""
    record = get_object_or_404(VaccinationRecord, id=record_id)
    
    # Check if user is the owner of the record
    if request.user != record.user and not request.user.is_staff:
        messages.error(request, 'You can only request verification for your own records.')
        return redirect('vaccination:my_records')
    
    # Check if record is already verified
    if record.is_verified:
        messages.info(request, 'This record is already verified.')
        return redirect('vaccination:my_records')
    
    # Check for existing pending requests
    existing_request = VaccinationVerificationRequest.objects.filter(
        record=record,
        status='pending'
    ).first()
    
    if existing_request:
        messages.info(
            request, 
            'A verification request for this record is already pending. '
            f'Requested on {existing_request.request_date.strftime("%Y-%m-%d")}.'
        )
        return redirect('vaccination:my_records')
    
    if request.method == 'POST':
        form = VerificationRequestForm(request.POST)
        if form.is_valid():
            verification_request = form.save(commit=False)
            verification_request.record = record
            verification_request.requested_by = request.user
            verification_request.save()
            
            messages.success(
                request, 
                'Your verification request has been submitted and is pending review.'
            )
            return redirect('vaccination:my_records')
    else:
        form = VerificationRequestForm()
    
    context = {
        'form': form,
        'record': record,
        'page_title': 'Request Verification',
        'active_tab': 'my_records'
    }
    return render(request, 'vaccination/request_verification.html', context)

@login_required
@permission_required('vaccination.change_vaccinationverificationrequest')
def verification_requests(request):
    """View for government officials to manage verification requests"""
    # Get all pending requests
    requests = VaccinationVerificationRequest.objects.filter(
        status='pending'
    ).select_related(
        'record', 'record__user', 'record__vaccine', 'requested_by'
    ).order_by('request_date')
    
    context = {
        'requests': requests,
        'page_title': 'Verification Requests',
        'active_tab': 'verification'
    }
    return render(request, 'vaccination/verification_requests.html', context)

@login_required
@permission_required('vaccination.change_vaccinationverificationrequest')
def handle_verification_request(request, request_id):
    """View for government officials to approve or reject verification requests"""
    verification_request = get_object_or_404(VaccinationVerificationRequest, id=request_id)
    
    if verification_request.status != 'pending':
        messages.info(request, 'This verification request has already been processed.')
        return redirect('vaccination:verification_requests')
    
    if request.method == 'POST':
        action = request.POST.get('action')
        notes = request.POST.get('notes', '')
        
        if action == 'approve':
            verification_request.approve(request.user, notes)
            messages.success(
                request, 
                f'Verification request for {verification_request.record.user.full_name} has been approved.'
            )
        elif action == 'reject':
            if not notes:
                messages.error(request, 'You must provide a reason for rejection.')
                return redirect('vaccination:handle_verification_request', request_id=request_id)
                
            verification_request.reject(request.user, notes)
            messages.success(
                request, 
                f'Verification request for {verification_request.record.user.full_name} has been rejected.'
            )
        elif action == 'request_info':
            verification_request.status = 'more_info'
            verification_request.notes = notes
            verification_request.response_by = request.user
            verification_request.response_date = timezone.now()
            verification_request.save()
            messages.success(
                request, 
                f'Additional information has been requested for this verification request.'
            )
        
        return redirect('vaccination:verification_requests')
    
    context = {
        'verification_request': verification_request,
        'page_title': 'Handle Verification Request',
        'active_tab': 'verification'
    }
    return render(request, 'vaccination/handle_verification.html', context)

# ----- CERTIFICATE GENERATION VIEWS -----

@login_required
def generate_certificate(request, user_id=None):
    """View for generating vaccination certificates"""
    # Default to current user if no user_id provided
    target_user = request.user
    
    # If user_id is provided and current user has permission, use specified user
    if user_id and request.user.has_perm('vaccination.add_vaccinationcertificate'):
        target_user = get_object_or_404(User, id=user_id)
    
    # Get user's verified vaccination records
    verified_records = VaccinationRecord.objects.filter(
        user=target_user,
        is_verified=True
    ).select_related('vaccine')
    
    if not verified_records.exists():
        messages.warning(
            request,
            'No verified vaccination records found. Cannot generate certificate.'
        )
        return redirect('vaccination:my_records')
    
    if request.method == 'POST':
        form = CertificateGenerationForm(request.POST)
        form.fields['records'].queryset = verified_records
        
        if form.is_valid():
            certificate_type = form.cleaned_data['certificate_type']
            selected_records = form.cleaned_data['records']
            
            # Create certificate
            certificate = VaccinationCertificate.objects.create(
                user=target_user,
                certificate_type=certificate_type,
                certificate_id=f"VAC-CERT-{uuid.uuid4().hex[:8]}"
            )
            
            # Add selected records to certificate
            certificate.records.set(selected_records)
            
            # Generate certificate based on type
            if certificate_type == 'pdf':
                return generate_pdf_certificate(certificate)
            elif certificate_type == 'qr':
                return generate_qr_certificate(certificate)
            else:
                # Digital certificate - just return to certificates view
                messages.success(
                    request,
                    f'Digital vaccination certificate generated successfully. Certificate ID: {certificate.certificate_id}'
                )
                return redirect('vaccination:my_certificates')
    else:
        form = CertificateGenerationForm()
        form.fields['records'].queryset = verified_records
    
    context = {
        'form': form,
        'verified_records': verified_records,
        'target_user': target_user,
        'page_title': 'Generate Vaccination Certificate',
        'active_tab': 'certificates'
    }
    return render(request, 'vaccination/generate_certificate.html', context)

def generate_pdf_certificate(certificate):
    """Generate a PDF vaccination certificate"""
    # Create a file-like buffer to receive PDF data
    buffer = io.BytesIO()
    
    # Create the PDF object, using the buffer as its "file."
    p = canvas.Canvas(buffer, pagesize=A4)
    width, height = A4
    
    # Draw certificate content
    p.setFont("Helvetica-Bold", 18)
    p.drawCentredString(width/2.0, height-50, "COVID-19 Vaccination Certificate")
    
    p.setFont("Helvetica", 12)
    p.drawString(50, height-80, f"Certificate ID: {certificate.certificate_id}")
    p.drawString(50, height-100, f"Name: {certificate.user.full_name}")
    p.drawString(50, height-120, f"Date of Birth: {certificate.user.date_of_birth}")
    p.drawString(50, height-140, f"Issue Date: {certificate.issued_date.strftime('%Y-%m-%d')}")
    
    # Draw vaccination records
    p.setFont("Helvetica-Bold", 14)
    p.drawString(50, height-180, "Vaccination Records:")
    
    y_position = height-210
    for i, record in enumerate(certificate.records.all(), 1):
        p.setFont("Helvetica", 12)
        p.drawString(70, y_position, f"{i}. {record.vaccine.name} (Dose {record.dose_number})")
        p.drawString(90, y_position-20, f"Date: {record.date_administered}")
        p.drawString(90, y_position-40, f"Provider: {record.provider or 'Not specified'}")
        p.drawString(90, y_position-60, f"Verification Date: {record.verification_date.strftime('%Y-%m-%d')}")
        y_position -= 80
    
    # Draw footer
    p.setFont("Helvetica-Italic", 10)
    p.drawString(50, 50, "This certificate is an official document from the Pandemic Resilience System.")
    p.drawString(50, 35, f"Verify at: https://prs.example.com/verify/{certificate.certificate_id}")
    
    # Close the PDF object cleanly
    p.showPage()
    p.save()
    
    # Get the value of the BytesIO buffer and write it to the response
    buffer.seek(0)
    response = HttpResponse(buffer, content_type='application/pdf')
    response['Content-Disposition'] = f'attachment; filename="vaccination_certificate_{certificate.certificate_id}.pdf"'
    
    # Update certificate with file path (in a real implementation, you would save the file)
    # certificate.certificate_file.save(f"vaccination_certificate_{certificate.certificate_id}.pdf", buffer)
    
    return response

def generate_qr_certificate(certificate):
    """Generate a QR code for a vaccination certificate"""
    # Create QR code
    qr = qrcode.QRCode(
        version=1,
        error_correction=qrcode.constants.ERROR_CORRECT_L,
        box_size=10,
        border=4,
    )
    
    # Create the QR code data with certificate details
    qr_data = {
        'certificate_id': certificate.certificate_id,
        'user_name': certificate.user.full_name,
        'issue_date': certificate.issued_date.strftime('%Y-%m-%d'),
        'records': [
            {
                'vaccine': record.vaccine.name,
                'dose': record.dose_number,
                'date': record.date_administered.strftime('%Y-%m-%d')
            }
            for record in certificate.records.all()
        ]
    }
    
    qr.add_data(json.dumps(qr_data))
    qr.make(fit=True)
    
    img = qr.make_image(fill_color="black", back_color="white")
    
    # Create a response with the image
    response = HttpResponse(content_type="image/png")
    response['Content-Disposition'] = f'attachment; filename="vaccination_qr_{certificate.certificate_id}.png"'
    
    # Save the image to the response
    img_io = io.BytesIO()
    img.save(img_io, format='PNG')
    img_io.seek(0)
    response.write(img_io.getvalue())
    
    return response

@login_required
def my_records(request):
    """View for users to see their own vaccination records"""
    records = VaccinationRecord.objects.filter(
        user=request.user
    ).select_related(
        'vaccine', 'verified_by'
    ).order_by('-date_administered')
    
    context = {
        'records': records,
        'page_title': 'My Vaccination Records',
        'active_tab': 'my_records'
    }
    return render(request, 'vaccination/my_records.html', context)

@login_required
def my_certificates(request):
    """View for users to see their vaccination certificates"""
    certificates = VaccinationCertificate.objects.filter(
        user=request.user
    ).prefetch_related('records').order_by('-issued_date')
    
    context = {
        'certificates': certificates,
        'page_title': 'My Vaccination Certificates',
        'active_tab': 'my_certificates'
    }
    return render(request, 'vaccination/my_certificates.html', context)

@login_required
def verify_certificate(request):
    """View for verifying vaccination certificates"""
    certificate = None
    is_valid = None
    error_message = None
    
    if request.method == 'POST':
        certificate_id = request.POST.get('certificate_id')
        if certificate_id:
            try:
                certificate = VaccinationCertificate.objects.get(certificate_id=certificate_id)
                is_valid = certificate.is_valid()
                
                if not is_valid:
                    if certificate.is_revoked:
                        error_message = "This certificate has been revoked."
                    elif certificate.expiry_date and timezone.now() > certificate.expiry_date:
                        error_message = "This certificate has expired."
                    else:
                        error_message = "One or more vaccination records in this certificate are no longer valid."
            except VaccinationCertificate.DoesNotExist:
                error_message = "Certificate not found. Please check the ID and try again."
    
    context = {
        'certificate': certificate,
        'is_valid': is_valid,
        'error_message': error_message,
        'page_title': 'Verify Vaccination Certificate',
        'active_tab': 'verify'
    }
    return render(request, 'vaccination/verify_certificate.html', context)
