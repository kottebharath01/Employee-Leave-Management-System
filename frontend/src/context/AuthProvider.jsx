import { useCallback, useEffect, useMemo, useState } from 'react';
import apiClient, { setOnUnauthorizedHandler } from '../api/axios';
import {
  clearTokens,
  getAccessToken,
  getRefreshToken,
  setTokens,
} from '../api/tokenStorage';
import { AuthContext } from './AuthContext';

export default function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [loading, setLoading] = useState(true);

  const logout = useCallback(() => {
    clearTokens();
    setUser(null);
  }, []);

  useEffect(() => {
    let cancelled = false;
    // Forced logout clears tokens and nulls user so ProtectedRoute redirects cleanly.
    setOnUnauthorizedHandler(() => {
      clearTokens();
      if (!cancelled) {
        setUser(null);
      }
    });

    async function restoreSession() {
      if (!getAccessToken() && !getRefreshToken()) {
        if (!cancelled) {
          setUser(null);
          setLoading(false);
        }
        return;
      }

      try {
        const { data } = await apiClient.get('/auth/me/');
        if (!cancelled) {
          setUser(data);
        }
      } catch {
        clearTokens();
        if (!cancelled) {
          setUser(null);
        }
      } finally {
        if (!cancelled) {
          setLoading(false);
        }
      }
    }

    restoreSession();
    return () => {
      cancelled = true;
    };
  }, []);

  const login = useCallback(async (email, password) => {
    const { data } = await apiClient.post('/auth/login/', { email, password });
    setTokens({ access: data.access, refresh: data.refresh });
    setUser(data.user);
    return data.user;
  }, []);

  const value = useMemo(
    () => ({ user, loading, login, logout }),
    [user, loading, login, logout]
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}
