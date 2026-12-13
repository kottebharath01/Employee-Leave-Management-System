import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { getPendingApprovals } from '../api/leavesApi';
import ApprovalDecisionModal from '../components/ApprovalDecisionModal';
import {
  EmptyState,
  ErrorState,
  LoadingState,
} from '../components/FeedbackStates';
import PaginationControls from '../components/PaginationControls';
import StatusBadge from '../components/StatusBadge';
import { getApiErrorMessage } from '../utils/apiError';
import {
  formatDateRange,
  formatDayCount,
  formatTimestampDate,
} from '../utils/dateFormat';

const PAGE_SIZE = 10;
const FORBIDDEN_DESCRIPTION = 'No team member currently reports to you.';
const NOT_FOUND_REFRESH_MESSAGE =
  'This leave request is no longer pending or is not assigned to you. The list has been refreshed.';
const APPROVED_SUCCESS_MESSAGE = 'Leave request approved.';
const REJECTED_SUCCESS_MESSAGE = 'Leave request rejected.';
const APPROVE_BUTTON_CLASS =
  'h-11 px-4 rounded-xl bg-primary hover:bg-primary-hover text-sm font-medium text-white cursor-pointer';
const REJECT_BUTTON_CLASS =
  'h-11 px-4 rounded-xl border border-red-300 bg-white text-sm font-medium text-red-700 hover:bg-red-50 cursor-pointer';
const BACK_BUTTON_CLASS =
  'inline-flex items-center justify-center h-11 px-4 rounded-xl border border-slate-300 bg-white text-sm font-medium text-slate-700 hover:bg-slate-50';

const BANNER_STYLES = {
  success: {
    role: 'status',
    className: 'bg-status-approved-bg text-status-approved-text',
  },
  info: {
    role: 'status',
    className: 'bg-primary-soft text-slate-700',
  },
  error: {
    role: 'alert',
    className: 'bg-red-50 border border-red-200 text-red-700',
  },
};

function formatEmployeeLabel(employee) {
  return `${employee.name} (${employee.employee_code})`;
}

function StatusBanner({ banner, onDismiss }) {
  if (!banner) {
    return null;
  }
  const style = BANNER_STYLES[banner.type] || BANNER_STYLES.error;

  return (
    <div
      role={style.role}
      className={`flex items-center justify-between gap-3 rounded-xl px-4 py-3 text-sm ${style.className}`}
    >
      <span>{banner.message}</span>
      <button
        type="button"
        onClick={onDismiss}
        className="inline-flex items-center px-2.5 py-1.5 rounded-lg text-xs font-medium underline hover:no-underline cursor-pointer shrink-0"
      >
        Dismiss
      </button>
    </div>
  );
}

function ApprovalsTable({ requests, onDecision }) {
  return (
    <div className="hidden lg:block bg-white rounded-card border border-slate-200 overflow-x-auto">
      <table className="w-full text-left border-collapse">
        <thead>
          <tr className="border-b border-slate-200 text-xs font-medium text-slate-500 uppercase tracking-wide">
            <th className="py-3.5 px-6">Employee</th>
            <th className="py-3.5 px-4">Type</th>
            <th className="py-3.5 px-4">Dates</th>
            <th className="py-3.5 px-4">Days</th>
            <th className="py-3.5 px-4">Reason</th>
            <th className="py-3.5 px-4">Submitted</th>
            <th className="py-3.5 px-4">Status</th>
            <th className="py-3.5 px-6 text-right">Actions</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-slate-100 text-sm">
          {requests.map((req) => (
            <tr key={req.id} className="hover:bg-slate-50/70 align-top">
              <td className="py-4 px-6 font-medium text-slate-900">
                <p className="break-words">
                  {formatEmployeeLabel(req.employee)}
                </p>
              </td>
              <td className="py-4 px-4 text-slate-700 whitespace-nowrap">
                {req.leave_type.name} Leave
              </td>
              <td className="py-4 px-4 text-slate-700 whitespace-nowrap">
                {formatDateRange(req.start_date, req.end_date)}
              </td>
              <td className="py-4 px-4 text-slate-700 whitespace-nowrap">
                {formatDayCount(req.total_days)}
              </td>
              <td className="py-4 px-4 text-slate-700 max-w-xs break-words">
                {req.reason}
              </td>
              <td className="py-4 px-4 text-slate-600 whitespace-nowrap">
                {formatTimestampDate(req.created_at)}
              </td>
              <td className="py-4 px-4 whitespace-nowrap">
                <StatusBadge status={req.status} />
              </td>
              <td className="py-4 px-6 whitespace-nowrap">
                <div className="flex items-center justify-end gap-2">
                  <button
                    type="button"
                    onClick={() => onDecision(req, 'approve')}
                    className={APPROVE_BUTTON_CLASS}
                  >
                    Approve
                  </button>
                  <button
                    type="button"
                    onClick={() => onDecision(req, 'reject')}
                    className={REJECT_BUTTON_CLASS}
                  >
                    Reject
                  </button>
                </div>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function ApprovalsCardList({ requests, onDecision }) {
  return (
    <div className="lg:hidden space-y-3">
      {requests.map((req) => (
        <div
          key={req.id}
          className="bg-white rounded-card border border-slate-200 p-4 space-y-3"
        >
          <div className="flex items-start justify-between gap-3">
            <div className="min-w-0">
              <p className="text-sm font-semibold text-slate-900 break-words">
                {formatEmployeeLabel(req.employee)}
              </p>
              <p className="text-xs text-slate-600 mt-0.5">
                {req.leave_type.name} Leave &middot;{' '}
                {formatDateRange(req.start_date, req.end_date)} &middot;{' '}
                {formatDayCount(req.total_days)}
              </p>
              <p className="text-xs text-slate-500 mt-0.5">
                Submitted {formatTimestampDate(req.created_at)}
              </p>
            </div>
            <StatusBadge status={req.status} />
          </div>

          <p className="text-sm text-slate-700 break-words">
            <span className="font-medium text-slate-900">Reason:</span>{' '}
            {req.reason}
          </p>

          <div className="flex items-center gap-2 pt-1">
            <button
              type="button"
              onClick={() => onDecision(req, 'approve')}
              className={`flex-1 ${APPROVE_BUTTON_CLASS}`}
            >
              Approve
            </button>
            <button
              type="button"
              onClick={() => onDecision(req, 'reject')}
              className={`flex-1 ${REJECT_BUTTON_CLASS}`}
            >
              Reject
            </button>
          </div>
        </div>
      ))}
    </div>
  );
}

export default function ApprovalsPage() {
  const [page, setPage] = useState(1);
  const [reloadTick, setReloadTick] = useState(0);
  const [banner, setBanner] = useState(null);
  const [decisionModal, setDecisionModal] = useState(null);
  const [state, setState] = useState({
    loading: true,
    forbidden: false,
    errorMessage: '',
    count: 0,
    next: null,
    previous: null,
    results: [],
  });

  useEffect(() => {
    let cancelled = false;

    async function loadPendingApprovals() {
      setState((prev) => ({
        ...prev,
        loading: true,
        forbidden: false,
        errorMessage: '',
      }));
      try {
        const data = await getPendingApprovals({ page });
        if (!cancelled) {
          if (data.results.length === 0 && page > 1 && data.count > 0) {
            // Keep loading true until the previous page fetch finishes cleanly.
            setPage((prev) => Math.max(1, prev - 1));
            return;
          }
          setState({
            loading: false,
            forbidden: false,
            errorMessage: '',
            count: data.count,
            next: data.next,
            previous: data.previous,
            results: data.results,
          });
        }
      } catch (error) {
        if (!cancelled) {
          const forbidden = error?.response?.status === 403;
          setState((prev) => ({
            ...prev,
            loading: false,
            forbidden,
            errorMessage: forbidden ? '' : getApiErrorMessage(error),
          }));
        }
      }
    }

    loadPendingApprovals();
    return () => {
      cancelled = true;
    };
  }, [page, reloadTick]);

  function openDecisionModal(request, type) {
    setBanner(null);
    setDecisionModal({ request, type });
  }

  function handleDecisionCompleted(decisionType) {
    setDecisionModal(null);
    setBanner({
      type: 'success',
      message:
        decisionType === 'approve'
          ? APPROVED_SUCCESS_MESSAGE
          : REJECTED_SUCCESS_MESSAGE,
    });
    setReloadTick((prev) => prev + 1);
  }

  function handleDecisionNotFound() {
    setDecisionModal(null);
    setBanner({
      type: 'info',
      message: NOT_FOUND_REFRESH_MESSAGE,
    });
    setReloadTick((prev) => prev + 1);
  }

  return (
    <section className="space-y-6">
      <div>
        <h1 className="text-2xl sm:text-3xl font-bold text-slate-900">
          Approvals
        </h1>
        <p className="mt-1 text-sm text-slate-600">
          Requests from your team waiting for a decision.
        </p>
      </div>

      <StatusBanner banner={banner} onDismiss={() => setBanner(null)} />

      {state.loading && <LoadingState message="Loading pending approvals..." />}

      {!state.loading && state.forbidden && (
        <EmptyState
          title="Approvals unavailable"
          description={FORBIDDEN_DESCRIPTION}
          action={
            <Link to="/" className={BACK_BUTTON_CLASS}>
              Back to dashboard
            </Link>
          }
        />
      )}

      {!state.loading && !state.forbidden && state.errorMessage && (
        <ErrorState
          message={state.errorMessage}
          onRetry={() => setReloadTick((prev) => prev + 1)}
        />
      )}

      {!state.loading &&
        !state.forbidden &&
        !state.errorMessage &&
        state.results.length === 0 && (
          <EmptyState
            title="No pending approvals"
            description="There are no leave requests waiting for your decision right now."
          />
        )}

      {!state.loading &&
        !state.forbidden &&
        !state.errorMessage &&
        state.results.length > 0 && (
          <>
            <ApprovalsTable
              requests={state.results}
              onDecision={openDecisionModal}
            />
            <ApprovalsCardList
              requests={state.results}
              onDecision={openDecisionModal}
            />
            <PaginationControls
              count={state.count}
              page={page}
              pageSize={PAGE_SIZE}
              hasNext={Boolean(state.next)}
              hasPrevious={Boolean(state.previous)}
              onPageChange={setPage}
              disabled={state.loading}
            />
          </>
        )}

      {decisionModal && (
        <ApprovalDecisionModal
          leaveRequest={decisionModal.request}
          employeeLabel={formatEmployeeLabel(decisionModal.request.employee)}
          decisionType={decisionModal.type}
          onClose={() => setDecisionModal(null)}
          onCompleted={handleDecisionCompleted}
          onNotFound={handleDecisionNotFound}
        />
      )}
    </section>
  );
}
