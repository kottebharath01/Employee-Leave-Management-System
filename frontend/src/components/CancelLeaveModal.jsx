import { useEffect, useRef, useState } from 'react';
import { cancelLeaveRequest } from '../api/leavesApi';
import { getApiErrorMessage } from '../utils/apiError';
import { formatDateRange, formatDayCount } from '../utils/dateFormat';
import { CloseIcon } from './Icons';

const FOCUSABLE_SELECTOR =
  'a[href], button:not([disabled]), textarea:not([disabled]), input:not([disabled]), select:not([disabled]), [tabindex]:not([tabindex="-1"])';

export default function CancelLeaveModal({
  leaveRequest,
  onClose,
  onCancelled,
}) {
  const [comment, setComment] = useState('');
  const [submitting, setSubmitting] = useState(false);
  const [errorMessage, setErrorMessage] = useState('');
  const dialogRef = useRef(null);
  const inputRef = useRef(null);
  const onCloseRef = useRef(onClose);
  const submittingRef = useRef(false);

  useEffect(() => {
    onCloseRef.current = onClose;
  }, [onClose]);

  useEffect(() => {
    // Capture trigger focus and lock scroll on mount only so re-renders never reset them.
    const previousFocus = document.activeElement;
    const previousOverflow = document.body.style.overflow;
    document.body.style.overflow = 'hidden';
    inputRef.current?.focus();

    function handleKeyDown(event) {
      if (event.key === 'Escape') {
        if (!submittingRef.current) {
          event.preventDefault();
          onCloseRef.current();
        }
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

  async function handleConfirm(event) {
    event.preventDefault();
    if (submittingRef.current) {
      return;
    }

    submittingRef.current = true;
    setSubmitting(true);
    setErrorMessage('');
    try {
      await cancelLeaveRequest(leaveRequest.id, comment.trim());
      onCancelled();
    } catch (error) {
      setErrorMessage(getApiErrorMessage(error));
      submittingRef.current = false;
      setSubmitting(false);
    }
  }

  return (
    <div
      className="fixed inset-0 z-40 bg-slate-900/50 flex items-center justify-center p-4"
      onClick={(event) => {
        if (event.target === event.currentTarget && !submitting) {
          onClose();
        }
      }}
    >
      <div
        ref={dialogRef}
        role="dialog"
        aria-modal="true"
        aria-labelledby="cancel-leave-title"
        className="w-full max-w-md bg-white rounded-card border border-slate-200 shadow-xl p-6 space-y-4"
      >
        <div className="flex items-start justify-between gap-3">
          <div>
            <h2
              id="cancel-leave-title"
              className="text-lg font-semibold text-slate-900"
            >
              Cancel leave request
            </h2>
            <p className="mt-1 text-sm text-slate-600">
              {leaveRequest.leave_type.name} &middot;{' '}
              {formatDateRange(leaveRequest.start_date, leaveRequest.end_date)}{' '}
              &middot; {formatDayCount(leaveRequest.total_days)}
            </p>
          </div>
          <button
            type="button"
            disabled={submitting}
            onClick={onClose}
            aria-label="Close modal"
            className="w-11 h-11 flex items-center justify-center rounded-xl text-slate-500 hover:bg-slate-100 hover:text-slate-700 disabled:opacity-50 cursor-pointer shrink-0"
          >
            <CloseIcon className="w-5 h-5" />
          </button>
        </div>

        <form onSubmit={handleConfirm} className="space-y-4">
          {errorMessage && (
            <div
              role="alert"
              className="rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700"
            >
              {errorMessage}
            </div>
          )}

          <div>
            <label
              htmlFor="cancel-comment"
              className="block text-sm font-medium text-slate-800 mb-1.5"
            >
              Cancellation note (optional)
            </label>
            <input
              ref={inputRef}
              id="cancel-comment"
              type="text"
              maxLength={500}
              value={comment}
              disabled={submitting}
              onChange={(event) => setComment(event.target.value)}
              placeholder="Briefly note why you are cancelling"
              className="w-full h-11 px-3.5 rounded-xl border border-slate-300 text-sm text-slate-900 placeholder:text-slate-400 focus:outline-none focus:ring-2 focus:ring-primary/30 focus:border-primary disabled:bg-slate-50"
            />
          </div>

          <div className="flex flex-wrap justify-end gap-2.5 pt-1">
            <button
              type="button"
              disabled={submitting}
              onClick={onClose}
              className="h-11 px-4 rounded-xl border border-slate-300 bg-white text-sm font-medium text-slate-700 hover:bg-slate-50 disabled:opacity-50 cursor-pointer"
            >
              Keep request
            </button>
            <button
              type="submit"
              disabled={submitting}
              className="h-11 px-4 rounded-xl bg-red-600 hover:bg-red-700 text-white text-sm font-semibold transition-colors disabled:opacity-60 cursor-pointer"
            >
              {submitting ? 'Cancelling...' : 'Confirm cancel'}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
