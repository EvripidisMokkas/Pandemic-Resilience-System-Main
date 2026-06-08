/**
 * Mobile Application JavaScript
 * ----------------------------
 * Handles mobile-specific functionality for the Pandemic Resilience System:
 * - Responsive UI components
 * - Offline capabilities
 * - Push notifications
 * - Mobile navigation
 * - Service worker registration
 */

// Global PRS Mobile namespace
const PRSMobile = {
  // Configuration
  config: {
    apiUrl: '/api/v1',
    pushEnabled: false,
    offlineEnabled: true,
    syncInterval: 60000 // 1 minute
  },
  
  // State management
  state: {
    isOnline: navigator.onLine,
    isMenuOpen: false,
    pendingSync: [],
    notificationPermission: 'default',
    serviceWorkerRegistration: null
  },
  
  // Initialization function
  init() {
    console.log('Initializing PRS Mobile...');
    
    // Initialize UI components
    this.initUI();
    
    // Initialize offline capabilities
    if (this.config.offlineEnabled) {
      this.initOfflineCapabilities();
    }
    
    // Initialize push notifications
    if (this.config.pushEnabled) {
      this.initPushNotifications();
    }
    
    // Register event listeners
    this.registerEventListeners();
    
    console.log('PRS Mobile initialized');
  },
  
  // Initialize UI components
  initUI() {
    // Initialize mobile menu
    this.mobileMenu.init();
    
    // Initialize mobile forms
    this.forms.init();
    
    // Initialize navigation
    this.navigation.init();
    
    // Update UI based on online/offline status
    this.updateOnlineStatus();
  },
  
  // Register event listeners
  registerEventListeners() {
    // Online/offline events
    window.addEventListener('online', () => this.handleOnlineStatusChange(true));
    window.addEventListener('offline', () => this.handleOnlineStatusChange(false));
    
    // Page visibility change for sync
    document.addEventListener('visibilitychange', () => {
      if (document.visibilityState === 'visible' && this.state.isOnline) {
        this.sync.syncPendingData();
      }
    });
    
    // Setup periodic sync when online
    setInterval(() => {
      if (this.state.isOnline && document.visibilityState === 'visible') {
        this.sync.syncPendingData();
      }
    }, this.config.syncInterval);
  },
  
  // Handle online/offline status changes
  handleOnlineStatusChange(isOnline) {
    console.log(`Network status changed: ${isOnline ? 'online' : 'offline'}`);
    this.state.isOnline = isOnline;
    this.updateOnlineStatus();
    
    // If coming back online, sync pending data
    if (isOnline) {
      this.sync.syncPendingData();
    }
  },
  
  // Update UI based on online/offline status
  updateOnlineStatus() {
    const offlineIndicator = document.querySelector('.offline-indicator');
    
    if (offlineIndicator) {
      if (!this.state.isOnline) {
        offlineIndicator.textContent = 'You are offline. Changes will be saved when you reconnect.';
        offlineIndicator.classList.add('visible');
      } else {
        offlineIndicator.classList.remove('visible');
      }
    }
  },
  
  // Initialize offline capabilities
  initOfflineCapabilities() {
    // Register service worker if supported
    if ('serviceWorker' in navigator) {
      navigator.serviceWorker.register('/service-worker.js')
        .then(registration => {
          console.log('Service Worker registered with scope:', registration.scope);
          this.state.serviceWorkerRegistration = registration;
        })
        .catch(error => {
          console.error('Service Worker registration failed:', error);
        });
    }
    
    // Initialize IndexedDB for offline data storage
    this.storage.init();
  },
  
  // Initialize push notifications
  initPushNotifications() {
    // Check if push notifications are supported
    if ('Notification' in window && 'PushManager' in window) {
      // Store current permission
      this.state.notificationPermission = Notification.permission;
      
      // Setup push notification subscription if permission is granted
      if (this.state.notificationPermission === 'granted') {
        this.notifications.setupPushSubscription();
      }
    } else {
      console.log('Push notifications not supported');
      this.config.pushEnabled = false;
    }
  },
  
  // Mobile menu functionality
  mobileMenu: {
    init() {
      const menuToggle = document.querySelector('.mobile-menu-toggle');
      const menuClose = document.querySelector('.mobile-menu-close');
      const menu = document.querySelector('.mobile-menu');
      
      if (menuToggle && menu) {
        menuToggle.addEventListener('click', () => {
          menu.classList.add('open');
          PRSMobile.state.isMenuOpen = true;
        });
      }
      
      if (menuClose && menu) {
        menuClose.addEventListener('click', () => {
          menu.classList.remove('open');
          PRSMobile.state.isMenuOpen = false;
        });
      }
      
      // Close menu when clicking outside
      document.addEventListener('click', (event) => {
        if (PRSMobile.state.isMenuOpen && 
            menu && 
            !menu.contains(event.target) && 
            menuToggle && 
            !menuToggle.contains(event.target)) {
          menu.classList.remove('open');
          PRSMobile.state.isMenuOpen = false;
        }
      });
    }
  },
  
  // Form handling
  forms: {
    init() {
      // Find all mobile forms
      const forms = document.querySelectorAll('form.mobile-form');
      
      forms.forEach(form => {
        form.addEventListener('submit', (event) => {
          // If offline, store form data and prevent submission
          if (!PRSMobile.state.isOnline && PRSMobile.config.offlineEnabled) {
            event.preventDefault();
            this.handleOfflineFormSubmission(form);
          } else {
            // For online submissions, we could add loading indicators here
            const submitButton = form.querySelector('[type="submit"]');
            if (submitButton) {
              submitButton.disabled = true;
              submitButton.innerHTML = 'Submitting...';
            }
          }
        });
      });
    },
    
    // Handle form submission when offline
    handleOfflineFormSubmission(form) {
      const formData = new FormData(form);
      const formObject = {};
      
      formData.forEach((value, key) => {
        formObject[key] = value;
      });
      
      const formSubmission = {
        url: form.action,
        method: form.method,
        data: formObject,
        timestamp: new Date().toISOString()
      };
      
      // Store form data for later sync
      PRSMobile.storage.storeFormData(formSubmission)
        .then(() => {
          PRSMobile.state.pendingSync.push(formSubmission);
          
          // Show success message
          alert('Your data has been saved and will be submitted when you are back online.');
          
          // Reset form
          form.reset();
        })
        .catch(error => {
          console.error('Failed to store form data:', error);
          alert('Failed to save your data. Please try again when online.');
        });
    }
  },
  
  // Navigation handling
  navigation: {
    init() {
      // Set active navigation item
      const currentPath = window.location.pathname;
      const navLinks = document.querySelectorAll('.mobile-nav-link');
      
      navLinks.forEach(link => {
        if (link.getAttribute('href') === currentPath) {
          link.classList.add('active');
        }
      });
    }
  },
  
  // IndexedDB storage for offline capabilities
  storage: {
    db: null,
    
    init() {
      // Open IndexedDB database
      const request = indexedDB.open('PRSOfflineDB', 1);
      
      request.onerror = (event) => {
        console.error('IndexedDB error:', event.target.error);
      };
      
      request.onupgradeneeded = (event) => {
        const db = event.target.result;
        
        // Create object stores
        if (!db.objectStoreNames.contains('formData')) {
          db.createObjectStore('formData', { keyPath: 'id', autoIncrement: true });
        }
        
        if (!db.objectStoreNames.contains('vaccinations')) {
          db.createObjectStore('vaccinations', { keyPath: 'id', autoIncrement: true });
        }
        
        if (!db.objectStoreNames.contains('notifications')) {
          db.createObjectStore('notifications', { keyPath: 'id', autoIncrement: true });
        }
      };
      
      request.onsuccess = (event) => {
        this.db = event.target.result;
        console.log('IndexedDB initialized');
        
        // Check for pending data to sync
        this.getPendingFormData()
          .then(pendingForms => {
            PRSMobile.state.pendingSync = pendingForms;
            
            if (pendingForms.length > 0 && PRSMobile.state.isOnline) {
              PRSMobile.sync.syncPendingData();
            }
          });
      };
    },
    
    // Store form data for offline use
    storeFormData(formData) {
      return new Promise((resolve, reject) => {
        if (!this.db) {
          reject(new Error('Database not initialized'));
          return;
        }
        
        const transaction = this.db.transaction(['formData'], 'readwrite');
        const store = transaction.objectStore('formData');
        const request = store.add(formData);
        
        request.onsuccess = () => resolve(request.result);
        request.onerror = () => reject(request.error);
      });
    },
    
    // Get pending form submissions
    getPendingFormData() {
      return new Promise((resolve, reject) => {
        if (!this.db) {
          resolve([]);
          return;
        }
        
        const transaction = this.db.transaction(['formData'], 'readonly');
        const store = transaction.objectStore('formData');
        const request = store.getAll();
        
        request.onsuccess = () => resolve(request.result);
        request.onerror = () => reject(request.error);
      });
    },
    
    // Remove form data after successful sync
    removeFormData(id) {
      return new Promise((resolve, reject) => {
        if (!this.db) {
          reject(new Error('Database not initialized'));
          return;
        }
        
        const transaction = this.db.transaction(['formData'], 'readwrite');
        const store = transaction.objectStore('formData');
        const request = store.delete(id);
        
        request.onsuccess = () => resolve();
        request.onerror = () => reject(request.error);
      });
    },
    
    // Store vaccination data for offline access
    storeVaccinationData(vaccination) {
      return new Promise((resolve, reject) => {
        if (!this.db) {
          reject(new Error('Database not initialized'));
          return;
        }
        
        const transaction = this.db.transaction(['vaccinations'], 'readwrite');
        const store = transaction.objectStore('vaccinations');
        const request = store.add(vaccination);
        
        request.onsuccess = () => resolve(request.result);
        request.onerror = () => reject(request.error);
      });
    },
    
    // Get stored vaccination data
    getVaccinationData() {
      return new Promise((resolve, reject) => {
        if (!this.db) {
          resolve([]);
          return;
        }
        
        const transaction = this.db.transaction(['vaccinations'], 'readonly');
        const store = transaction.objectStore('vaccinations');
        const request = store.getAll();
        
        request.onsuccess = () => resolve(request.result);
        request.onerror = () => reject(request.error);
      });
    }
  },
  
  // Data synchronization
  sync: {
    syncPendingData() {
      if (PRSMobile.state.pendingSync.length === 0) {
        return Promise.resolve();
      }
      
      console.log(`Syncing ${PRSMobile.state.pendingSync.length} pending submissions...`);
      
      // Process each pending submission
      const syncPromises = PRSMobile.state.pendingSync.map(submission => {
        return fetch(submission.url, {
          method: submission.method,
          headers: {
            'Content-Type': 'application/json',
          },
          body: JSON.stringify(submission.data)
        })
        .then(response => {
          if (response.ok) {
            // On success, remove from IndexedDB
            return PRSMobile.storage.removeFormData(submission.id)
              .then(() => {
                console.log(`Successfully synced submission ID ${submission.id}`);
                return { success: true, id: submission.id };
              });
          } else {
            console.error(`Failed to sync submission ID ${submission.id}: ${response.status}`);
            return { success: false, id: submission.id };
          }
        })
        .catch(error => {
          console.error(`Error syncing submission ID ${submission.id}:`, error);
          return { success: false, id: submission.id };
        });
      });
      
      return Promise.all(syncPromises)
        .then(results => {
          // Filter out successful syncs from pendingSync
          const successfulIds = results
            .filter(result => result.success)
            .map(result => result.id);
            
          PRSMobile.state.pendingSync = PRSMobile.state.pendingSync
            .filter(submission => !successfulIds.includes(submission.id));
            
          console.log(`Sync completed. ${successfulIds.length} successful, ${PRSMobile.state.pendingSync.length} pending.`);
          
          // Update UI if needed
          PRSMobile.updateOnlineStatus();
        });
    }
  },
  
  // Push notifications
  notifications: {
    setupPushSubscription() {
      if (!PRSMobile.state.serviceWorkerRegistration) {
        console.error('Service worker not registered');
        return Promise.reject(new Error('Service worker not registered'));
      }
      
      return PRSMobile.state.serviceWorkerRegistration.pushManager.getSubscription()
        .then(subscription => {
          if (subscription) {
            // Already subscribed
            return subscription;
          }
          
          // Subscribe to push notifications
          return fetch(`${PRSMobile.config.apiUrl}/notifications/vapid-public-key`)
            .then(response => response.json())
            .then(data => {
              const vapidPublicKey = data.publicKey;
              const convertedKey = this.urlBase64ToUint8Array(vapidPublicKey);
              
              return PRSMobile.state.serviceWorkerRegistration.pushManager.subscribe({
                userVisibleOnly: true,
                applicationServerKey: convertedKey
              });
            })
            .then(newSubscription => {
              // Send subscription to server
              return fetch(`${PRSMobile.config.apiUrl}/notifications/subscribe`, {
                method: 'POST',
                headers: {
                  'Content-Type': 'application/json'
                },
                body: JSON.stringify(newSubscription)
              })
              .then(() => newSubscription);
            });
        })
        .then(subscription => {
          console.log('Push notification subscription set up:', subscription);
          return subscription;
        })
        .catch(error => {
          console.error('Failed to set up push subscription:', error);
          throw error;
        });
    },
    
    // Request notification permission
    requestPermission() {
      return Notification.requestPermission()
        .then(permission => {
          PRSMobile.state.notificationPermission = permission;
          
          if (permission === 'granted') {
            return this.setupPushSubscription();
          } else {
            throw new Error('Notification permission denied');
          }
        });
    },
    
    // Helper function to convert base64 to Uint8Array for push subscription
    urlBase64ToUint8Array(base64String) {
      const padding = '='.repeat((4 - base64String.length % 4) % 4);
      const base64 = (base64String + padding)
        .replace(/-/g, '+')
        .replace(/_/g, '/');
        
      const rawData = window.atob(base64);
      const outputArray = new Uint8Array(rawData.length);
      
      for (let i = 0; i < rawData.length; ++i) {
        outputArray[i] = rawData.charCodeAt(i);
      }
      
      return outputArray;
    }
  }
};

// Initialize PRS Mobile when DOM is ready
document.addEventListener('DOMContentLoaded', () => {
  PRSMobile.init();
});
