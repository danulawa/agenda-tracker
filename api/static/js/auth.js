/* ----------------------------------------------------
   Live Agenda Tracker - Frontend Supabase Auth Helper
   Handles login, OAuth redirects, session checking,
   and injects JWT Bearer tokens into API headers.
---------------------------------------------------- */

let supabase = null;
let isMockMode = false;

// 1. Initialize Supabase Client dynamically from injected server credentials
const supabaseUrl = document.querySelector('meta[name="supabase-url"]')?.getAttribute('content');
const supabaseKey = document.querySelector('meta[name="supabase-anon-key"]')?.getAttribute('content');

if (supabaseUrl && supabaseKey && supabaseUrl !== "" && supabaseKey !== "") {
    try {
        // Load supabase client from the loaded CDN
        if (typeof window.supabase !== 'undefined') {
            supabase = window.supabase.createClient(supabaseUrl, supabaseKey);
            console.log("Supabase Client initialized successfully.");
        } else {
            console.warn("Supabase SDK is not loaded. Falling back to mock auth.");
            isMockMode = true;
        }
    } catch (e) {
        console.error("Error initializing Supabase client:", e);
        isMockMode = true;
    }
} else {
    console.warn("Supabase credentials missing in backend environment. Local Developer Mock Auth enabled.");
    isMockMode = true;
}

// 2. Core Auth Interface
const Auth = {
    /**
     * Check if the user is authenticated (either live or mock).
     */
    async checkSession() {
        if (isMockMode) {
            const mockToken = localStorage.getItem("agenda_mock_token");
            return mockToken === "mock-admin-token";
        }
        
        if (!supabase) return false;
        
        try {
            const { data, error } = await supabase.auth.getSession();
            if (error || !data.session) {
                return false;
            }
            return true;
        } catch (e) {
            return false;
        }
    },

    /**
     * Retrieve the raw JWT or Mock token for Authorization headers.
     */
    async getAccessToken() {
        if (isMockMode) {
            return localStorage.getItem("agenda_mock_token") || "";
        }
        
        if (!supabase) return "";
        
        try {
            const { data, error } = await supabase.auth.getSession();
            if (error || !data.session) {
                return "";
            }
            return data.session.access_token;
        } catch (e) {
            return "";
        }
    },

    /**
     * Get pre-formatted HTTP Headers with authorization token injected.
     */
    async getAuthHeaders() {
        const token = await this.getAccessToken();
        return {
            "Content-Type": "application/json",
            "Authorization": `Bearer ${token}`
        };
    },

    /**
     * Authenticate using Email & Password.
     */
    async loginWithEmail(email, password) {
        if (isMockMode) {
            // Mock Login verification
            if (email === "admin@agendatrack.local" && password === "admin123") {
                localStorage.setItem("agenda_mock_token", "mock-admin-token");
                localStorage.setItem("agenda_user_email", email);
                return { success: true };
            } else if (email === "admin@agendatrack.local") {
                return { success: false, error: "Incorrect password. (Try 'admin123' locally)" };
            } else {
                return { success: false, error: "Invalid credentials. Use 'admin@agendatrack.local' and 'admin123' to test locally." };
            }
        }

        if (!supabase) {
            return { success: false, error: "Authentication system is not configured." };
        }

        try {
            const { data, error } = await supabase.auth.signInWithPassword({
                email: email,
                password: password
            });

            if (error) {
                return { success: false, error: error.message };
            }

            localStorage.setItem("agenda_user_email", data.user.email);
            return { success: true };
        } catch (e) {
            return { success: false, error: e.message || "An unexpected error occurred." };
        }
    },

    /**
     * Authenticate using Google OAuth 2.0.
     */
    async loginWithGoogle() {
        if (isMockMode) {
            // Simply log in mock admin immediately for seamless DX
            localStorage.setItem("agenda_mock_token", "mock-admin-token");
            localStorage.setItem("agenda_user_email", "google-developer@agendatrack.local");
            window.location.href = "/admin";
            return;
        }

        if (!supabase) {
            alert("OAuth is unavailable: Supabase is not configured.");
            return;
        }

        try {
            const { error } = await supabase.auth.signInWithOAuth({
                provider: 'google',
                options: {
                    redirectTo: `${window.location.origin}/admin`
                }
            });

            if (error) {
                alert(`Google Login failed: ${error.message}`);
            }
        } catch (e) {
            alert(`Unexpected error starting OAuth: ${e.message}`);
        }
    },

    /**
     * Terminate active session and redirect.
     */
    async logout() {
        if (isMockMode) {
            localStorage.removeItem("agenda_mock_token");
            localStorage.removeItem("agenda_user_email");
            window.location.href = "/login";
            return;
        }

        if (supabase) {
            await supabase.auth.signOut();
        }
        localStorage.removeItem("agenda_user_email");
        window.location.href = "/login";
    },

    /**
     * Get active logged in user's email address.
     */
    getUserEmail() {
        return localStorage.getItem("agenda_user_email") || "Admin User";
    },

    /**
     * Require that a session is present. Otherwise redirect.
     */
    async enforceAuth() {
        const hasSession = await this.checkSession();
        if (!hasSession) {
            window.location.href = "/login";
        }
    },

    /**
     * If user is already logged in, redirect them away from login.
     */
    async enforceGuest() {
        const hasSession = await this.checkSession();
        if (hasSession) {
            window.location.href = "/admin";
        }
    }
};

// Export to window object for global availability
window.Auth = Auth;
