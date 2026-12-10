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

function parseDateOnly(dateStr) {
  // Anchor YYYY-MM-DD at noon UTC so Asia/Kolkata stays on the exact calendar date.
  return new Date(`${dateStr}T12:00:00Z`);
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
  if (!dateStr) {
    return '';
  }
  return FULL_DATE_FORMATTER.format(parseDateOnly(dateStr));
}

export function formatDateRange(startDateStr, endDateStr) {
  if (!startDateStr) {
    return '';
  }
  if (!endDateStr || startDateStr === endDateStr) {
    return formatDate(startDateStr);
  }
  if (startDateStr.slice(0, 4) === endDateStr.slice(0, 4)) {
    return `${MONTH_SHORT_FORMATTER.format(parseDateOnly(startDateStr))} - ${formatDate(endDateStr)}`;
  }
  return `${formatDate(startDateStr)} - ${formatDate(endDateStr)}`;
}

export function formatDateTime(isoDateTimeStr) {
  if (!isoDateTimeStr) {
    return '';
  }
  return DATE_TIME_FORMATTER.format(new Date(isoDateTimeStr));
}

export function formatDayCount(days) {
  return `${days} ${days === 1 ? 'day' : 'days'}`;
}
