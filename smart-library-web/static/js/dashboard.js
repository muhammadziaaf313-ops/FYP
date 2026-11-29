// Dashboard JavaScript for Smart Library System

// Typewriter Animation
class TypewriterAnimation {
    constructor(element, texts, options = {}) {
        this.element = element;
        this.texts = texts;
        this.typeSpeed = options.typeSpeed || 100;
        this.deleteSpeed = options.deleteSpeed || 50;
        this.pauseTime = options.pauseTime || 2000;
        this.currentTextIndex = 0;
        this.currentCharIndex = 0;
        this.isDeleting = false;
        this.isPaused = false;
        
        this.start();
    }
    
    start() {
        this.type();
    }
    
    type() {
        const currentText = this.texts[this.currentTextIndex];
        
        if (this.isPaused) {
            setTimeout(() => {
                this.isPaused = false;
                this.isDeleting = true;
                this.type();
            }, this.pauseTime);
            return;
        }
        
        if (this.isDeleting) {
            // Deleting characters
            this.element.textContent = currentText.substring(0, this.currentCharIndex - 1);
            this.currentCharIndex--;
            
            if (this.currentCharIndex === 0) {
                this.isDeleting = false;
                this.currentTextIndex = (this.currentTextIndex + 1) % this.texts.length;
            }
            
            setTimeout(() => this.type(), this.deleteSpeed);
        } else {
            // Typing characters
            this.element.textContent = currentText.substring(0, this.currentCharIndex + 1);
            this.currentCharIndex++;
            
            if (this.currentCharIndex === currentText.length) {
                this.isPaused = true;
            }
            
            setTimeout(() => this.type(), this.typeSpeed);
        }
    }
}

document.addEventListener('DOMContentLoaded', function() {
    // Initialize typewriter animation
    const animatedTextElement = document.getElementById('animatedText');
    if (animatedTextElement) {
        const texts = [
            'GPGC Lakki Marwat',
            'Where Technology Meets Knowledge',
            'Built For Modern Education',
            'Simplifying Knowledge Access',
            'Built For Tomorrow\'s Students',
            'Easy Access to Books, Easy Way to Success',
            'Smart System for Smart Learning',
            'Read More, Learn More, Grow More'
        ];
        
        new TypewriterAnimation(animatedTextElement, texts, {
            typeSpeed: 80,
            deleteSpeed: 40,
            pauseTime: 2500
        });
    }
    
    // Initialize loading spinner functionality
    initLoadingSpinner();
    
    // Sidebar toggle functionality
    const sidebarCollapse = document.getElementById('sidebarCollapse');
    const mobileMenuToggle = document.getElementById('mobileMenuToggle');
    const sidebar = document.getElementById('sidebar');
    const mobileOverlay = document.getElementById('mobileOverlay');
    
    // Desktop sidebar toggle
    if (sidebarCollapse) {
        sidebarCollapse.addEventListener('click', function() {
            sidebar.classList.toggle('active');
        });
    }
    
    // Mobile menu toggle
    if (mobileMenuToggle) {
        mobileMenuToggle.addEventListener('click', function() {
            sidebar.classList.toggle('active');
            mobileOverlay.classList.toggle('active');
            document.body.style.overflow = sidebar.classList.contains('active') ? 'hidden' : 'auto';
        });
    }
    
    // Close mobile menu when overlay is clicked
    if (mobileOverlay) {
        mobileOverlay.addEventListener('click', function() {
            sidebar.classList.remove('active');
            mobileOverlay.classList.remove('active');
            document.body.style.overflow = 'auto';
        });
    }
    
    // Close mobile menu when window is resized to desktop
    window.addEventListener('resize', function() {
        if (window.innerWidth >= 992) {
            sidebar.classList.remove('active');
            mobileOverlay.classList.remove('active');
            document.body.style.overflow = 'auto';
        }
    });
    
    // Add subtle fade-in to main content only (single element, no stagger loop)
    const mainContent = document.querySelector('.main-content');
    if (mainContent) {
        mainContent.classList.add('fade-in');
    }

    // Sidebar items: slide-in capped at 4 items to avoid long delay chains
    const sidebarItems = document.querySelectorAll('.sidebar ul li');
    sidebarItems.forEach((item, index) => {
        if (index < 4) {
            item.style.animationDelay = `${index * 0.05}s`;
            item.classList.add('slide-in');
        }
    });
    
    // Auto-hide flash messages
    const alerts = document.querySelectorAll('.alert');
    alerts.forEach(alert => {
        setTimeout(() => {
            if (alert.parentNode) {
                alert.style.opacity = '0';
                alert.style.transform = 'translateX(100%)';
                setTimeout(() => {
                    alert.remove();
                }, 300);
            }
        }, 5000);
    });
    
    // Button click feedback via CSS :active — no JS transform needed
    // (removed mouseenter/mouseleave inline style overrides)
});

// Utility Functions
function showMessage(message, type = 'info') {
    const flashContainer = document.querySelector('.flash-container') || createFlashContainer();
    
    const alertDiv = document.createElement('div');
    alertDiv.className = `alert alert-${type} alert-dismissible fade show`;
    alertDiv.innerHTML = `
        ${message}
        <button type="button" class="btn-close" data-bs-dismiss="alert"></button>
    `;
    
    flashContainer.appendChild(alertDiv);
    
    // Auto-hide after 5 seconds
    setTimeout(() => {
        if (alertDiv.parentNode) {
            alertDiv.style.opacity = '0';
            alertDiv.style.transform = 'translateX(100%)';
            setTimeout(() => {
                alertDiv.remove();
            }, 300);
        }
    }, 5000);
}

function createFlashContainer() {
    const container = document.createElement('div');
    container.className = 'flash-container';
    document.body.appendChild(container);
    return container;
}

// Loading animation for buttons
function showLoading(button) {
    const originalText = button.innerHTML;
    button.innerHTML = '<span class="loading"></span> Loading...';
    button.disabled = true;
    
    return function() {
        button.innerHTML = originalText;
        button.disabled = false;
    };
}

// Form validation
function validateForm(formElement) {
    const inputs = formElement.querySelectorAll('input[required], select[required]');
    let isValid = true;
    
    inputs.forEach(input => {
        if (!input.value.trim()) {
            input.classList.add('is-invalid');
            isValid = false;
        } else {
            input.classList.remove('is-invalid');
        }
    });
    
    return isValid;
}

// Search functionality with debounce
function debounce(func, wait) {
    let timeout;
    return function executedFunction(...args) {
        const later = () => {
            clearTimeout(timeout);
            func(...args);
        };
        clearTimeout(timeout);
        timeout = setTimeout(later, wait);
    };
}

// Enhanced search for books
const debouncedSearch = debounce(function(keyword, callback) {
    if (keyword.length > 2) {
        fetch(`/api/search_books?keyword=${encodeURIComponent(keyword)}`)
        .then(response => response.json())
        .then(books => {
            if (callback) callback(books);
        })
        .catch(error => {
            console.error('Search error:', error);
            showMessage('Search failed. Please try again.', 'danger');
        });
    }
}, 300);

// API call helper
async function apiCall(url, data, method = 'POST') {
    try {
        const formData = new FormData();
        Object.keys(data).forEach(key => {
            formData.append(key, data[key]);
        });
        
        const response = await fetch(url, {
            method: method,
            body: formData
        });
        
        return await response.json();
    } catch (error) {
        console.error('API call error:', error);
        return { success: false, message: 'Network error occurred' };
    }
}

// Confirmation dialog
function confirmAction(message, callback) {
    if (confirm(message)) {
        callback();
    }
}

// Page transition effects
function transitionToPage(url) {
    document.body.style.opacity = '0.8';
    document.body.style.transform = 'scale(0.98)';
    
    setTimeout(() => {
        window.location.href = url;
    }, 200);
}

// Smooth scrolling
function smoothScrollTo(element) {
    element.scrollIntoView({
        behavior: 'smooth',
        block: 'start'
    });
}

// Initialize tooltips if Bootstrap is available
if (typeof bootstrap !== 'undefined') {
    document.addEventListener('DOMContentLoaded', function() {
        const tooltipTriggerList = [].slice.call(document.querySelectorAll('[data-bs-toggle="tooltip"]'));
        tooltipTriggerList.map(function (tooltipTriggerEl) {
            return new bootstrap.Tooltip(tooltipTriggerEl);
        });
    });
}

// Keyboard shortcuts
document.addEventListener('keydown', function(e) {
    // Ctrl + / to focus search
    if (e.ctrlKey && e.key === '/') {
        e.preventDefault();
        const searchInput = document.querySelector('input[type="search"], input[placeholder*="search" i]');
        if (searchInput) {
            searchInput.focus();
        }
    }
    
    // Escape to close modals
    if (e.key === 'Escape') {
        const modals = document.querySelectorAll('.modal.show');
        modals.forEach(modal => {
            const modalInstance = bootstrap.Modal.getInstance(modal);
            if (modalInstance) {
                modalInstance.hide();
            }
        });
    }
});

// Auto-save functionality for forms
function enableAutoSave(formId) {
    const form = document.getElementById(formId);
    if (form) {
        const inputs = form.querySelectorAll('input, select, textarea');
        inputs.forEach(input => {
            input.addEventListener('change', function() {
                localStorage.setItem(`${formId}_${this.name}`, this.value);
            });
            
            // Restore saved values
            const savedValue = localStorage.getItem(`${formId}_${input.name}`);
            if (savedValue) {
                input.value = savedValue;
            }
        });
        
        // Clear saved data on successful submit
        form.addEventListener('submit', function() {
            inputs.forEach(input => {
                localStorage.removeItem(`${formId}_${input.name}`);
            });
        });
    }
}

// Print functionality
function printTable(tableId) {
    const table = document.getElementById(tableId);
    if (table) {
        const printWindow = window.open('', '_blank');
        printWindow.document.write(`
            <html>
                <head>
                    <title>Library Report</title>
                    <style>
                        body { font-family: Arial, sans-serif; margin: 20px; }
                        table { width: 100%; border-collapse: collapse; margin-top: 20px; }
                        th, td { border: 1px solid #ddd; padding: 12px; text-align: left; }
                        th { background-color: #f2f2f2; font-weight: bold; }
                        h1 { color: #333; text-align: center; }
                        .print-date { text-align: right; color: #666; margin-bottom: 20px; }
                    </style>
                </head>
                <body>
                    <h1>Smart Library System Report</h1>
                    <div class="print-date">Generated on: ${new Date().toLocaleDateString()}</div>
                    ${table.outerHTML}
                </body>
            </html>
        `);
        printWindow.document.close();
        printWindow.print();
    }
}

// Export functionality (placeholder for future implementation)
function exportData(format = 'csv') {
    showMessage(`Export to ${format.toUpperCase()} functionality will be available soon!`, 'info');
}

// Real-time clock for dashboard
function updateClock() {
    const clockElement = document.getElementById('dashboard-clock');
    if (clockElement) {
        const now = new Date();
        const timeString = now.toLocaleTimeString();
        const dateString = now.toLocaleDateString();
        clockElement.innerHTML = `${dateString} ${timeString}`;
    }
}

// Update clock every second if element exists
if (document.getElementById('dashboard-clock')) {
    setInterval(updateClock, 1000);
    updateClock(); // Initial call
}

// Loading Spinner Functions
function initLoadingSpinner() {
    // Always hide spinner on page load
    hideSpinner();
    
    // Show spinner on form submissions
    document.querySelectorAll('form').forEach(form => {
        form.addEventListener('submit', function(e) {
            const submitBtn = this.querySelector('button[type="submit"], input[type="submit"]');
            if (submitBtn && !submitBtn.disabled && this.checkValidity()) {
                showSpinner();
                submitBtn.disabled = true;
                
                // Auto-hide after 10 seconds as fallback
                setTimeout(() => {
                    hideSpinner();
                }, 10000);
            }
        });
    });
}

function showSpinner() {
    const spinner = document.getElementById('loadingSpinner');
    if (spinner) {
        spinner.classList.add('active');
        sessionStorage.setItem('spinnerActive', 'true');
    }
}

function hideSpinner() {
    const spinner = document.getElementById('loadingSpinner');
    if (spinner) {
        spinner.classList.remove('active');
        sessionStorage.removeItem('spinnerActive');
    }
    
    // Re-enable all disabled buttons
    document.querySelectorAll('button[disabled], input[type="submit"][disabled]').forEach(btn => {
        btn.disabled = false;
    });
}

// Check and hide spinner on page load
window.addEventListener('DOMContentLoaded', function() {
    hideSpinner();
});

window.addEventListener('load', function() {
    hideSpinner();
});

window.addEventListener('pageshow', function() {
    hideSpinner();
});

// Centered Success Modal Functions
function showSuccessModal(title, message) {
    const modal = document.getElementById('successModal');
    const titleElement = document.getElementById('successTitle');
    const messageElement = document.getElementById('successMessage');
    
    if (modal && titleElement && messageElement) {
        titleElement.textContent = title;
        messageElement.textContent = message;
        modal.classList.add('active');
        
        // Auto-hide after 3 seconds
        setTimeout(() => {
            hideSuccessModal();
        }, 3000);
    }
}

function hideSuccessModal() {
    const modal = document.getElementById('successModal');
    if (modal) {
        const content = modal.querySelector('.success-modal-content');
        if (content) {
            content.style.animation = 'fadeOut 0.3s ease forwards';
        }
        setTimeout(() => {
            modal.classList.remove('active');
            if (content) {
                content.style.animation = '';
            }
        }, 300);
    }
}

// Centered Error Modal Functions
function showErrorModal(title, message) {
    const modal = document.getElementById('errorModal');
    const titleElement = document.getElementById('errorTitle');
    const messageElement = document.getElementById('errorMessage');
    
    if (modal && titleElement && messageElement) {
        titleElement.textContent = title;
        messageElement.textContent = message;
        modal.classList.add('active');
        
        // Auto-hide after 4 seconds
        setTimeout(() => {
            hideErrorModal();
        }, 4000);
    }
}

function hideErrorModal() {
    const modal = document.getElementById('errorModal');
    if (modal) {
        const content = modal.querySelector('.success-modal-content');
        if (content) {
            content.style.animation = 'fadeOut 0.3s ease forwards';
        }
        setTimeout(() => {
            modal.classList.remove('active');
            if (content) {
                content.style.animation = '';
            }
        }, 300);
    }
}

// ── Dark Mode Toggle ──────────────────────────────────────────────────────────
// Self-contained. Reads localStorage on load, persists preference across pages.
(function () {
    var STORAGE_KEY = 'theme';
    var DARK_CLASS  = 'dark-mode';

    // Apply saved preference immediately (body already exists at this point
    // because this script is deferred via dashboard.js which loads at end of body)
    function applyTheme(isDark) {
        document.body.classList.toggle(DARK_CLASS, isDark);
        var icon = document.getElementById('darkModeIcon');
        if (icon) {
            icon.className = isDark ? 'fas fa-sun' : 'fas fa-moon';
        }
    }

    // Initialise from localStorage
    var saved = localStorage.getItem(STORAGE_KEY);
    applyTheme(saved === 'dark');

    // Wire up the toggle button once DOM is ready
    document.addEventListener('DOMContentLoaded', function () {
        var btn = document.getElementById('darkModeToggle');
        if (!btn) return;

        // Sync icon to current state (in case body class was set before DOMContentLoaded)
        var isDark = document.body.classList.contains(DARK_CLASS);
        var icon = document.getElementById('darkModeIcon');
        if (icon) icon.className = isDark ? 'fas fa-sun' : 'fas fa-moon';

        btn.addEventListener('click', function () {
            var nowDark = document.body.classList.toggle(DARK_CLASS);
            localStorage.setItem(STORAGE_KEY, nowDark ? 'dark' : 'light');
            var ic = document.getElementById('darkModeIcon');
            if (ic) ic.className = nowDark ? 'fas fa-sun' : 'fas fa-moon';
        });
    });
})();
// ─────────────────────────────────────────────────────────────────────────────
