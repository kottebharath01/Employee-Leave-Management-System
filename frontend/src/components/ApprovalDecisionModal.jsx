import { useEffect, useRef, useState } from 'react';
import { approveLeaveRequest, rejectLeaveRequest } from '../api/leavesApi';
import { getApiErrorMessage, getApiFieldErrors } from '../utils/apiError';
import { formatDateRange, formatDayCount } from '../utils/dateFormat';
import { CloseIcon } from './Icons';

const MAX_COMMENT_LENGTH = 500;
const FOCUSABLE_SELECTOR =
  'a[href], button:not([disabled]), textarea:not([disabled]), input:not([disabled]), select:not([disabled]), [tabindex]:not([tabindex="-1"])';

const DECISION_CONFIG = {
  approve: {
    title: 'Approve leave request',
    label: 'Comment (optional)',
    placeholder: 'Add an optional note for the employee',
    confirmLabel: 'Confirm approve',
    submittingLabel: 'Approving...',
    confirmClass: 'bg-primary hover:bg-primary-hover text-white',
    requiresComment: false,
    action: approveLeaveRequest,
  },
  reject: {
    title: 'Reject leave request',
    label: 'Rejection reason (required)',
    placeholder: 'Explain why this request is rejected',
    confirmLabel: 'Confirm reject',
    submittingLabel: 'Rejecting...',
    confirmClass: 'bg-red-600 hover:bg-red-700 text-white',
    requiresComment: true,
    action: rejectLeaveRequest,
  },
};

function trapFocusKeyDown(event, dialogNode) {
  if (event.key !== 'Tab' || !dialogNode) {
    return;
  }
  const focusable = Array.from(dialogNode.querySelectorAll(FOCUSABLE_SELECTOR));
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

function validateComment(trimmedComment, requiresComment) {
  if (requiresComment && !trimmedComment) {
    return 'Please enter a reason for rejecting this request.';
  }
  if (trimmedComment.length > MAX_COMMENT_LENGTH) {
    return `Comment must be ${MAX_COMMENT_LENGTH} characters or fewer.`;
  }
  return '';
}

export default function ApprovalDecisionModal({
  leaveRequest,
  employeeLabel,
  decisionType,
  onClose,
  onCompleted,
  onNotFound,
}) {
  const config = DECISION_CONFIG[decisionType];
  const [comment, setComment] = useState('');
  const [submitting, setSubmitting] = useState(false);
  const [fieldError, setFieldError] = useState('');
  const [errorMessage, setErrorMessage] = useState('');

  const dialogRef = useRef(null);
  const inputRef = useRef(null);
  const onCloseRef = useRef(onClose);
  const submittingRef = useRef(false);

  // Sync onClose before the mount effect so Escape always calls the latest handler.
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
      trapFocusKeyDown(event, dialogRef.current);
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

    const trimmedComment = comment.trim();
    const clientError = validateComment(trimmedComment, config.requiresComment);
    if (clientError) {
      setFieldError(clientError);
      setErrorMessage('');
      return;
    }

    submittingRef.current = true;
    setSubmitting(true);
    setFieldError('');
    setErrorMessage('');

    try {
      await config.action(leaveRequest.id, trimmedComment);
      onCompleted(decisionType);
    } catch (error) {
      if (error?.response?.status === 404) {
        onNotFound();
        return;
      }
      const apiFields = getApiFieldErrors(error);
      if (apiFields.comment) {
        setFieldError(apiFields.comment);
      } else {
        setErrorMessage(getApiErrorMessage(error));
      }
      // Reset the lock only on non-404 errors; on success or 404 the modal closes.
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
        aria-labelledby="decision-modal-title"
        className="w-full max-w-md bg-white rounded-card border border-slate-200 shadow-xl p-6 space-y-4"
      >
        <div className="flex items-start justify-between gap-3">
          <div>
            <h2
              id="decision-modal-title"
              className="text-lg font-semibold text-slate-900"
            >
              {config.title}
            </h2>
            <p className="mt-1 text-sm text-slate-600">{employeeLabel}</p>
            <p className="text-xs text-slate-500 mt-0.5">
              {leaveRequest.leave_type.name} Leave &middot;{' '}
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

        <form onSubmit={handleConfirm} noValidate className="space-y-4">
          {errorMessage && (
            <div
              role="alert"
              className="rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700"
            >
              {errorMessage}
            </div>
          )}

          <div>
            <div className="flex items-center justify-between gap-2 mb-1.5">
              <label
                htmlFor="decision-comment"
                className="block text-sm font-medium text-slate-800"
              >
                {config.label}
              </label>
              <span className="text-xs text-slate-500">
                {comment.trim().length}/{MAX_COMMENT_LENGTH}
              </span>
            </div>
            <textarea
              ref={inputRef}
              id="decision-comment"
              rows={3}
              value={comment}
              disabled={submitting}
              placeholder={config.placeholder}
              onChange={(event) => {
                setComment(event.target.value);
                setFieldError('');
                setErrorMessage('');
              }}
              className="w-full px-3.5 py-2.5 rounded-xl border border-slate-300 text-sm text-slate-900 placeholder:text-slate-400 focus:outline-none focus:ring-2 focus:ring-primary/30 focus:border-primary disabled:bg-slate-50 resize-y"
            />
            {fieldError && (
              <p className="mt-1 text-xs text-red-600">{fieldError}</p>
            )}
          </div>

          <div className="flex flex-wrap justify-end gap-2.5 pt-1">
            <button
              type="button"
              disabled={submitting}
              onClick={onClose}
              className="h-11 px-4 rounded-xl border border-slate-300 bg-white text-sm font-medium text-slate-700 hover:bg-slate-50 disabled:opacity-50 cursor-pointer"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={submitting}
              className={`h-11 px-4 rounded-xl text-sm font-semibold transition-colors disabled:opacity-60 cursor-pointer ${config.confirmClass}`}
            >
              {submitting ? config.submittingLabel : config.confirmLabel}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
