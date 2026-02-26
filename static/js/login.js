/**
 * JavaScript para Página de Login
 * Funcionalidades: Toggle password, validação, loading state
 */

document.addEventListener('DOMContentLoaded', function() {
    const togglePasswordBtn = document.getElementById('togglePassword');
    const passwordInput = document.getElementById('senha');
    const loginForm = document.getElementById('loginForm');
    const btnLogin = document.getElementById('btnLogin');
    
    // Toggle Password Visibility
    if (togglePasswordBtn && passwordInput) {
        togglePasswordBtn.addEventListener('click', function() {
            const type = passwordInput.getAttribute('type') === 'password' ? 'text' : 'password';
            passwordInput.setAttribute('type', type);
            
            const icon = this.querySelector('i');
            if (type === 'password') {
                icon.classList.remove('bi-eye-slash');
                icon.classList.add('bi-eye');
                this.setAttribute('aria-label', 'Mostrar senha');
            } else {
                icon.classList.remove('bi-eye');
                icon.classList.add('bi-eye-slash');
                this.setAttribute('aria-label', 'Ocultar senha');
            }
        });
    }
    
    // Validação em tempo real
    if (passwordInput) {
        passwordInput.addEventListener('input', function() {
            if (this.value.length > 0) {
                this.classList.remove('is-invalid');
                this.classList.add('is-valid');
            } else {
                this.classList.remove('is-valid', 'is-invalid');
            }
        });
    }
    
    const emailInput = document.getElementById('email');
    if (emailInput) {
        emailInput.addEventListener('input', function() {
            const emailRegex = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;
            if (this.value.length > 0) {
                if (emailRegex.test(this.value)) {
                    this.classList.remove('is-invalid');
                    this.classList.add('is-valid');
                } else {
                    this.classList.remove('is-valid');
                    this.classList.add('is-invalid');
                }
            } else {
                this.classList.remove('is-valid', 'is-invalid');
            }
        });
    }
    
    // Loading state no submit
    if (loginForm && btnLogin) {
        loginForm.addEventListener('submit', function(e) {
            // Validar antes de mostrar loading
            const email = emailInput.value.trim();
            const senha = passwordInput.value.trim();
            
            if (!email || !senha) {
                e.preventDefault();
                return;
            }
            
            // Mostrar loading
            btnLogin.disabled = true;
            btnLogin.classList.add('loading');
            
            // Se houver erro, remover loading após 2 segundos
            setTimeout(() => {
                if (btnLogin.disabled) {
                    btnLogin.disabled = false;
                    btnLogin.classList.remove('loading');
                }
            }, 2000);
        });
    }
    
    // Foco automático no primeiro campo vazio
    if (emailInput && !emailInput.value) {
        emailInput.focus();
    } else if (passwordInput && !passwordInput.value) {
        passwordInput.focus();
    }
    
    // Animações suaves nos inputs
    const inputs = document.querySelectorAll('.form-control');
    inputs.forEach(input => {
        input.addEventListener('focus', function() {
            this.parentElement.classList.add('focused');
        });
        
        input.addEventListener('blur', function() {
            this.parentElement.classList.remove('focused');
            if (!this.value) {
                this.classList.remove('is-valid', 'is-invalid');
            }
        });
    });
});




