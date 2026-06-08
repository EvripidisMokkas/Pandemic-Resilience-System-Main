document.addEventListener('DOMContentLoaded', function() {
    // For development, use sample data
    const recordsData = [
        {"period": "2025-01-01", "count": 120},
        {"period": "2025-02-01", "count": 150},
        {"period": "2025-03-01", "count": 180},
        {"period": "2025-04-01", "count": 210},
        {"period": "2025-05-01", "count": 240}
    ];
    
    // Process data for trend chart
    const trendLabels = recordsData.map(item => item.period);
    const trendValues = recordsData.map(item => item.count);
    
    // Create vaccination trend chart
    const trendCtx = document.getElementById('vaccinationTrendChart');
    if (trendCtx) {
        new Chart(trendCtx.getContext('2d'), {
            type: 'line',
            data: {
                labels: trendLabels,
                datasets: [{
                    label: 'Vaccinations',
                    data: trendValues,
                    backgroundColor: 'rgba(59, 130, 246, 0.2)',
                    borderColor: 'rgba(59, 130, 246, 1)',
                    borderWidth: 2,
                    pointBackgroundColor: 'rgba(59, 130, 246, 1)',
                    pointRadius: 4,
                    tension: 0.3
                }]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                interaction: {
                    intersect: false,
                    mode: 'index',
                },
                scales: {
                    y: {
                        beginAtZero: true,
                        title: {
                            display: true,
                            text: 'Number of Vaccinations'
                        }
                    },
                    x: {
                        title: {
                            display: true,
                            text: 'Month (2025-01-01 to 2025-05-01)'
                        }
                    }
                },
                plugins: {
                    legend: {
                        display: false
                    },
                    tooltip: {
                        callbacks: {
                            title: function(tooltipItems) {
                                return tooltipItems[0].label;
                            },
                            label: function(context) {
                                return `Vaccinations: ${context.raw}`;
                            }
                        }
                    }
                }
            }
        });
    }
    
    // Create vaccine distribution pie chart with sample data
    const vaccineTypes = ['COVID-19 Vaccine', 'Influenza Vaccine', 'MMR Vaccine', 'Hepatitis B Vaccine', 'Others'];
    const vaccineCounts = [45, 25, 15, 10, 5];
    const vaccineColors = [
        'rgba(59, 130, 246, 0.8)',
        'rgba(16, 185, 129, 0.8)',
        'rgba(245, 158, 11, 0.8)',
        'rgba(239, 68, 68, 0.8)',
        'rgba(99, 102, 241, 0.8)'
    ];
    
    // Ensure the canvas element exists before creating the chart
    const distCtx = document.getElementById('vaccineDistributionChart');
    if (distCtx) {
        new Chart(distCtx.getContext('2d'), {
            type: 'pie',
            data: {
                labels: vaccineTypes,
                datasets: [{
                    data: vaccineCounts,
                    backgroundColor: vaccineColors,
                    borderColor: 'white',
                    borderWidth: 2
                }]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                plugins: {
                    legend: {
                        position: 'right',
                        labels: {
                            boxWidth: 15,
                            font: {
                                size: 11
                            }
                        }
                    },
                    tooltip: {
                        callbacks: {
                            label: function(context) {
                                const label = context.label || '';
                                const value = context.raw || 0;
                                const total = context.dataset.data.reduce((acc, data) => acc + data, 0);
                                const percentage = Math.round((value / total) * 100);
                                return `${label}: ${value} (${percentage}%)`;
                            }
                        }
                    }
                }
            }
        });
    }
    
    // Create weekday chart (mock data)
    const weekdayCtx = document.getElementById('weekdayChart');
    if (weekdayCtx) {
        new Chart(weekdayCtx.getContext('2d'), {
            type: 'bar',
            data: {
                labels: ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday'],
                datasets: [{
                    label: 'Average Vaccinations',
                    data: [120, 150, 180, 135, 160, 95, 75],
                    backgroundColor: 'rgba(59, 130, 246, 0.8)',
                    borderColor: 'rgba(59, 130, 246, 1)',
                    borderWidth: 1
                }]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                plugins: {
                    legend: {
                        display: false
                    }
                },
                scales: {
                    y: {
                        beginAtZero: true
                    }
                }
            }
        });
    }
    
    // Create demographics chart (mock data)
    const demoCtx = document.getElementById('demographicsChart');
    if (demoCtx) {
        new Chart(demoCtx.getContext('2d'), {
            type: 'bar',
            data: {
                labels: ['0-18', '19-35', '36-50', '51-65', '65+'],
                datasets: [{
                    label: 'Vaccination Rate (%)',
                    data: [65, 78, 82, 90, 85],
                    backgroundColor: 'rgba(16, 185, 129, 0.8)',
                    borderColor: 'rgba(16, 185, 129, 1)',
                    borderWidth: 1
                }]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                plugins: {
                    legend: {
                        display: false
                    }
                },
                scales: {
                    y: {
                        beginAtZero: true,
                        max: 100,
                        ticks: {
                            callback: function(value) {
                                return value + '%';
                            }
                        }
                    }
                }
            }
        });
    }
    
    // Handle export buttons click events
    document.getElementById('exportPdfBtn')?.addEventListener('click', function() {
        alert('Export to PDF functionality would be implemented here.');
    });
    
    document.getElementById('exportExcelBtn')?.addEventListener('click', function() {
        alert('Export to Excel functionality would be implemented here.');
    });
    
    document.getElementById('exportCsvBtn')?.addEventListener('click', function() {
        alert('Export to CSV functionality would be implemented here.');
    });
    
    document.getElementById('shareReportBtn')?.addEventListener('click', function() {
        alert('Share report functionality would be implemented here.');
    });
    
    document.getElementById('downloadChartBtn')?.addEventListener('click', function() {
        alert('Download chart functionality would be implemented here.');
    });
    
    document.getElementById('viewGeoDistributionBtn')?.addEventListener('click', function() {
        window.location.href = "/government/geographic-distribution/";
    });
});
