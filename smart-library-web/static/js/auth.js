const sign_in_btn = document.querySelector("#sign-in-btn");
const sign_up_btn = document.querySelector("#sign-up-btn");
const container = document.querySelector(".container");

sign_up_btn.addEventListener("click", () => {
    container.classList.add("sign-up-mode");
});

sign_in_btn.addEventListener("click", () => {
    container.classList.remove("sign-up-mode");
});

function selectRole(role) {
    const roleInput = document.getElementById('roleInput');
    const adminFields = document.getElementById('adminFields');
    const studentFields = document.getElementById('studentFields');
    const adminUsername = document.getElementById('adminUsername');
    const studentUsername = document.getElementById('studentUsername');
    
    if (!roleInput || !adminFields || !studentFields) return;
    
    roleInput.value = role;
    document.querySelectorAll('.role-btn').forEach(btn => {
        btn.classList.toggle('active', btn.dataset.role === role);
    });
    
    if (role === 'admin') {
        adminFields.style.display = 'grid';
        studentFields.style.display = 'none';
        if (adminUsername) adminUsername.setAttribute('required', 'required');
        if (studentUsername) studentUsername.removeAttribute('required');
    } else {
        adminFields.style.display = 'none';
        studentFields.style.display = 'grid';
        if (adminUsername) adminUsername.removeAttribute('required');
        if (studentUsername) studentUsername.setAttribute('required', 'required');
    }
}

document.addEventListener('DOMContentLoaded', function() {
    selectRole('admin');
    const flashMessages = document.querySelectorAll('.flash-message');
    
    flashMessages.forEach(message => {
        const closeBtn = message.querySelector('.close-flash');
        
        // Auto-hide after 5 seconds
        setTimeout(() => {
            message.style.animation = 'slideOut 0.5s ease-out forwards';
            setTimeout(() => {
                message.remove();
            }, 500);
        }, 5000);
        
        // Manual close
        closeBtn.addEventListener('click', () => {
            message.style.animation = 'slideOut 0.5s ease-out forwards';
            setTimeout(() => {
                message.remove();
            }, 500);
        });
    });
});

// Add slideOut animation
const style = document.createElement('style');
style.textContent = `
    @keyframes slideOut {
        from {
            transform: translateX(0);
            opacity: 1;
        }
        to {
            transform: translateX(100%);
            opacity: 0;
        }
    }
`;
document.head.appendChild(style);

// Form validation
document.querySelectorAll('form').forEach(form => {
    form.addEventListener('submit', function(e) {
        const inputs = this.querySelectorAll('input[required], select[required]');
        let isValid = true;
        
        inputs.forEach(input => {
            if (!input.value.trim()) {
                input.style.borderColor = '#ff6b6b';
                isValid = false;
            } else {
                input.style.borderColor = '';
            }
        });
        
        if (!isValid) {
            e.preventDefault();
            showFlashMessage('Please fill all required fields', 'error');
        }
    });
});

// Show flash message function
function showFlashMessage(message, type) {
    const flashContainer = document.querySelector('.flash-messages') || createFlashContainer();
    
    const flashDiv = document.createElement('div');
    flashDiv.className = `flash-message flash-${type}`;
    flashDiv.innerHTML = `
        ${message}
        <span class="close-flash">&times;</span>
    `;
    
    flashContainer.appendChild(flashDiv);
    
    // Auto-hide and manual close functionality
    const closeBtn = flashDiv.querySelector('.close-flash');
    
    setTimeout(() => {
        flashDiv.style.animation = 'slideOut 0.5s ease-out forwards';
        setTimeout(() => flashDiv.remove(), 500);
    }, 5000);
    
    closeBtn.addEventListener('click', () => {
        flashDiv.style.animation = 'slideOut 0.5s ease-out forwards';
        setTimeout(() => flashDiv.remove(), 500);
    });
}

function createFlashContainer() {
    const container = document.createElement('div');
    container.className = 'flash-messages';
    document.body.appendChild(container);
    return container;
}

// Loading Spinner Functions
function initLoadingSpinner() {
    // Always hide spinner on page load
    hideSpinner();
    
    // Show spinner on login/register form submissions
    document.querySelectorAll('form').forEach(form => {
        form.addEventListener('submit', function(e) {
            const inputs = this.querySelectorAll('input[required], select[required]');
            let isValid = true;
            
            inputs.forEach(input => {
                if (!input.value.trim()) {
                    isValid = false;
                }
            });
            
            if (isValid) {
                showSpinner();
                const submitBtn = this.querySelector('input[type="submit"], button[type="submit"]');
                if (submitBtn) {
                    submitBtn.disabled = true;
                }
                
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

// Initialize loading spinner on page load
document.addEventListener('DOMContentLoaded', initLoadingSpinner);

// Check and hide spinner on page load
window.addEventListener('load', function() {
    hideSpinner();
});

window.addEventListener('pageshow', function() {
    hideSpinner();
});