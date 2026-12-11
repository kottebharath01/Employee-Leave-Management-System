const ERR_NETWORK =
  'Unable to reach the server. Check your connection and try again.';
const ERR_NOT_FOUND = 'The requested record was not found.';
const ERR_RATE_LIMIT = 'Too many requests. Please wait a minute and try again.';
const ERR_SERVER = 'Something went wrong on the server. Please try again.';
const ERR_FALLBACK = 'Something went wrong. Please try again.';

function extractFirstErrorText(value) {
  if (Array.isArray(value) && value.length > 0) {
    return String(value[0]);
  }
  if (typeof value === 'string' && value.trim()) {
    return value;
  }
  return '';
}

function extractFieldErrorMap(data) {
  if (!data || typeof data !== 'object' || Array.isArray(data)) {
    return {};
  }
  const fieldErrors = {};
  for (const [key, value] of Object.entries(data)) {
    if (key === 'detail') {
      continue;
    }
    const text = extractFirstErrorText(value);
    if (text) {
      fieldErrors[key] = text;
    }
  }
  return fieldErrors;
}

function extractFieldErrors(data) {
  const firstMessage = Object.values(extractFieldErrorMap(data))[0];
  return firstMessage || '';
}

export function getApiFieldErrors(error) {
  if (error?.response?.status !== 400) {
    return {};
  }
  return extractFieldErrorMap(error.response.data);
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
