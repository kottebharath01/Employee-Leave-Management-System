import axios from 'axios';
import {
  clearTokens,
  getAccessToken,
  getRefreshToken,
  setAccessToken,
} from './tokenStorage';

const API_BASE_URL = import.meta.env.VITE_API_URL;
const AUTH_BYPASS_PATHS = ['/auth/login/', '/auth/refresh/'];

const apiClient = axios.create({
  baseURL: API_BASE_URL,
  headers: {
    'Content-Type': 'application/json',
  },
});

let isRefreshing = false;
let failedQueue = [];
let onUnauthorizedHandler = () => {
  clearTokens();
};

export function setOnUnauthorizedHandler(handler) {
  onUnauthorizedHandler = handler;
}

function isAuthBypassRequest(url = '') {
  return AUTH_BYPASS_PATHS.some((path) => url.includes(path));
}

function flushQueue(error, newAccessToken = null) {
  failedQueue.forEach(({ resolve, reject }) => {
    if (error) {
      reject(error);
    } else {
      resolve(newAccessToken);
    }
  });
  failedQueue = [];
}

function triggerUnauthorized() {
  clearTokens();
  onUnauthorizedHandler();
}

apiClient.interceptors.request.use((config) => {
  const token = getAccessToken();
  if (token && !isAuthBypassRequest(config.url)) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

apiClient.interceptors.response.use(
  (response) => response,
  async (error) => {
    const originalRequest = error.config;
    const status = error.response?.status;

    if (
      !originalRequest ||
      status !== 401 ||
      originalRequest._retry === true ||
      isAuthBypassRequest(originalRequest.url)
    ) {
      return Promise.reject(error);
    }

    if (isRefreshing) {
      return new Promise((resolve, reject) => {
        failedQueue.push({
          resolve: (newToken) => {
            // Set _retry before retrying queued requests so a second 401 cannot loop.
            originalRequest._retry = true;
            originalRequest.headers.Authorization = `Bearer ${newToken}`;
            resolve(apiClient(originalRequest));
          },
          reject,
        });
      });
    }

    const refreshToken = getRefreshToken();
    if (!refreshToken) {
      triggerUnauthorized();
      return Promise.reject(error);
    }

    isRefreshing = true;
    originalRequest._retry = true;

    try {
      // Call axios directly so /auth/refresh/ never re-enters apiClient interceptors.
      const { data } = await axios.post(
        `${API_BASE_URL}/auth/refresh/`,
        { refresh: refreshToken },
        { headers: { 'Content-Type': 'application/json' } }
      );
      setAccessToken(data.access);
      originalRequest.headers.Authorization = `Bearer ${data.access}`;
      flushQueue(null, data.access);
      return apiClient(originalRequest);
    } catch (refreshError) {
      flushQueue(refreshError, null);
      const refreshStatus = refreshError.response?.status;
      // Preserve tokens on network/5xx refresh drops; clear only on rejected auth.
      if (refreshStatus === 401 || refreshStatus === 403) {
        triggerUnauthorized();
      }
      return Promise.reject(refreshError);
    } finally {
      isRefreshing = false;
    }
  }
);

export default apiClient;
