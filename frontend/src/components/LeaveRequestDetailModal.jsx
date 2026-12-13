import { useEffect, useRef, useState } from 'react';
import { getLeaveRequestDetail } from '../api/leavesApi';
import { getApiErrorMessage } from '../utils/apiError';
import {
  formatDateRange,
  formatDateTime,
  formatDayCount,
} from '../utils/dateFormat';
import { ErrorState, LoadingState } from './FeedbackStates';
import { CloseIcon } from './Icons';
import StatusBadge from './StatusBadge';

const FOCUSABLE_SELECTOR =
  'a[href], button:not([disabled]), textarea:not([disabled]), input:not([disabled]), select:not([disabled]), [tabindex]:not([tabindex="-1"])';

export default function LeaveRequestDetailModal({ requestId, onClose }) {
  const [detail, setDetail] = useState(null);
  const [loading, setLoading] = useState(true);
  const [errorMessage, setErrorMessage] = useState('');
  const [reloadTick, setReloadTick] = useState(0);
  const dialogRef = useRef(null);
  const closeButtonRef = useRef(null);
  const onCloseRef = useRef(onClose);

  useEffect(() => {
    onCloseRef.current = onClose;
  }, [onClose]);

  useEffect(() => {
    // Capture trigger focus and lock scroll on mount only so parent re-renders never reset them.
    const previousFocus = document.activeElement;
    const previousOverflow = document.body.style.overflow;
    document.body.style.overflow = 'hidden';
    closeButtonRef.current?.focus();

    function handleKeyDown(event) {
      if (event.key === 'Escape') {
        event.preventDefault();
        onCloseRef.current();
        return;
      }
      if (event.key !== 'Tab' || !dialogRef.current) {
        return;
      }
      const focusable = Array.from(
        dialogRef.current.querySelectorAll(FOCUSABLE_SELECTOR)
      );
      if (focusable.length === 0) {
        return;
      }
      const first = focusable[0];
      const last = focusable[focusable.length - 1];
      if (event.shiftKey && document.activeElement === first) {
        event.preventDefault();
        last.focus();
      } else if (!event.shiftKey && document.activeElement === last) {
        event.preventDefault();
        first.focus();
      }
    }

    document.addEventListener('keydown', handleKeyDown);
    return () => {
      document.removeEventListener('keydown', handleKeyDown);
      document.body.style.overflow = previousOverflow;
      if (previousFocus && typeof previousFocus.focus === 'function') {
        previousFocus.focus();
      }
    };
  }, []);

  useEffect(() => {
    let cancelled = false;

    async function loadDetail() {
      setLoading(true);
      setErrorMessage('');
      try {
        const data = await getLeaveRequestDetail(requestId);
        if (!cancelled) {
          setDetail(data);
        }
      } catch (error) {
        if (!cancelled) {
          setErrorMessage(getApiErrorMessage(error));
        }
      } finally {
        if (!cancelled) {
          setLoading(false);
        }
      }
    }

    loadDetail();
    return () => {
      cancelled = true;
    };
  }, [requestId, reloadTick]);

  return (
    <div
      className="fixed inset-0 z-40 bg-slate-900/50 flex items-center justify-center p-4"
      onClick={(event) => {
        if (event.target === event.currentTarget) {
          onClose();
        }
      }}
    >
      <div
        ref={dialogRef}
        role="dialog"
        aria-modal="true"
        aria-labelledby="leave-detail-title"
        className="w-full max-w-lg bg-white rounded-card border border-slate-200 shadow-xl max-h-[90vh] overflow-y-auto p-6 space-y-5"
      >
        <div className="flex items-start justify-between gap-4">
          <div>
            <h2
              id="leave-detail-title"
              className="text-lg font-semibold text-slate-900"
            >
              Leave request details
            </h2>
            {detail && (
              <p className="mt-0.5 text-xs text-slate-500">
                Submitted {formatDateTime(detail.created_at)}
              </p>
            )}
          </div>
          <button
            ref={closeButtonRef}
            type="button"
            onClick={onClose}
            aria-label="Close modal"
            className="w-11 h-11 flex items-center justify-center rounded-xl text-slate-500 hover:bg-slate-100 hover:text-slate-700 cursor-pointer shrink-0"
          >
            <CloseIcon className="w-5 h-5" />
          </button>
        </div>

        {loading && <LoadingState message="Loading request details..." />}

        {!loading && errorMessage && (
          <ErrorState
            message={errorMessage}
            onRetry={() => setReloadTick((prev) => prev + 1)}
          />
        )}

        {!loading && !errorMessage && detail && (
          <div className="space-y-5 text-sm">
            <div className="flex flex-wrap items-center justify-between gap-2 pb-4 border-b border-slate-200">
              <div>
                <p className="font-semibold text-slate-900 text-base">
                  {detail.leave_type.name} Leave
                </p>
                <p className="text-slate-600 mt-0.5">
                  {formatDateRange(detail.start_date, detail.end_date)} &middot;{' '}
                  {formatDayCount(detail.total_days)}
                </p>
              </div>
              <StatusBadge status={detail.status} />
            </div>

            <div>
              <p className="text-xs font-medium uppercase tracking-wide text-slate-500">
                Reason
              </p>
              <p className="mt-1 text-slate-800 whitespace-pre-wrap break-words">
                {detail.reason}
              </p>
            </div>

            <div>
              <p className="text-xs font-medium uppercase tracking-wide text-slate-500 mb-2">
                History
              </p>
              {detail.approval_history.length === 0 ? (
                <p className="text-slate-500">No actions recorded yet.</p>
              ) : (
                <ul className="space-y-2.5">
                  {detail.approval_history.map((entry) => (
                    <li
                      key={entry.id}
                      className="rounded-xl border border-slate-200 bg-page p-3 space-y-1"
                    >
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <span className="font-medium text-slate-900">
                          {entry.action} by {entry.approver.name}
                        </span>
                        <span className="text-xs text-slate-500">
                          {formatDateTime(entry.created_at)}
                        </span>
                      </div>
                      {entry.comment && (
                        <p className="text-slate-600 whitespace-pre-wrap break-words">
                          {entry.comment}
                        </p>
                      )}
                    </li>
                  ))}
                </ul>
              )}
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
