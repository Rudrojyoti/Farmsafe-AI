document.addEventListener('DOMContentLoaded', () => {
    const registerLink = document.getElementById('registerLink');
    const loginLink = document.getElementById('loginLink');
    const loginError = document.getElementById('loginError');
    const loginFields = document.querySelectorAll('#loginForm input');

    if (registerLink) {
        registerLink.addEventListener('click', (event) => {
            event.preventDefault();
            window.location.href = '/register';
        });
    }

    if (loginLink) {
        loginLink.addEventListener('click', (event) => {
            event.preventDefault();
            window.location.href = '/login';
        });
    }

    loginFields.forEach((field) => {
        field.addEventListener('input', () => {
            if (loginError) {
                loginError.hidden = true;
                const message = loginError.querySelector('span');
                if (message) {
                    message.textContent = '';
                }
            }
        });
    });
});
