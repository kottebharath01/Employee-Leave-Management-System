import { useEffect, useState } from 'react';
import { Link, useLocation, useNavigate } from 'react-router-dom';
import { getLeaveRequests } from '../api/leavesApi';
import CancelLeaveModal from '../components/CancelLeaveModal';
import {
  EmptyState,
  ErrorState,
  LoadingState,
} from '../components/FeedbackStates';
import LeaveRequestDetailModal from '../components/LeaveRequestDetailModal';
import PaginationControls from '../components/PaginationControls';
import StatusBadge from '../components/StatusBadge';
import { getApiErrorMessage } from '../utils/apiError';
import {
  formatDateRange,
  formatDayCount,
  isBeforeStartDate,
} from '../utils/dateFormat';

const STATUS_FILTERS = [
  { value: '', label: 'All statuses' },
  { value: 'Pending', label: 'Pending' },
  { value: 'Approved', label: 'Approved' },
  { value: 'Rejected', label: 'Rejected' },
  { value: 'Cancelled', label: 'Cancelled' },
];

const PAGE_SIZE = 10;

function canCancelRequest(leaveRequest) {
  if (leaveRequest.status === 'Pending') {
    return true;
  }
  return (
    leaveRequest.status === 'Approved' &&
    isBeforeStartDate(leaveRequest.start_date)
  );
}

export default function MyLeavesPage() {
  const location = useLocation();
  const navigate = useNavigate();
  const [successMessage, setSuccessMessage] = useState(
    () => location.state?.createdMessage || ''
  );
  const [statusFilter, setStatusFilter] = useState('');
  const [page, setPage] = useState(1);
  const [reloadTick, setReloadTick] = useState(0);
  const [state, setState] = useState({
    loading: true,
    errorMessage: '',
    count: 0,
    next: null,
    previous: null,
    results: [],
  });
  const [detailRequestId, setDetailRequestId] = useState(null);
  const [cancelTarget, setCancelTarget] = useState(null);

  useEffect(() => {
    if (!location.state?.createdMessage) {
      return;
    }
    // Initial useState already copied createdMessage into state before clearing router state.
    navigate(location.pathname, { replace: true, state: null });
  }, [location.pathname, location.state, navigate]);

  useEffect(() => {
    let cancelled = false;

    async function loadRequests() {
      setState((prev) => ({ ...prev, loading: true, errorMessage: '' }));
      try {
        const data = await getLeaveRequests({
          status: statusFilter || undefined,
          page,
        });
        if (!cancelled) {
          if (data.results.length === 0 && page > 1 && data.count > 0) {
            // Keep loading true until the next page fetch completes so an empty page never flashes.
            setPage((prev) => Math.max(1, prev - 1));
            return;
          }
          setState({
            loading: false,
            errorMessage: '',
            count: data.count,
            next: data.next,
            previous: data.previous,
            results: data.results,
          });
        }
      } catch (error) {
        if (!cancelled) {
          setState((prev) => ({
            ...prev,
            loading: false,
            errorMessage: getApiErrorMessage(error),
          }));
        }
      }
    }

    loadRequests();
    return () => {
      cancelled = true;
    };
  }, [statusFilter, page, reloadTick]);

  function handleStatusChange(event) {
    setStatusFilter(event.target.value);
    setPage(1);
  }

  function handleCancelCompleted() {
    setCancelTarget(null);
    setReloadTick((prev) => prev + 1);
  }

  return (
    <section className="space-y-6">
      <div>
        <h1 className="text-2xl sm:text-3xl font-bold text-slate-900">
          My leaves
        </h1>
        <p className="mt-1 text-sm text-slate-600">
          Track all your leave requests.
        </p>
      </div>

      {successMessage && (
        <div
          role="status"
          className="flex items-center justify-between gap-3 rounded-xl bg-status-approved-bg px-4 py-3 text-sm text-status-approved-text"
        >
          <span>{successMessage}</span>
          <button
            type="button"
            onClick={() => setSuccessMessage('')}
            className="inline-flex items-center px-2.5 py-1.5 rounded-lg text-xs font-medium underline hover:no-underline cursor-pointer shrink-0"
          >
            Dismiss
          </button>
        </div>
      )}

      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="w-full sm:w-52">
          <label htmlFor="status-filter" className="sr-only">
            Filter by status
          </label>
          <select
            id="status-filter"
            value={statusFilter}
            onChange={handleStatusChange}
            className="w-full h-11 px-3.5 rounded-xl border border-slate-300 bg-white text-sm text-slate-800 focus:outline-none focus:ring-2 focus:ring-primary/30 focus:border-primary"
          >
            {STATUS_FILTERS.map((option) => (
              <option key={option.label} value={option.value}>
                {option.label}
              </option>
            ))}
          </select>
        </div>
      </div>

      {state.loading && <LoadingState message="Loading leave requests..." />}

      {!state.loading && state.errorMessage && (
        <ErrorState
          message={state.errorMessage}
          onRetry={() => setReloadTick((prev) => prev + 1)}
        />
      )}

      {!state.loading && !state.errorMessage && state.results.length === 0 && (
        <EmptyState
          title={
            statusFilter
              ? `No ${statusFilter.toLowerCase()} requests`
              : 'No leave requests yet'
          }
          description={
            statusFilter
              ? 'Try clearing the status filter to see all of your leave requests.'
              : 'When you apply for leave, your history will appear here.'
          }
          action={
            statusFilter ? (
              <button
                type="button"
                onClick={() => {
                  setStatusFilter('');
                  setPage(1);
                }}
                className="inline-flex items-center justify-center h-11 px-4 rounded-xl border border-slate-300 bg-white text-sm font-medium text-slate-700 hover:bg-slate-50 cursor-pointer"
              >
                Show all statuses
              </button>
            ) : (
              <Link
                to="/apply"
                className="inline-flex items-center justify-center h-11 px-4 rounded-xl bg-primary hover:bg-primary-hover text-white text-sm font-medium"
              >
                Apply for leave
              </Link>
            )
          }
        />
      )}

      {!state.loading && !state.errorMessage && state.results.length > 0 && (
        <>
          {/* Tablet and desktop table */}
          <div className="hidden md:block bg-white rounded-card border border-slate-200 overflow-x-auto">
            <table className="w-full text-left border-collapse">
              <thead>
                <tr className="border-b border-slate-200 text-xs font-medium text-slate-500 uppercase tracking-wide">
                  <th className="py-3.5 px-6">Type</th>
                  <th className="py-3.5 px-4">Dates</th>
                  <th className="py-3.5 px-4">Days</th>
                  <th className="py-3.5 px-4">Status</th>
                  <th className="py-3.5 px-6 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 text-sm">
                {state.results.map((req) => (
                  <tr key={req.id} className="hover:bg-slate-50/70">
                    <td className="py-4 px-6 font-medium text-slate-900">
                      {req.leave_type.name} Leave
                    </td>
                    <td className="py-4 px-4 text-slate-700">
                      {formatDateRange(req.start_date, req.end_date)}
                    </td>
                    <td className="py-4 px-4 text-slate-700">
                      {req.total_days}
                    </td>
                    <td className="py-4 px-4">
                      <StatusBadge status={req.status} />
                    </td>
                    <td className="py-4 px-6">
                      <div className="flex items-center justify-end gap-2">
                        <button
                          type="button"
                          onClick={() => setDetailRequestId(req.id)}
                          className="h-11 px-3.5 rounded-xl border border-slate-300 bg-white text-sm font-medium text-slate-700 hover:bg-slate-50 cursor-pointer"
                        >
                          Details
                        </button>
                        {canCancelRequest(req) && (
                          <button
                            type="button"
                            onClick={() => setCancelTarget(req)}
                            className="h-11 px-3.5 rounded-xl border border-slate-300 bg-white text-sm font-medium text-slate-700 hover:bg-slate-50 cursor-pointer"
                          >
                            Cancel
                          </button>
                        )}
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          {/* Mobile cards (< 768px, inferred) */}
          <div className="md:hidden space-y-3">
            {state.results.map((req) => (
              <div
                key={req.id}
                className="bg-white rounded-card border border-slate-200 p-4 space-y-3"
              >
                <div className="flex items-start justify-between gap-3">
                  <div>
                    <p className="text-sm font-semibold text-slate-900">
                      {req.leave_type.name} Leave
                    </p>
                    <p className="text-xs text-slate-600 mt-0.5">
                      {formatDateRange(req.start_date, req.end_date)} &middot;{' '}
                      {formatDayCount(req.total_days)}
                    </p>
                  </div>
                  <StatusBadge status={req.status} />
                </div>
                <div className="flex items-center gap-2 pt-1">
                  <button
                    type="button"
                    onClick={() => setDetailRequestId(req.id)}
                    className="flex-1 h-11 rounded-xl border border-slate-300 bg-white text-sm font-medium text-slate-700 hover:bg-slate-50 cursor-pointer"
                  >
                    Details
                  </button>
                  {canCancelRequest(req) && (
                    <button
                      type="button"
                      onClick={() => setCancelTarget(req)}
                      className="flex-1 h-11 rounded-xl border border-slate-300 bg-white text-sm font-medium text-slate-700 hover:bg-slate-50 cursor-pointer"
                    >
                      Cancel
                    </button>
                  )}
                </div>
              </div>
            ))}
          </div>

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

      {detailRequestId !== null && (
        <LeaveRequestDetailModal
          requestId={detailRequestId}
          onClose={() => setDetailRequestId(null)}
        />
      )}

      {cancelTarget && (
        <CancelLeaveModal
          leaveRequest={cancelTarget}
          onClose={() => setCancelTarget(null)}
          onCancelled={handleCancelCompleted}
        />
      )}
    </section>
  );
}
