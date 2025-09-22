document.addEventListener('DOMContentLoaded', function() {
    // If already logged in, redirect to index.html
    if (localStorage.getItem('auth_token')) {
        window.location.href = 'index.html';
        return;
    }
    const loginForm = document.getElementById('login-form');
    const errorMessage = document.getElementById('login-error');

    loginForm.addEventListener('submit', async (e) => {
        e.preventDefault();
        const username = document.getElementById('username').value;
        const password = document.getElementById('password').value;

        try {
            const response = await fetch('http://localhost:5000/login', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                },
                body: JSON.stringify({ username, password })
            });

            const data = await response.json();

            if (data.token) {
                // Store token in localStorage
                localStorage.setItem('auth_token', data.token);
                // Redirect to main page
                window.location.href = 'index.html';
            } else {
                errorMessage.textContent = data.error || 'Login failed';
            }
        } catch (error) {
            errorMessage.textContent = 'An error occurred. Please try again.';
        }
    });
});