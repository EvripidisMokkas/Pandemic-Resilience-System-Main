/**
 * Service Worker for Pandemic Resilience System
 * -------------------------------------------
 * Provides offline capabilities, caching, and push notification handling
 */

const CACHE_NAME = 'prs-cache-v1';
const STATIC_ASSETS = [
  '/',
  '/static/css/mobile.css',
  '/static/css/bootstrap.min.css',
  '/static/js/mobile.js',
  '/static/js/bootstrap.min.js',
  '/static/js/jquery.min.js',
  '/static/js/chart.min.js',
  '/static/js/leaflet.js',
  '/static/images/logo.png',
  '/static/images/icons/icon-192x192.png',
  '/static/images/icons/icon-512x512.png',
  '/offline.html'
];

// Install event - Pre-cache static assets
self.addEventListener('install', event => {
  console.log('[Service Worker] Installing Service Worker...');
  
  // Skip waiting to ensure the new service worker activates immediately
  self.skipWaiting();
  
  event.waitUntil(
    caches.open(CACHE_NAME)
      .then(cache => {
        console.log('[Service Worker] Pre-caching static assets');
        return cache.addAll(STATIC_ASSETS);
      })
      .catch(error => {
        console.error('[Service Worker] Pre-caching failed:', error);
      })
  );
});

// Activate event - Clean up old caches
self.addEventListener('activate', event => {
  console.log('[Service Worker] Activating Service Worker...');
  
  // Claim clients to ensure the service worker controls all clients immediately
  event.waitUntil(self.clients.claim());
  
  // Clean up old caches
  event.waitUntil(
    caches.keys()
      .then(cacheNames => {
        return Promise.all(
          cacheNames.filter(cacheName => {
            return cacheName !== CACHE_NAME;
          }).map(cacheName => {
            console.log('[Service Worker] Removing old cache:', cacheName);
            return caches.delete(cacheName);
          })
        );
      })
  );
});

// Fetch event - Serve from cache or network
self.addEventListener('fetch', event => {
  const url = new URL(event.request.url);
  
  // Skip non-GET requests
  if (event.request.method !== 'GET') {
    return;
  }
  
  // Handle API requests
  if (url.pathname.startsWith('/api/')) {
    // For API requests, try network first, then fall back to offline handling
    event.respondWith(
      fetch(event.request)
        .catch(error => {
          console.log('[Service Worker] API fetch failed, returning offline response');
          
          // For vaccination data requests, try to serve from IndexedDB
          if (url.pathname.includes('/api/v1/vaccination-records')) {
            return serveVaccinationDataFromIndexedDB()
              .then(data => {
                if (data) {
                  return new Response(JSON.stringify(data), {
                    headers: { 'Content-Type': 'application/json' }
                  });
                }
                
                // If no cached data, return empty data with offline flag
                return new Response(JSON.stringify({
                  offline: true,
                  data: []
                }), {
                  headers: { 'Content-Type': 'application/json' }
                });
              });
          }
          
          // For other API requests, return offline indicator
          return new Response(JSON.stringify({
            offline: true,
            message: 'You are currently offline'
          }), {
            headers: { 'Content-Type': 'application/json' }
          });
        })
    );
    return;
  }
  
  // For navigation requests (HTML pages), use network-first strategy
  if (event.request.mode === 'navigate') {
    event.respondWith(
      fetch(event.request)
        .catch(() => {
          console.log('[Service Worker] Navigation fetch failed, serving offline page');
          return caches.match('/offline.html');
        })
    );
    return;
  }
  
  // For static assets, use cache-first strategy
  if (isStaticAsset(url.pathname)) {
    event.respondWith(
      caches.match(event.request)
        .then(response => {
          if (response) {
            console.log('[Service Worker] Serving from cache:', url.pathname);
            return response;
          }
          
          // Not in cache, get from network
          console.log('[Service Worker] Fetching resource:', url.pathname);
          return fetch(event.request)
            .then(networkResponse => {
              // Cache the fetched resource
              const clonedResponse = networkResponse.clone();
              caches.open(CACHE_NAME)
                .then(cache => {
                  cache.put(event.request, clonedResponse);
                });
              return networkResponse;
            });
        })
    );
    return;
  }
  
  // For all other requests, use network-first strategy
  event.respondWith(
    fetch(event.request)
      .catch(() => {
        return caches.match(event.request);
      })
  );
});

// Push event - Handle push notifications
self.addEventListener('push', event => {
  console.log('[Service Worker] Push notification received:', event);
  
  let notification = {
    title: 'Pandemic Resilience System',
    options: {
      body: 'New notification',
      icon: '/static/images/icons/icon-192x192.png',
      badge: '/static/images/icons/badge-72x72.png',
      data: {}
    }
  };
  
  // Try to parse notification data from the push event
  if (event.data) {
    try {
      const data = event.data.json();
      notification = {
        title: data.title || notification.title,
        options: {
          ...notification.options,
          body: data.body || notification.options.body,
          data: data.data || {}
        }
      };
    } catch (error) {
      console.error('[Service Worker] Failed to parse push data:', error);
    }
  }
  
  // Show the notification
  event.waitUntil(
    self.registration.showNotification(notification.title, notification.options)
      .then(() => {
        // Store notification in IndexedDB for offline access
        return storeNotificationInIndexedDB(notification);
      })
  );
});

// Notification click event - Handle notification clicks
self.addEventListener('notificationclick', event => {
  console.log('[Service Worker] Notification clicked:', event);
  
  // Close the notification
  event.notification.close();
  
  // Get notification data
  const data = event.notification.data || {};
  
  // Define the URL to open
  let url = '/';
  
  // If notification has a specific URL, use that
  if (data.url) {
    url = data.url;
  } else if (data.type === 'vaccination') {
    url = '/vaccination-records';
  } else if (data.type === 'supply') {
    url = '/supplies';
  }
  
  // Open or focus the relevant page
  event.waitUntil(
    clients.matchAll({ type: 'window' })
      .then(windowClients => {
        // Check if there is already a window with the URL
        for (let client of windowClients) {
          if (client.url === url && 'focus' in client) {
            return client.focus();
          }
        }
        
        // If no existing window, open a new one
        if (clients.openWindow) {
          return clients.openWindow(url);
        }
      })
  );
});

// Sync event - Handle background sync
self.addEventListener('sync', event => {
  console.log('[Service Worker] Background sync event:', event);
  
  if (event.tag === 'sync-forms') {
    event.waitUntil(syncFormData());
  } else if (event.tag === 'sync-vaccinations') {
    event.waitUntil(syncVaccinationData());
  }
});

// Helper function to check if a URL is for a static asset
function isStaticAsset(pathname) {
  const staticExtensions = ['.css', '.js', '.jpg', '.jpeg', '.png', '.gif', '.svg', '.ico', '.woff', '.woff2', '.ttf', '.eot'];
  return staticExtensions.some(ext => pathname.endsWith(ext)) || STATIC_ASSETS.includes(pathname);
}

// Helper function to serve vaccination data from IndexedDB
function serveVaccinationDataFromIndexedDB() {
  return new Promise((resolve, reject) => {
    // Open IndexedDB database
    const request = indexedDB.open('PRSOfflineDB', 1);
    
    request.onerror = error => {
      console.error('[Service Worker] IndexedDB error:', error);
      resolve(null);
    };
    
    request.onsuccess = event => {
      const db = event.target.result;
      
      // Get vaccination data from the store
      try {
        const transaction = db.transaction(['vaccinations'], 'readonly');
        const store = transaction.objectStore('vaccinations');
        const getAllRequest = store.getAll();
        
        getAllRequest.onsuccess = () => {
          resolve({
            offline: true,
            data: getAllRequest.result
          });
        };
        
        getAllRequest.onerror = error => {
          console.error('[Service Worker] Failed to get vaccination data:', error);
          resolve(null);
        };
      } catch (error) {
        console.error('[Service Worker] IndexedDB transaction error:', error);
        resolve(null);
      }
    };
    
    request.onupgradeneeded = event => {
      const db = event.target.result;
      
      // Create necessary object stores if they don't exist
      if (!db.objectStoreNames.contains('vaccinations')) {
        db.createObjectStore('vaccinations', { keyPath: 'id', autoIncrement: true });
      }
      
      if (!db.objectStoreNames.contains('notifications')) {
        db.createObjectStore('notifications', { keyPath: 'id', autoIncrement: true });
      }
    };
  });
}

// Helper function to store notification in IndexedDB
function storeNotificationInIndexedDB(notification) {
  return new Promise((resolve, reject) => {
    // Open IndexedDB database
    const request = indexedDB.open('PRSOfflineDB', 1);
    
    request.onerror = error => {
      console.error('[Service Worker] IndexedDB error:', error);
      resolve();
    };
    
    request.onsuccess = event => {
      const db = event.target.result;
      
      // Store notification data
      try {
        const transaction = db.transaction(['notifications'], 'readwrite');
        const store = transaction.objectStore('notifications');
        
        const notificationData = {
          title: notification.title,
          body: notification.options.body,
          timestamp: new Date().toISOString(),
          data: notification.options.data
        };
        
        store.add(notificationData);
        resolve();
      } catch (error) {
        console.error('[Service Worker] Failed to store notification:', error);
        resolve();
      }
    };
    
    request.onupgradeneeded = event => {
      const db = event.target.result;
      
      // Create notifications store if it doesn't exist
      if (!db.objectStoreNames.contains('notifications')) {
        db.createObjectStore('notifications', { keyPath: 'id', autoIncrement: true });
      }
    };
  });
}

// Helper function to sync form data
function syncFormData() {
  return new Promise((resolve, reject) => {
    // Open IndexedDB database
    const request = indexedDB.open('PRSOfflineDB', 1);
    
    request.onerror = error => {
      console.error('[Service Worker] IndexedDB error:', error);
      resolve();
    };
    
    request.onsuccess = event => {
      const db = event.target.result;
      
      // Get pending form submissions
      try {
        const transaction = db.transaction(['formData'], 'readonly');
        const store = transaction.objectStore('formData');
        const getAllRequest = store.getAll();
        
        getAllRequest.onsuccess = () => {
          const formSubmissions = getAllRequest.result;
          
          if (formSubmissions.length === 0) {
            console.log('[Service Worker] No pending form submissions to sync');
            resolve();
            return;
          }
          
          console.log('[Service Worker] Syncing', formSubmissions.length, 'form submissions');
          
          // Process each submission
          Promise.all(formSubmissions.map(submission => {
            return fetch(submission.url, {
              method: submission.method,
              headers: {
                'Content-Type': 'application/json',
              },
              body: JSON.stringify(submission.data)
            })
            .then(response => {
              if (response.ok) {
                // Remove from IndexedDB on success
                const deleteTransaction = db.transaction(['formData'], 'readwrite');
                const deleteStore = deleteTransaction.objectStore('formData');
                deleteStore.delete(submission.id);
                return true;
              }
              return false;
            })
            .catch(error => {
              console.error('[Service Worker] Sync error:', error);
              return false;
            });
          }))
          .then(results => {
            const successCount = results.filter(success => success).length;
            console.log(`[Service Worker] Sync completed. ${successCount} successful, ${results.length - successCount} failed.`);
            resolve();
          });
        };
        
        getAllRequest.onerror = error => {
          console.error('[Service Worker] Failed to get form submissions:', error);
          resolve();
        };
      } catch (error) {
        console.error('[Service Worker] IndexedDB transaction error:', error);
        resolve();
      }
    };
  });
}

// Helper function to sync vaccination data
function syncVaccinationData() {
  // Similar implementation to syncFormData but for vaccination data
  // This would be implemented based on the specific vaccination data structure
  console.log('[Service Worker] Vaccination data sync not implemented yet');
  return Promise.resolve();
}
