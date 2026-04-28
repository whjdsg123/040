const AuthService = {
    TOKEN_KEY: 'access_token',
    REFRESH_TOKEN_KEY: 'refresh_token',
    USER_KEY: 'user_info',

    getAccessToken() {
        return localStorage.getItem(this.TOKEN_KEY);
    },

    getRefreshToken() {
        return localStorage.getItem(this.REFRESH_TOKEN_KEY);
    },

    getUser() {
        const userStr = localStorage.getItem(this.USER_KEY);
        return userStr ? JSON.parse(userStr) : null;
    },

    setTokens(accessToken, refreshToken, userInfo) {
        localStorage.setItem(this.TOKEN_KEY, accessToken);
        localStorage.setItem(this.REFRESH_TOKEN_KEY, refreshToken);
        if (userInfo) {
            localStorage.setItem(this.USER_KEY, JSON.stringify(userInfo));
        }
    },

    clearTokens() {
        localStorage.removeItem(this.TOKEN_KEY);
        localStorage.removeItem(this.REFRESH_TOKEN_KEY);
        localStorage.removeItem(this.USER_KEY);
    },

    isAuthenticated() {
        const token = this.getAccessToken();
        return !!token;
    },

    getAuthHeader() {
        const token = this.getAccessToken();
        return token ? `Bearer ${token}` : '';
    },

    async refreshToken() {
        const refreshToken = this.getRefreshToken();
        if (!refreshToken) {
            return false;
        }

        try {
            const response = await fetch('/api/auth/refresh', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json'
                },
                body: JSON.stringify({
                    refresh_token: refreshToken
                })
            });

            const data = await response.json();

            if (data.success && data.data.access_token) {
                localStorage.setItem(this.TOKEN_KEY, data.data.access_token);
                return true;
            }
        } catch (error) {
            console.error('Token refresh error:', error);
        }

        this.clearTokens();
        return false;
    },

    async fetchWithAuth(url, options = {}) {
        const headers = {
            ...options.headers,
            'Authorization': this.getAuthHeader()
        };

        let response = await fetch(url, {
            ...options,
            headers
        });

        if (response.status === 401) {
            const refreshed = await this.refreshToken();
            if (refreshed) {
                headers['Authorization'] = this.getAuthHeader();
                response = await fetch(url, {
                    ...options,
                    headers
                });
            } else {
                window.location.href = '/login';
            }
        }

        return response;
    }
};

document.addEventListener('DOMContentLoaded', function() {
    const loginForm = document.getElementById('loginForm');
    const registerForm = document.getElementById('registerForm');

    if (loginForm) {
        loginForm.addEventListener('submit', handleLogin);
    }

    if (registerForm) {
        registerForm.addEventListener('submit', handleRegister);
    }

    updateNavForAuth();
});

function showError(message) {
    const errorAlert = document.getElementById('errorAlert');
    const errorMessage = document.getElementById('errorMessage');
    const successAlert = document.getElementById('successAlert');

    if (successAlert) {
        successAlert.classList.add('d-none');
    }

    if (errorAlert && errorMessage) {
        errorMessage.textContent = message;
        errorAlert.classList.remove('d-none');
    }
}

function showSuccess(message) {
    const errorAlert = document.getElementById('errorAlert');
    const successAlert = document.getElementById('successAlert');
    const successMessage = document.getElementById('successMessage');

    if (errorAlert) {
        errorAlert.classList.add('d-none');
    }

    if (successAlert && successMessage) {
        successMessage.textContent = message;
        successAlert.classList.remove('d-none');
    }
}

async function handleLogin(e) {
    e.preventDefault();

    const username = document.getElementById('username').value.trim();
    const password = document.getElementById('password').value;

    if (!username || !password) {
        showError('请输入用户名和密码');
        return;
    }

    try {
        const response = await fetch('/api/auth/login', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify({
                username: username,
                password: password
            })
        });

        const data = await response.json();

        if (data.success) {
            AuthService.setTokens(
                data.data.access_token,
                data.data.refresh_token,
                {
                    user_id: data.data.user_id,
                    username: data.data.username,
                    email: data.data.email
                }
            );

            window.location.href = '/';
        } else {
            showError(data.error || '登录失败');
        }
    } catch (error) {
        console.error('Login error:', error);
        showError('登录出错，请稍后重试');
    }
}

async function handleRegister(e) {
    e.preventDefault();

    const username = document.getElementById('username').value.trim();
    const email = document.getElementById('email').value.trim();
    const password = document.getElementById('password').value;
    const confirmPassword = document.getElementById('confirmPassword').value;

    if (!username || !password) {
        showError('请填写必填项');
        return;
    }

    if (username.length < 3) {
        showError('用户名至少需要3个字符');
        return;
    }

    if (password.length < 6) {
        showError('密码至少需要6个字符');
        return;
    }

    if (password !== confirmPassword) {
        showError('两次输入的密码不一致');
        return;
    }

    if (email && !/^[\w\.-]+@[\w\.-]+\.\w+$/.test(email)) {
        showError('邮箱格式无效');
        return;
    }

    try {
        const response = await fetch('/api/auth/register', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify({
                username: username,
                email: email || null,
                password: password
            })
        });

        const data = await response.json();

        if (data.success) {
            showSuccess('注册成功！正在跳转到登录页面...');
            
            setTimeout(() => {
                window.location.href = '/login';
            }, 2000);
        } else {
            showError(data.error || '注册失败');
        }
    } catch (error) {
        console.error('Register error:', error);
        showError('注册出错，请稍后重试');
    }
}

function updateNavForAuth() {
    const isAuthenticated = AuthService.isAuthenticated();
    const user = AuthService.getUser();

    const navRight = document.querySelector('.navbar-nav.ms-auto');
    if (!navRight) return;

    if (isAuthenticated && user) {
        const existingDropdown = document.getElementById('userDropdown');
        if (existingDropdown) return;

        const loginItem = navRight.querySelector('a[href="/login"]');
        if (loginItem) {
            loginItem.closest('li').remove();
        }

        const dropdownHTML = `
            <li class="nav-item dropdown" id="userDropdown">
                <a class="nav-link dropdown-toggle" href="#" id="navbarDropdown" role="button" 
                   data-bs-toggle="dropdown" aria-expanded="false">
                    <span class="me-1">👤</span>${user.username}
                </a>
                <ul class="dropdown-menu dropdown-menu-end" aria-labelledby="navbarDropdown">
                    <li><a class="dropdown-item" href="/watchlist">我的关注</a></li>
                    <li><a class="dropdown-item" href="#" id="showNotifications">通知中心</a></li>
                    <li><hr class="dropdown-divider"></li>
                    <li><a class="dropdown-item text-danger" href="#" id="logoutBtn">退出登录</a></li>
                </ul>
            </li>
        `;

        navRight.insertAdjacentHTML('beforeend', dropdownHTML);

        const logoutBtn = document.getElementById('logoutBtn');
        if (logoutBtn) {
            logoutBtn.addEventListener('click', handleLogout);
        }
    } else {
        const existingDropdown = document.getElementById('userDropdown');
        if (existingDropdown) {
            existingDropdown.remove();
        }

        const existingLogin = navRight.querySelector('a[href="/login"]');
        if (!existingLogin) {
            const loginHTML = `
                <li class="nav-item">
                    <a class="nav-link" href="/login">登录</a>
                </li>
                <li class="nav-item">
                    <a class="nav-link" href="/register">注册</a>
                </li>
            `;
            navRight.insertAdjacentHTML('beforeend', loginHTML);
        }
    }
}

async function handleLogout(e) {
    e.preventDefault();

    try {
        await fetch('/api/auth/logout', {
            method: 'POST',
            headers: {
                'Authorization': AuthService.getAuthHeader()
            }
        });
    } catch (error) {
        console.error('Logout error:', error);
    }

    AuthService.clearTokens();
    window.location.href = '/';
}
