const TIME_ZONE_KOLKATA = 'Asia/Kolkata';

const MONTH_SHORT_FORMATTER = new Intl.DateTimeFormat('en-GB', {
  day: '2-digit',
  month: 'short',
  timeZone: TIME_ZONE_KOLKATA,
});

const FULL_DATE_FORMATTER = new Intl.DateTimeFormat('en-GB', {
  day: '2-digit',
  month: 'short',
  year: 'numeric',
  timeZone: TIME_ZONE_KOLKATA,
});

const DATE_TIME_FORMATTER = new Intl.DateTimeFormat('en-GB', {
  day: '2-digit',
  month: 'short',
  year: 'numeric',
  hour: '2-digit',
  minute: '2-digit',
  hour12: true,
  timeZone: TIME_ZONE_KOLKATA,
});

const ISO_DATE_PARTS_FORMATTER = new Intl.DateTimeFormat('en-CA', {
  year: 'numeric',
  month: '2-digit',
  day: '2-digit',
  timeZone: TIME_ZONE_KOLKATA,
});

function toValidDate(dateInput) {
  if (!dateInput) {
    return null;
  }
  const date = new Date(dateInput);
  return Number.isNaN(date.getTime()) ? null : date;
}

function parseDateOnly(dateStr) {
  if (!dateStr) {
    return null;
  }
  // Anchor YYYY-MM-DD at noon UTC so Asia/Kolkata stays on the exact calendar date.
  return toValidDate(`${dateStr}T12:00:00Z`);
}

export function getTodayKolkata() {
  const parts = ISO_DATE_PARTS_FORMATTER.formatToParts(new Date());
  const byType = Object.fromEntries(
    parts.map((part) => [part.type, part.value])
  );
  return `${byType.year}-${byType.month}-${byType.day}`;
}

export function getCurrentYearKolkata() {
  return Number(getTodayKolkata().slice(0, 4));
}

export function isBeforeStartDate(startDateStr) {
  if (!startDateStr) {
    return false;
  }
  return getTodayKolkata() < startDateStr;
}

export function formatDate(dateStr) {
  const date = parseDateOnly(dateStr);
  return date ? FULL_DATE_FORMATTER.format(date) : '';
}

export function formatDateRange(startDateStr, endDateStr) {
  const startDate = parseDateOnly(startDateStr);
  if (!startDate) {
    return '';
  }
  const endDate = parseDateOnly(endDateStr);
  if (!endDate || startDateStr === endDateStr) {
    return FULL_DATE_FORMATTER.format(startDate);
  }
  if (startDateStr.slice(0, 4) === endDateStr.slice(0, 4)) {
    return `${MONTH_SHORT_FORMATTER.format(startDate)} - ${FULL_DATE_FORMATTER.format(endDate)}`;
  }
  return `${FULL_DATE_FORMATTER.format(startDate)} - ${FULL_DATE_FORMATTER.format(endDate)}`;
}

export function formatTimestampDate(isoDateTimeStr) {
  const date = toValidDate(isoDateTimeStr);
  return date ? FULL_DATE_FORMATTER.format(date) : '';
}

export function formatDateTime(isoDateTimeStr) {
  const date = toValidDate(isoDateTimeStr);
  return date ? DATE_TIME_FORMATTER.format(date) : '';
}

export function formatDayCount(days) {
  return `${days} ${days === 1 ? 'day' : 'days'}`;
}
