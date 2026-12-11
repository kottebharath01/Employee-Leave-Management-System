import { useEffect, useRef, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import {
  createLeaveRequest,
  getLeaveTypes,
  previewLeaveRequest,
} from '../api/leavesApi';
import {
  EmptyState,
  ErrorState,
  LoadingState,
} from '../components/FeedbackStates';
import { getApiErrorMessage, getApiFieldErrors } from '../utils/apiError';
import { formatDayCount, getTodayKolkata } from '../utils/dateFormat';

const ISO_DATE_PATTERN = /^\d{4}-\d{2}-\d{2}$/;
const MAX_REASON_LENGTH = 1000;
const PREVIEW_DEBOUNCE_MS = 250;
const INITIAL_PREVIEW_STATE = {
  loading: false,
  data: null,
  errorMessage: '',
};
const SAVE_ERROR_RETRY_MESSAGE =
  'We could not save your request. Your entries are still here. Try again, and if it keeps failing, check My Leaves first.';
const SUCCESS_REDIRECT_MESSAGE = 'Leave request submitted.';
const INPUT_BASE_CLASS =
  'w-full h-11 px-3.5 rounded-xl border border-slate-300 bg-white text-sm text-slate-900 focus:outline-none focus:ring-2 focus:ring-primary/30 focus:border-primary';
const SECONDARY_BUTTON_CLASS =
  'inline-flex items-center justify-center h-11 px-4 rounded-xl border border-slate-300 bg-white text-sm font-medium text-slate-700 hover:bg-slate-50 cursor-pointer';

function canRequestPreview(leaveTypeId, startDate, endDate, todayKolkata) {
  return Boolean(
    leaveTypeId &&
    ISO_DATE_PATTERN.test(startDate) &&
    ISO_DATE_PATTERN.test(endDate) &&
    startDate >= todayKolkata &&
    endDate >= startDate
  );
}

function getDateRangeErrors(startDate, endDate, todayKolkata) {
  const errors = {};
  if (ISO_DATE_PATTERN.test(startDate) && startDate < todayKolkata) {
    errors.start_date = 'Start date cannot be in the past.';
  }
  if (
    ISO_DATE_PATTERN.test(startDate) &&
    ISO_DATE_PATTERN.test(endDate) &&
    endDate < startDate
  ) {
    errors.end_date = 'End date cannot be before start date.';
  }
  return errors;
}

function validateFormOnSubmit(
  { leaveTypeId, startDate, endDate, reason },
  todayKolkata
) {
  const errors = getDateRangeErrors(startDate, endDate, todayKolkata);
  if (!leaveTypeId) {
    errors.leave_type = 'Please select a leave type.';
  }
  if (!ISO_DATE_PATTERN.test(startDate)) {
    errors.start_date = 'Start date is required.';
  }
  if (!ISO_DATE_PATTERN.test(endDate)) {
    errors.end_date = 'End date is required.';
  }
  const trimmedReason = reason.trim();
  if (!trimmedReason) {
    errors.reason = 'Reason is required.';
  } else if (trimmedReason.length > MAX_REASON_LENGTH) {
    errors.reason = `Reason must be ${MAX_REASON_LENGTH} characters or fewer.`;
  }
  return errors;
}

function formatSummaryBalance(value, selectedLeaveType) {
  if (selectedLeaveType && !selectedLeaveType.requires_balance) {
    return 'No limit';
  }
  if (value === null || value === undefined) {
    return '—';
  }
  return formatDayCount(value);
}

function LeaveSummaryCard({ previewState, selectedLeaveType }) {
  const { loading, data, errorMessage } = previewState;
  const workingDaysText = data ? formatDayCount(data.working_days) : '—';
  const balanceNowText = data
    ? formatSummaryBalance(data.balance_now, selectedLeaveType)
    : '—';
  const balanceAfterText = data
    ? formatSummaryBalance(data.balance_after, selectedLeaveType)
    : '—';
  const approverText = data?.approver ?? '—';

  return (
    <aside className="lg:col-span-1 bg-white rounded-card border border-slate-200 p-6 h-fit space-y-5">
      <h2 className="text-lg font-semibold text-slate-900">Summary</h2>

      <dl className="space-y-3 text-sm">
        <div className="flex items-center justify-between gap-4">
          <dt className="text-slate-600">Working days</dt>
          <dd className="font-semibold text-slate-900">{workingDaysText}</dd>
        </div>
        <div className="flex items-center justify-between gap-4">
          <dt className="text-slate-600">Balance now</dt>
          <dd className="font-semibold text-slate-900">{balanceNowText}</dd>
        </div>
        <div className="flex items-center justify-between gap-4">
          <dt className="text-slate-600">Balance after</dt>
          <dd className="font-semibold text-slate-900">{balanceAfterText}</dd>
        </div>
      </dl>

      <div className="border-t border-slate-200 pt-4">
        <p className="text-xs font-medium text-slate-500">Approver</p>
        <p className="mt-1 text-sm font-semibold text-slate-900 break-words">
          {approverText}
        </p>
      </div>

      {loading && (
        <p className="text-xs text-slate-500" role="status">
          Calculating summary...
        </p>
      )}

      {!loading && errorMessage && (
        <div
          role="status"
          className="rounded-xl border border-red-200 bg-red-50 px-3.5 py-2.5 text-xs text-red-700"
        >
          {errorMessage}
        </div>
      )}

      {!loading && data && !data.valid && data.message && (
        <div
          role="status"
          className="rounded-xl bg-status-pending-bg px-3.5 py-2.5 text-xs text-status-pending-text"
        >
          {data.message}
        </div>
      )}

      <div className="rounded-xl bg-primary-soft px-3.5 py-3 text-xs text-slate-700 leading-relaxed">
        Weekends and public holidays are not counted.
      </div>
    </aside>
  );
}

export default function ApplyLeavePage() {
  const navigate = useNavigate();
  const [leaveTypes, setLeaveTypes] = useState([]);
  const [loadingTypes, setLoadingTypes] = useState(true);
  const [typesError, setTypesError] = useState('');
  const [typesReloadTick, setTypesReloadTick] = useState(0);

  const [leaveTypeId, setLeaveTypeId] = useState('');
  const [startDate, setStartDate] = useState('');
  const [endDate, setEndDate] = useState('');
  const [reason, setReason] = useState('');

  const [fieldErrors, setFieldErrors] = useState({});
  const [submitError, setSubmitError] = useState('');
  const [submitting, setSubmitting] = useState(false);

  const [previewState, setPreviewState] = useState(INITIAL_PREVIEW_STATE);

  // Guard synchronous same-tick double clicks before React commits disabled state.
  const submittingRef = useRef(false);
  const previewRequestIdRef = useRef(0);

  useEffect(() => {
    let cancelled = false;

    async function loadTypes() {
      setLoadingTypes(true);
      setTypesError('');
      try {
        const types = await getLeaveTypes();
        if (!cancelled) {
          setLeaveTypes(types);
          setLoadingTypes(false);
          if (types.length > 0) {
            setLeaveTypeId((prev) => prev || String(types[0].id));
          }
        }
      } catch (error) {
        if (!cancelled) {
          setLoadingTypes(false);
          setTypesError(getApiErrorMessage(error));
        }
      }
    }

    loadTypes();
    return () => {
      cancelled = true;
    };
  }, [typesReloadTick]);

  const todayKolkata = getTodayKolkata();
  const canPreview = canRequestPreview(
    leaveTypeId,
    startDate,
    endDate,
    todayKolkata
  );

  useEffect(() => {
    const requestId = previewRequestIdRef.current + 1;
    previewRequestIdRef.current = requestId;

    if (!canPreview) {
      return () => {
        previewRequestIdRef.current += 1;
      };
    }

    let cancelled = false;

    const timerId = window.setTimeout(async () => {
      try {
        const data = await previewLeaveRequest({
          leave_type: Number(leaveTypeId),
          start_date: startDate,
          end_date: endDate,
        });
        if (!cancelled && previewRequestIdRef.current === requestId) {
          setPreviewState({ loading: false, data, errorMessage: '' });
        }
      } catch (error) {
        if (!cancelled && previewRequestIdRef.current === requestId) {
          setPreviewState({
            loading: false,
            data: null,
            errorMessage: getApiErrorMessage(error),
          });
        }
      }
    }, PREVIEW_DEBOUNCE_MS);

    return () => {
      cancelled = true;
      window.clearTimeout(timerId);
      previewRequestIdRef.current += 1;
    };
  }, [canPreview, leaveTypeId, startDate, endDate]);

  const displayedPreviewState = canPreview
    ? previewState
    : INITIAL_PREVIEW_STATE;

  const selectedLeaveType =
    leaveTypes.find((item) => String(item.id) === leaveTypeId) || null;

  function syncPreviewForInputs(
    nextTypeId,
    nextStart,
    nextEnd,
    referenceToday
  ) {
    if (canRequestPreview(nextTypeId, nextStart, nextEnd, referenceToday)) {
      setPreviewState((prev) => ({
        ...prev,
        loading: true,
        errorMessage: '',
      }));
    } else {
      setPreviewState(INITIAL_PREVIEW_STATE);
    }
  }

  function handleLeaveTypeChange(nextTypeId) {
    setLeaveTypeId(nextTypeId);
    setSubmitError('');
    setFieldErrors((prev) => ({ ...prev, leave_type: '' }));
    syncPreviewForInputs(nextTypeId, startDate, endDate, getTodayKolkata());
  }

  function handleDateChange(field, nextValue) {
    const nextStart = field === 'start_date' ? nextValue : startDate;
    const nextEnd = field === 'end_date' ? nextValue : endDate;
    const referenceToday = getTodayKolkata();
    if (field === 'start_date') {
      setStartDate(nextValue);
    } else {
      setEndDate(nextValue);
    }
    setSubmitError('');
    const rangeErrors = getDateRangeErrors(nextStart, nextEnd, referenceToday);
    setFieldErrors((prev) => ({
      ...prev,
      start_date: rangeErrors.start_date || '',
      end_date: rangeErrors.end_date || '',
    }));
    syncPreviewForInputs(leaveTypeId, nextStart, nextEnd, referenceToday);
  }

  async function handleSubmit(event) {
    event.preventDefault();
    if (submittingRef.current) {
      return;
    }

    const clientErrors = validateFormOnSubmit(
      { leaveTypeId, startDate, endDate, reason },
      getTodayKolkata()
    );
    if (Object.keys(clientErrors).length > 0) {
      setFieldErrors(clientErrors);
      setSubmitError('');
      return;
    }

    submittingRef.current = true;
    setSubmitting(true);
    setSubmitError('');
    setFieldErrors({});

    try {
      await createLeaveRequest({
        leave_type: Number(leaveTypeId),
        start_date: startDate,
        end_date: endDate,
        reason: reason.trim(),
      });
      navigate('/leaves', {
        state: { createdMessage: SUCCESS_REDIRECT_MESSAGE },
      });
    } catch (error) {
      const status = error?.response?.status;
      if (!error?.response || status >= 500) {
        setSubmitError(SAVE_ERROR_RETRY_MESSAGE);
      } else {
        const apiFieldErrors = getApiFieldErrors(error);
        const { non_field_errors: nonFieldError, ...restFieldErrors } =
          apiFieldErrors;
        setFieldErrors(restFieldErrors);
        if (nonFieldError) {
          setSubmitError(nonFieldError);
        } else if (Object.keys(restFieldErrors).length === 0) {
          setSubmitError(getApiErrorMessage(error));
        }
      }
      // Reset the lock only on failure; on success, keep it locked until unmount.
      submittingRef.current = false;
      setSubmitting(false);
    }
  }

  return (
    <section className="space-y-6">
      <div>
        <h1 className="text-2xl sm:text-3xl font-bold text-slate-900">
          Apply for leave
        </h1>
        <p className="mt-1 text-sm text-slate-600">
          Your request goes to your manager for approval.
        </p>
      </div>

      {loadingTypes && <LoadingState message="Loading leave types..." />}

      {!loadingTypes && typesError && (
        <ErrorState
          message={typesError}
          onRetry={() => setTypesReloadTick((prev) => prev + 1)}
        />
      )}

      {!loadingTypes && !typesError && leaveTypes.length === 0 && (
        <EmptyState
          title="No leave types available"
          description="Ask your administrator to configure leave types before applying."
          action={
            <Link to="/" className={SECONDARY_BUTTON_CLASS}>
              Back to dashboard
            </Link>
          }
        />
      )}

      {!loadingTypes && !typesError && leaveTypes.length > 0 && (
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
          <form
            onSubmit={handleSubmit}
            noValidate
            className="lg:col-span-2 bg-white rounded-card border border-slate-200 p-6 space-y-5"
          >
            {submitError && (
              <div
                role="alert"
                className="rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700"
              >
                {submitError}
              </div>
            )}

            <div>
              <label
                htmlFor="leave-type"
                className="block text-sm font-medium text-slate-700 mb-1.5"
              >
                Leave type
              </label>
              <select
                id="leave-type"
                value={leaveTypeId}
                onChange={(event) => handleLeaveTypeChange(event.target.value)}
                className={INPUT_BASE_CLASS}
              >
                {leaveTypes.map((item) => (
                  <option key={item.id} value={String(item.id)}>
                    {item.name} Leave
                  </option>
                ))}
              </select>
              {fieldErrors.leave_type && (
                <p className="mt-1 text-xs text-red-600">
                  {fieldErrors.leave_type}
                </p>
              )}
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
              <div>
                <label
                  htmlFor="start-date"
                  className="block text-sm font-medium text-slate-700 mb-1.5"
                >
                  From
                </label>
                <input
                  id="start-date"
                  type="date"
                  min={todayKolkata}
                  value={startDate}
                  onChange={(event) =>
                    handleDateChange('start_date', event.target.value)
                  }
                  className={INPUT_BASE_CLASS}
                />
                {fieldErrors.start_date && (
                  <p className="mt-1 text-xs text-red-600">
                    {fieldErrors.start_date}
                  </p>
                )}
              </div>

              <div>
                <label
                  htmlFor="end-date"
                  className="block text-sm font-medium text-slate-700 mb-1.5"
                >
                  To
                </label>
                <input
                  id="end-date"
                  type="date"
                  min={startDate || todayKolkata}
                  value={endDate}
                  onChange={(event) =>
                    handleDateChange('end_date', event.target.value)
                  }
                  className={INPUT_BASE_CLASS}
                />
                {fieldErrors.end_date && (
                  <p className="mt-1 text-xs text-red-600">
                    {fieldErrors.end_date}
                  </p>
                )}
              </div>
            </div>

            <div>
              <div className="flex items-center justify-between gap-2 mb-1.5">
                <label
                  htmlFor="leave-reason"
                  className="block text-sm font-medium text-slate-700"
                >
                  Reason
                </label>
                <span className="text-xs text-slate-500">
                  {reason.trim().length}/{MAX_REASON_LENGTH}
                </span>
              </div>
              <textarea
                id="leave-reason"
                rows={4}
                value={reason}
                placeholder="Briefly describe why you need leave"
                onChange={(event) => {
                  setReason(event.target.value);
                  setSubmitError('');
                  setFieldErrors((prev) => ({ ...prev, reason: '' }));
                }}
                className="w-full px-3.5 py-2.5 rounded-xl border border-slate-300 bg-white text-sm text-slate-900 placeholder:text-slate-400 focus:outline-none focus:ring-2 focus:ring-primary/30 focus:border-primary resize-y"
              />
              {fieldErrors.reason && (
                <p className="mt-1 text-xs text-red-600">
                  {fieldErrors.reason}
                </p>
              )}
            </div>

            <div className="flex flex-col-reverse sm:flex-row sm:justify-end gap-3 pt-1">
              <button
                type="button"
                disabled={submitting}
                onClick={() => navigate('/')}
                className={`${SECONDARY_BUTTON_CLASS} disabled:opacity-50 disabled:cursor-not-allowed`}
              >
                Cancel
              </button>
              <button
                type="submit"
                disabled={submitting}
                className="inline-flex items-center justify-center h-11 px-5 rounded-xl bg-primary hover:bg-primary-hover text-sm font-medium text-white cursor-pointer disabled:opacity-50 disabled:cursor-not-allowed"
              >
                {submitting ? 'Submitting...' : 'Submit request'}
              </button>
            </div>
          </form>

          <LeaveSummaryCard
            previewState={displayedPreviewState}
            selectedLeaveType={selectedLeaveType}
          />
        </div>
      )}
    </section>
  );
}
