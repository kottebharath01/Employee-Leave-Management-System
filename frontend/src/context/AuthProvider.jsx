import { useCallback, useEffect, useMemo, useState } from 'react';
import apiClient, { setOnUnauthorizedHandler } from '../api/axios';
import {
  clearTokens,
  getAccessToken,
  getRefreshToken,
  setTokens,
} from '../api/tokenStorage';
import { getApiErrorMessage } from '../utils/apiError';
import { AuthContext } from './AuthContext';

function isRetryableSessionError(error) {
  if (!error?.response) {
    return true;
  }
  const status = error.response.status;
  return status >= 500 || status === 429;
}

export default function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [loading, setLoading] = useState(true);
  const [sessionError, setSessionError] = useState('');
  const [restoreTick, setRestoreTick] = useState(0);

  const logout = useCallback(() => {
    clearTokens();
    setSessionError('');
    setUser(null);
  }, []);

  const retryRestore = useCallback(() => {
    // Flip loading before clearing sessionError so ProtectedRoute does not flash /login.
    setLoading(true);
    setSessionError('');
    setRestoreTick((prev) => prev + 1);
  }, []);

  useEffect(() => {
    let cancelled = false;
    // Forced logout clears tokens, sessionError, and user so ProtectedRoute redirects cleanly.
    setOnUnauthorizedHandler(() => {
      clearTokens();
      if (!cancelled) {
        setSessionError('');
        setUser(null);
      }
    });

    async function restoreSession() {
      if (!getAccessToken() && !getRefreshToken()) {
        if (!cancelled) {
          setSessionError('');
          setUser(null);
          setLoading(false);
        }
        return;
      }

      try {
        const { data } = await apiClient.get('/auth/me/');
        if (!cancelled) {
          setSessionError('');
          setUser(data);
        }
      } catch (error) {
        if (cancelled) {
          return;
        }
        if (isRetryableSessionError(error)) {
          setUser(null);
          setSessionError(getApiErrorMessage(error));
        } else {
          clearTokens();
          setSessionError('');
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
  }, [restoreTick]);

  const login = useCallback(async (email, password) => {
    const { data } = await apiClient.post('/auth/login/', { email, password });
    setTokens({ access: data.access, refresh: data.refresh });
    setSessionError('');
    setUser(data.user);
    return data.user;
  }, []);

  const value = useMemo(
    () => ({ user, loading, sessionError, retryRestore, login, logout }),
    [user, loading, sessionError, retryRestore, login, logout]
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}
