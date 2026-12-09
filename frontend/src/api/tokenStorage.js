const ACCESS_TOKEN_KEY = 'leaveflow_access_token';
const REFRESH_TOKEN_KEY = 'leaveflow_refresh_token';

export function getAccessToken() {
  return sessionStorage.getItem(ACCESS_TOKEN_KEY);
}

export function getRefreshToken() {
  return sessionStorage.getItem(REFRESH_TOKEN_KEY);
}

export function setAccessToken(access) {
  sessionStorage.setItem(ACCESS_TOKEN_KEY, access);
}

export function setTokens({ access, refresh }) {
  sessionStorage.setItem(ACCESS_TOKEN_KEY, access);
  sessionStorage.setItem(REFRESH_TOKEN_KEY, refresh);
}

export function clearTokens() {
  sessionStorage.removeItem(ACCESS_TOKEN_KEY);
  sessionStorage.removeItem(REFRESH_TOKEN_KEY);
}
