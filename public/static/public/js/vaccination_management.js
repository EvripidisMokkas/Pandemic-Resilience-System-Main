/**
 * Vaccination Management Module JavaScript
 * Handles interactive features for the Vaccination Management system
 */

document.addEventListener('DOMContentLoaded', function() {
    // Initialize datepickers for date fields
    initializeDatepickers();
    
    // Initialize QR code scanner if on verification page
    if (document.getElementById('qr-reader')) {
        initializeQRScanner();
    }
    
    // Initialize certificate generator if on generation page
    if (document.getElementById('certificate-preview')) {
        initializeCertificatePreview();
    }
    
    // Handle dynamic family member selection
    setupFamilyMemberFilter();
});

/**
 * Initialize date picker for all date input fields
 */
function initializeDatepickers() {
    const dateInputs = document.querySelectorAll('input[type="date"]');
    dateInputs.forEach(input => {
        // Apply any additional date picker enhancements here if needed
        input.classList.add('form-control');
    });
}

/**
 * Initialize QR code scanner for certificate verification
 */
function initializeQRScanner() {
    const qrReader = document.getElementById('qr-reader');
    const scanResultElement = document.getElementById('qr-scan-result');
    const certificateForm = document.getElementById('certificate-verification-form');
    const certificateNumberInput = document.getElementById('id_certificate_number');
    
    // Check if the HTML5 QR Code library is available
    if (typeof Html5Qrcode !== 'undefined') {
        const html5QrCode = new Html5Qrcode("qr-reader");
        
        // Start button functionality
        document.getElementById('start-scanner-btn').addEventListener('click', function() {
            // This will start the camera scanning
            html5QrCode.start(
                { facingMode: "environment" }, // Prefer back camera
                {
                    fps: 10,
                    qrbox: 250
                },
                (decodedText) => {
                    // QR Code scanned successfully
                    console.log("QR Code detected:", decodedText);
                    
                    // Display the scanned result
                    if (scanResultElement) {
                        scanResultElement.innerText = decodedText;
                        scanResultElement.parentElement.classList.remove('d-none');
                    }
                    
                    // Auto-fill the certificate number input
                    if (certificateNumberInput) {
                        certificateNumberInput.value = decodedText;
                    }
                    
                    // Stop scanning after successful scan
                    html5QrCode.stop().then(() => {
                        document.getElementById('start-scanner-btn').classList.remove('d-none');
                        document.getElementById('stop-scanner-btn').classList.add('d-none');
                        document.getElementById('scanner-active-msg').classList.add('d-none');
                    });
                    
                    // Submit the form automatically if auto-submit is enabled
                    const autoSubmit = document.getElementById('auto-submit-scan');
                    if (autoSubmit && autoSubmit.checked && certificateForm) {
                        certificateForm.submit();
                    }
                },
                (errorMessage) => {
                    // Error in QR scanning
                    console.error("QR Scan error:", errorMessage);
                }
            ).catch((err) => {
                console.error("Error starting scanner:", err);
                if (scanResultElement) {
                    scanResultElement.parentElement.classList.remove('d-none');
                    scanResultElement.parentElement.classList.replace('alert-success', 'alert-danger');
                    scanResultElement.innerText = "Camera access error: " + err;
                }
            });
            
            // Update UI to show scanner is active
            this.classList.add('d-none');
            document.getElementById('stop-scanner-btn').classList.remove('d-none');
            document.getElementById('scanner-active-msg').classList.remove('d-none');
        });
        
        // Stop button functionality
        document.getElementById('stop-scanner-btn').addEventListener('click', function() {
            html5QrCode.stop().then(() => {
                document.getElementById('start-scanner-btn').classList.remove('d-none');
                this.classList.add('d-none');
                document.getElementById('scanner-active-msg').classList.add('d-none');
            }).catch(err => {
                console.error("Error stopping scanner:", err);
            });
        });
    } else {
        // QR Code library not loaded
        if (qrReader) {
            qrReader.innerHTML = '<div class="alert alert-warning">QR scanner functionality not available. Please ensure you have an internet connection and refresh the page.</div>';
        }
    }
}

/**
 * Initialize certificate preview functionality
 */
function initializeCertificatePreview() {
    const recordSelect = document.getElementById('id_vaccination_record');
    const previewContainer = document.getElementById('certificate-preview');
    
    if (recordSelect && previewContainer) {
        recordSelect.addEventListener('change', function() {
            if (this.value) {
                // In a real implementation, this would make an AJAX call to get certificate preview data
                updateCertificatePreview(this.value);
            } else {
                previewContainer.innerHTML = '<div class="alert alert-info">Select a vaccination record to preview the certificate.</div>';
            }
        });
    }
}

/**
 * Update certificate preview based on selected vaccination record
 * @param {string} recordId - The ID of the selected vaccination record
 */
function updateCertificatePreview(recordId) {
    const previewContainer = document.getElementById('certificate-preview');
    
    // In a real implementation, this would fetch data via AJAX
    // For now, just show a placeholder message
    previewContainer.innerHTML = '<div class="alert alert-success">Certificate preview for record #' + recordId + ' would appear here.</div>';
}

/**
 * Setup filtering for family member selection
 */
function setupFamilyMemberFilter() {
    const familyMemberSelect = document.getElementById('family-member-filter');
    const recordItems = document.querySelectorAll('.vaccination-record-item');
    
    if (familyMemberSelect && recordItems.length > 0) {
        familyMemberSelect.addEventListener('change', function() {
            const selectedMemberId = this.value;
            
            recordItems.forEach(item => {
                if (!selectedMemberId || item.dataset.memberId === selectedMemberId) {
                    item.classList.remove('d-none');
                } else {
                    item.classList.add('d-none');
                }
            });
            
            // Update the counter
            const visibleItems = document.querySelectorAll('.vaccination-record-item:not(.d-none)');
            const counterElement = document.getElementById('visible-records-count');
            if (counterElement) {
                counterElement.textContent = visibleItems.length;
            }
        });
    }
}

/**
 * Handle vaccination reminder setup
 */
function setupVaccinationReminders() {
    const scheduleSelect = document.getElementById('id_vaccination_schedule');
    const reminderDateInput = document.getElementById('id_reminder_date');
    
    if (scheduleSelect && reminderDateInput) {
        scheduleSelect.addEventListener('change', function() {
            // In a real implementation, this would fetch the schedule date via AJAX
            // and suggest a reminder date a few days before
            
            // For demonstration, just set a placeholder logic
            if (this.value) {
                const today = new Date();
                const recommendedReminderDate = new Date(today);
                recommendedReminderDate.setDate(today.getDate() + 2); // 2 days from now as example
                
                // Format date as YYYY-MM-DD for input
                const formattedDate = recommendedReminderDate.toISOString().split('T')[0];
                reminderDateInput.value = formattedDate;
            }
        });
    }
}

/**
 * Generate QR code for certificate
 * @param {string} certificateNumber - The certificate number to encode in QR
 * @param {string} targetElementId - ID of the element to place the QR code
 */
function generateQRCode(certificateNumber, targetElementId) {
    const qrContainer = document.getElementById(targetElementId);
    
    if (qrContainer && typeof QRCode !== 'undefined') {
        // Clear previous QR code if any
        qrContainer.innerHTML = '';
        
        // Generate new QR code
        new QRCode(qrContainer, {
            text: certificateNumber,
            width: 128,
            height: 128,
            colorDark: "#000000",
            colorLight: "#ffffff",
            correctLevel: QRCode.CorrectLevel.H
        });
    } else if (qrContainer) {
        qrContainer.innerHTML = '<div class="alert alert-warning">QR code generation not available. Please ensure you have an internet connection.</div>';
    }
}
