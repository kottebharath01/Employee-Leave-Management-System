const ERR_NETWORK =
  'Unable to reach the server. Check your connection and try again.';
const ERR_NOT_FOUND = 'The requested record was not found.';
const ERR_RATE_LIMIT = 'Too many requests. Please wait a minute and try again.';
const ERR_SERVER = 'Something went wrong on the server. Please try again.';
const ERR_FALLBACK = 'Something went wrong. Please try again.';

function extractFieldErrors(data) {
  if (!data || typeof data !== 'object' || Array.isArray(data)) {
    return '';
  }
  for (const value of Object.values(data)) {
    if (Array.isArray(value) && value.length > 0) {
      return String(value[0]);
    }
    if (typeof value === 'string' && value.trim()) {
      return value;
    }
  }
  return '';
}

export function getApiErrorMessage(error, fallback = ERR_FALLBACK) {
  if (!error?.response) {
    return ERR_NETWORK;
  }

  const { status, data } = error.response;
  if (typeof data?.detail === 'string' && data.detail.trim()) {
    return data.detail;
  }

  const fieldError = extractFieldErrors(data);
  if (fieldError) {
    return fieldError;
  }

  if (status === 404) {
    return ERR_NOT_FOUND;
  }
  if (status === 429) {
    return ERR_RATE_LIMIT;
  }
  if (status >= 500) {
    return ERR_SERVER;
  }
  return fallback;
}
