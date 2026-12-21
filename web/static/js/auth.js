/**
 * Twitch authentication modal component
 * Displays the Twitch OAuth device code login UI
 */

// Ensure getAuthHeaders function is available (fallback if not loaded from main.js)
if (typeof getAuthHeaders === 'undefined') {
    function getAuthHeaders() {
        const token = localStorage.getItem('auth_token');
        return token ? { 'Authorization': `Bearer ${token}` } : {};
    }
}

// Export the login function globally so it can be called from main.js
// Function to initiate the Twitch login flow
window.initiateLogin = function() {
    // Visual feedback for login button
    const loginButton = document.getElementById('login-button');
    if (loginButton) {
        const originalText = loginButton.innerHTML;
        loginButton.disabled = true;
        loginButton.innerHTML = '<i class="fas fa-circle-notch fa-spin mr-1"></i> Initiating Login...';
          // Show toast notification
        showToast('Login', 'Starting Twitch login process...', 'info');
          // Call the login API endpoint
        fetch('/api/twitch_login', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
                ...getAuthHeaders()
            },
            body: JSON.stringify({initiate: true})
        })
        .then(response => response.json())
        .then(data => {
            if (data.success) {
                showTokenLoginModal(data);
                resetLoginButton(loginButton, originalText);
            } else {
                showToast('Error', data.error || 'Failed to initiate login', 'error');
                resetLoginButton(loginButton, originalText);
            }
        })
        .catch(error => {
            console.error('Login error:', error);
            showToast('Error', 'Failed to connect to server', 'error');
            resetLoginButton(loginButton, originalText);
        });
    }
}

// Extract a Twitch access token from a pasted redirect URL or bare token string
window.extractTwitchAccessToken = function(raw) {
    const cleaned = String(raw || '').trim().replace(/^(?:OAuth|Bearer)\s+/i, '').trim();
    if (!cleaned) {
        return null;
    }
    const paramMatch = cleaned.match(/(?:^|[#?&])access_token=([A-Za-z0-9]+)/i);
    if (paramMatch) {
        return paramMatch[1];
    }
    if (/^[A-Za-z0-9]{20,64}$/.test(cleaned)) {
        return cleaned;
    }
    return null;
};

// Show the 2-step OAuth implicit-grant token login modal
window.showTokenLoginModal = function(data) {
    let modal = document.getElementById('auth-modal');
    if (!modal) {
        modal = document.createElement('div');
        modal.id = 'auth-modal';
        modal.className = 'fixed inset-0 flex items-center justify-center z-50';
        document.body.appendChild(modal);
    }

    modal.innerHTML = `
        <div class="fixed inset-0 bg-black opacity-50"></div>
        <div class="bg-white rounded-lg w-11/12 md:w-2/3 lg:w-1/2 max-w-lg z-50 overflow-hidden shadow-xl relative">
            <div class="bg-purple-900 text-white px-4 py-2 flex justify-between items-center">
                <h3 class="font-bold text-lg">Login with Twitch</h3>
                <button id="close-modal" class="text-white hover:text-red-300" type="button" aria-label="Close">
                    <i class="fas fa-times"></i>
                </button>
            </div>
            <div class="p-4 space-y-4">
                <div>
                    <p class="text-sm font-semibold text-gray-700 mb-2">1. Open Twitch Login</p>
                    <p class="text-xs text-gray-600 mb-3">
                        Tip: Sign in to twitch.tv normally in your browser first, then click
                        <strong>1. Open Twitch Login</strong> (and <strong>Authorize</strong> if prompted for
                        <em>Twitch Android App</em>). Once redirected to
                        <code class="px-1 py-0.5 rounded bg-gray-200 text-gray-800">https://www.twitch.tv/#access_token=...</code>,
                        copy the full URL from your browser's address bar.
                        (On Android phones with the Twitch app installed, copy the link into an Incognito tab
                        or use a PC browser so the app doesn't intercept twitch.tv.)
                    </p>
                    <div class="flex flex-col sm:flex-row gap-2">
                        <button id="open-twitch-auth" type="button" class="bg-purple-600 hover:bg-purple-700 text-white font-bold py-2 px-4 rounded flex-1">
                            <i class="fab fa-twitch mr-2"></i>1. Open Twitch Login
                        </button>
                        <button id="copy-twitch-auth" type="button" class="bg-gray-600 hover:bg-gray-700 text-white font-bold py-2 px-4 rounded flex-1">
                            <i class="fas fa-copy mr-2"></i>Copy Login Link
                        </button>
                    </div>
                </div>
                <form id="twitch-token-form" class="space-y-2">
                    <label for="twitch-token-input" class="block text-sm font-semibold text-gray-700">
                        2. Paste Redirect URL or Access Token
                    </label>
                    <input
                        id="twitch-token-input"
                        type="text"
                        autocomplete="off"
                        spellcheck="false"
                        placeholder="https://www.twitch.tv/#access_token=..."
                        class="w-full px-3 py-2 border border-gray-300 rounded text-sm text-gray-900 focus:outline-none focus:ring-2 focus:ring-purple-500"
                    />
                    <div id="token-auth-feedback" class="hidden text-xs rounded px-3 py-2"></div>
                    <button id="submit-twitch-token" type="submit" class="bg-green-600 hover:bg-green-700 text-white font-bold py-2 px-4 rounded w-full">
                        <i class="fas fa-check mr-2"></i>2. Complete Login
                    </button>
                </form>
            </div>
        </div>
    `;

    const closeBtn = document.getElementById('close-modal');
    const openBtn = document.getElementById('open-twitch-auth');
    const copyBtn = document.getElementById('copy-twitch-auth');
    const form = document.getElementById('twitch-token-form');
    const tokenInput = document.getElementById('twitch-token-input');
    const submitBtn = document.getElementById('submit-twitch-token');
    const feedback = document.getElementById('token-auth-feedback');

    const showFeedback = (message, type) => {
        feedback.textContent = message;
        feedback.className = type === 'success'
            ? 'text-xs rounded px-3 py-2 bg-green-100 text-green-800'
            : 'text-xs rounded px-3 py-2 bg-red-100 text-red-800';
    };

    closeBtn.addEventListener('click', () => {
        closeDeviceCodeModal();
    });

    openBtn.addEventListener('click', () => {
        window.open(data.auth_url, '_blank', 'noopener,noreferrer');
    });

    copyBtn.addEventListener('click', () => {
        const showCopied = () => {
            const originalLabel = copyBtn.innerHTML;
            copyBtn.innerHTML = '<i class="fas fa-check mr-2"></i>Link copied!';
            setTimeout(() => {
                copyBtn.innerHTML = originalLabel;
            }, 2000);
        };
        if (navigator.clipboard && navigator.clipboard.writeText) {
            navigator.clipboard.writeText(data.auth_url).then(showCopied).catch(() => {
                fallbackCopy(data.auth_url, showCopied);
            });
        } else {
            fallbackCopy(data.auth_url, showCopied);
        }
    });

    const fallbackCopy = (text, onDone) => {
        const area = document.createElement('textarea');
        area.value = text;
        area.style.position = 'fixed';
        area.style.opacity = '0';
        document.body.appendChild(area);
        area.select();
        try {
            document.execCommand('copy');
            onDone();
        } finally {
            document.body.removeChild(area);
        }
    };

    form.addEventListener('submit', (event) => {
        event.preventDefault();
        const rawValue = tokenInput.value;
        const extracted = extractTwitchAccessToken(rawValue);
        if (!extracted) {
            showFeedback(
                'No valid access_token found. Copy the full URL containing #access_token=... after logging in.',
                'error'
            );
            return;
        }

        const originalLabel = submitBtn.innerHTML;
        submitBtn.disabled = true;
        submitBtn.innerHTML = '<i class="fas fa-circle-notch fa-spin mr-2"></i>Validating...';
        feedback.className = 'hidden';

        fetch('/api/twitch_token_login', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
                ...getAuthHeaders()
            },
            body: JSON.stringify({ token: rawValue })
        })
        .then(async response => ({ ok: response.ok, body: await response.json() }))
        .then(({ ok, body }) => {
            if (!ok || !body.success) {
                showFeedback(body.error || 'Failed to validate Twitch token.', 'error');
                submitBtn.disabled = false;
                submitBtn.innerHTML = originalLabel;
                return;
            }

            showFeedback(`Authorized as ${body.username}`, 'success');
            showToast('Success', `Logged in as ${body.username}`, 'success');
            if (typeof checkLoginStatus === 'function') {
                checkLoginStatus();
            }

            setTimeout(() => {
                closeDeviceCodeModal();
            }, 800);

            const triggerRefresh = () => {
                const manualRefreshButton = document.getElementById('manual-refresh');
                if (manualRefreshButton) {
                    manualRefreshButton.click();
                } else if (typeof refreshData === 'function') {
                    refreshData({
                        refreshChannels: true,
                        refreshCampaigns: true,
                        refreshInventory: true,
                        refreshSettings: true,
                        refreshLogin: true
                    });
                }
            };
            setTimeout(triggerRefresh, 1500);
            setTimeout(triggerRefresh, 6000);
        })
        .catch(error => {
            console.error('Token login error:', error);
            showFeedback('Failed to connect to server.', 'error');
            submitBtn.disabled = false;
            submitBtn.innerHTML = originalLabel;
        });
    });

    setTimeout(() => {
        modal.classList.add('opacity-100');
        tokenInput.focus();
    }, 10);
};

// Function to reset the login button to its original state
window.resetLoginButton = function(button, originalText) {
    button.disabled = false;
    button.innerHTML = originalText;
}

// Function to close the auth modal
window.closeDeviceCodeModal = function() {
    const modal = document.getElementById('auth-modal');
    if (modal) {
        // Remove modal with animation
        modal.classList.remove('opacity-100');
        setTimeout(() => {
            modal.remove();
        }, 300);

        // Reset login button
        const loginButton = document.getElementById('login-button');
        if (loginButton) {
            loginButton.disabled = false;
            loginButton.innerHTML = '<i class="fab fa-twitch mr-2"></i> Login with Twitch';
        }
    }
};
