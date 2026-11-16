import { useState, useEffect, useCallback } from 'react';
import {
  getSessionToken,
  setSessionToken,
  clearSessionToken,
  getCachedUser,
  setCachedUser,
  authApi,
} from '../api/client';

export function useTelegramAuth() {
  const [isAuthenticated, setIsAuthenticated] = useState(Boolean(getSessionToken()));
  const [adminUser, setAdminUser] = useState(getCachedUser());
  const [isLoading, setIsLoading] = useState(true);
  const [authError, setAuthError] = useState(null);
  const [isTelegramEnv, setIsTelegramEnv] = useState(false);
  const [tgWebApp, setTgWebApp] = useState(null);

  // Initialize Telegram WebApp SDK safely
  useEffect(() => {
    try {
      const wa = window.Telegram?.WebApp;
      if (wa) {
        setTgWebApp(wa);
        setIsTelegramEnv(Boolean(wa.initData));
        wa.ready();
        wa.expand();

        // Apply Telegram theme colors if provided
        if (wa.themeParams) {
          const root = document.documentElement;
          if (wa.themeParams.bg_color) {
            root.style.setProperty('--tg-theme-bg-color', wa.themeParams.bg_color);
          }
          if (wa.themeParams.text_color) {
            root.style.setProperty('--tg-theme-text-color', wa.themeParams.text_color);
          }
          if (wa.themeParams.hint_color) {
            root.style.setProperty('--tg-theme-hint-color', wa.themeParams.hint_color);
          }
          if (wa.themeParams.button_color) {
            root.style.setProperty('--tg-theme-button-color', wa.themeParams.button_color);
            root.style.setProperty('--tg-theme-link-color', wa.themeParams.button_color);
          }
          if (wa.themeParams.button_text_color) {
            root.style.setProperty('--tg-theme-button-text-color', wa.themeParams.button_text_color);
          }
          if (wa.themeParams.secondary_bg_color) {
            root.style.setProperty('--tg-theme-secondary-bg-color', wa.themeParams.secondary_bg_color);
          }
        }
      } else {
        setIsTelegramEnv(false);
      }
    } catch (err) {
      console.warn('Telegram WebApp SDK init skipped:', err);
      setIsTelegramEnv(false);
    }
  }, []);

  // Authenticate using Telegram initData
  const authenticate = useCallback(async (customInitData = null) => {
    setIsLoading(true);
    setAuthError(null);

    const wa = window.Telegram?.WebApp;
    const initData = customInitData || wa?.initData || '';

    // If already have a valid session token, attempt refresh
    const existingToken = getSessionToken();
    if (existingToken && !customInitData) {
      try {
        const refreshRes = await authApi.refreshSession();
        if (refreshRes.ok) {
          setIsAuthenticated(true);
          if (refreshRes.user) {
            setAdminUser(refreshRes.user);
            setCachedUser(refreshRes.user);
          }
          setIsLoading(false);
          return { success: true };
        }
      } catch {
        // Fall through to initData login
      }
    }

    if (!initData) {
      setIsLoading(false);
      // If outside Telegram and no token, allow dev fallback
      if (!existingToken) {
        setAuthError('No Telegram initData found. Run inside Telegram Mini App or provide dev credentials.');
      }
      return { success: false, error: 'missing_init_data' };
    }

    try {
      const res = await authApi.createSession(initData);
      if (res.ok && res.session_token) {
        setIsAuthenticated(true);
        setAdminUser(res.user);
        setCachedUser(res.user);
        setIsLoading(false);
        return { success: true };
      } else {
        clearSessionToken();
        setIsAuthenticated(false);
        setAdminUser(null);
        setAuthError(res.message || 'Authentication rejected by server.');
        setIsLoading(false);
        return { success: false, error: res.error, message: res.message };
      }
    } catch (err) {
      clearSessionToken();
      setIsAuthenticated(false);
      setAdminUser(null);
      setAuthError(err?.message || 'Authentication request failed.');
      setIsLoading(false);
      return { success: false, error: 'network_error', message: err?.message };
    }
  }, []);

  // Auto-authenticate on mount if inside Telegram
  useEffect(() => {
    const wa = window.Telegram?.WebApp;
    if (wa?.initData) {
      authenticate(wa.initData);
    } else if (getSessionToken()) {
      authenticate();
    } else {
      setIsLoading(false);
    }
  }, [authenticate]);

  const logout = useCallback(async () => {
    setIsLoading(true);
    try {
      await authApi.logout();
    } finally {
      clearSessionToken();
      setIsAuthenticated(false);
      setAdminUser(null);
      setIsLoading(false);
    }
  }, []);

  return {
    isAuthenticated,
    adminUser,
    isLoading,
    authError,
    isTelegramEnv,
    tgWebApp,
    authenticate,
    logout,
  };
}
