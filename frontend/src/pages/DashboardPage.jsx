import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  getLeaveBalances,
  getLeaveRequests,
  getLeaveTypes,
  getPendingApprovals,
} from '../api/leavesApi';
import {
  EmptyState,
  ErrorState,
  LoadingState,
} from '../components/FeedbackStates';
import LeaveRequestDetailModal from '../components/LeaveRequestDetailModal';
import StatusBadge from '../components/StatusBadge';
import { useAuth } from '../context/AuthContext';
import { getApiErrorMessage } from '../utils/apiError';
import {
  formatDateRange,
  formatDayCount,
  getCurrentYearKolkata,
} from '../utils/dateFormat';

function SummaryCard({
  label,
  value,
  caption = '',
  valueClassName = 'text-slate-900',
}) {
  return (
    <div className="bg-white rounded-card border border-slate-200 p-5">
      <p className="text-sm text-slate-600">{label}</p>
      <p className={`mt-2 text-3xl font-bold ${valueClassName}`}>{value}</p>
      {caption && <p className="mt-1 text-xs text-slate-500">{caption}</p>}
    </div>
  );
}

function BalanceTypeCard({ leaveType, balance }) {
  if (!leaveType.requires_balance) {
    return (
      <div className="bg-white rounded-card border border-slate-200 p-5 space-y-2">
        <p className="text-sm text-slate-600">{leaveType.name} Leave</p>
        <p className="text-2xl font-bold text-slate-900">No limit</p>
        <p className="text-xs text-slate-500">Does not use balance</p>
      </div>
    );
  }

  if (!balance) {
    return (
      <div className="bg-white rounded-card border border-slate-200 p-5 space-y-2">
        <p className="text-sm text-slate-600">{leaveType.name} Leave</p>
        <p className="text-lg font-semibold text-slate-900">No balance set</p>
        <div className="h-2 rounded-full bg-slate-100" />
      </div>
    );
  }

  const percent =
    balance.total > 0
      ? Math.min(
          100,
          Math.max(0, Math.round((balance.available / balance.total) * 100))
        )
      : 0;

  return (
    <div className="bg-white rounded-card border border-slate-200 p-5 space-y-3">
      <p className="text-sm text-slate-600">{leaveType.name} Leave</p>
      <p className="text-slate-900">
        <span className="text-2xl font-bold">{balance.available}</span>
        <span className="text-sm text-slate-600">
          {' '}
          / {balance.total} days left
        </span>
      </p>
      <div className="h-2 w-full rounded-full bg-primary-soft overflow-hidden">
        <div
          className="h-full rounded-full bg-primary transition-all"
          style={{ width: `${percent}%` }}
        />
      </div>
    </div>
  );
}

export default function DashboardPage() {
  const { user } = useAuth();
  const [state, setState] = useState({
    loading: true,
    errorMessage: '',
    balances: [],
    leaveTypes: [],
    recentRequests: [],
    pendingCount: 0,
    approvalsData: null,
  });
  const [reloadTick, setReloadTick] = useState(0);
  const [selectedRequestId, setSelectedRequestId] = useState(null);

  useEffect(() => {
    let cancelled = false;
    const year = getCurrentYearKolkata();
    const canApprove = Boolean(user?.can_approve);

    async function loadDashboard() {
      setState((prev) => ({ ...prev, loading: true, errorMessage: '' }));
      try {
        const [balances, leaveTypes, recentData, pendingData, approvalsData] =
          await Promise.all([
            getLeaveBalances(year),
            getLeaveTypes(),
            getLeaveRequests({ pageSize: 5 }),
            getLeaveRequests({ status: 'Pending', pageSize: 1 }),
            canApprove ? getPendingApprovals({ pageSize: 5 }) : null,
          ]);

        if (!cancelled) {
          setState({
            loading: false,
            errorMessage: '',
            balances,
            leaveTypes,
            recentRequests: recentData.results,
            pendingCount: pendingData.count,
            approvalsData,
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

    loadDashboard();
    return () => {
      cancelled = true;
    };
  }, [user?.can_approve, reloadTick]);

  const fullName = `${user.first_name} ${user.last_name}`;
  const managerName = user.manager ? user.manager.name : 'None';
  const totalYear = state.balances.reduce((acc, row) => acc + row.total, 0);
  const totalTaken = state.balances.reduce((acc, row) => acc + row.used, 0);
  const totalAvailable = state.balances.reduce(
    (acc, row) => acc + row.available,
    0
  );
  const balanceByTypeId = Object.fromEntries(
    state.balances.map((row) => [row.leave_type.id, row])
  );

  return (
    <section className="space-y-6">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <h1 className="text-2xl sm:text-3xl font-bold text-slate-900 break-words">
            Welcome back, {fullName}
          </h1>
          <p className="mt-1 text-sm text-slate-600">
            {user.role} &middot; {user.department} &middot; Manager:{' '}
            {managerName}
          </p>
        </div>
        <Link
          to="/apply"
          className="inline-flex items-center justify-center h-11 px-5 rounded-xl bg-primary hover:bg-primary-hover text-white text-sm font-semibold transition-colors"
        >
          + Apply Leave
        </Link>
      </div>

      {state.loading && <LoadingState message="Loading your dashboard..." />}

      {!state.loading && state.errorMessage && (
        <ErrorState
          message={state.errorMessage}
          onRetry={() => setReloadTick((prev) => prev + 1)}
        />
      )}

      {!state.loading && !state.errorMessage && (
        <>
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
            <SummaryCard label="Total this year" value={totalYear} />
            <SummaryCard label="Taken" value={totalTaken} />
            <SummaryCard
              label="Available to apply"
              value={totalAvailable}
              caption="After pending requests"
              valueClassName="text-status-approved-text"
            />
            <SummaryCard
              label="Pending requests"
              value={state.pendingCount}
              valueClassName="text-status-pending-text"
            />
          </div>

          <div className="space-y-3">
            <h2 className="text-lg font-semibold text-slate-900">
              Balance by leave type
            </h2>
            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
              {state.leaveTypes.map((leaveType) => (
                <BalanceTypeCard
                  key={leaveType.id}
                  leaveType={leaveType}
                  balance={balanceByTypeId[leaveType.id]}
                />
              ))}
            </div>
          </div>

          <div className="bg-white rounded-card border border-slate-200 p-6 space-y-4">
            <div className="flex items-center justify-between gap-4">
              <h2 className="text-lg font-semibold text-slate-900">
                Recent requests
              </h2>
              <Link
                to="/leaves"
                className="inline-flex items-center h-11 px-2 text-sm font-medium text-primary hover:text-primary-hover"
              >
                View all
              </Link>
            </div>

            {state.recentRequests.length === 0 ? (
              <EmptyState
                title="No leave requests yet"
                description="Submitted requests will show up here once you apply."
                action={
                  <Link
                    to="/apply"
                    className="inline-flex items-center justify-center h-11 px-4 rounded-xl bg-primary hover:bg-primary-hover text-white text-sm font-medium"
                  >
                    Apply for leave
                  </Link>
                }
              />
            ) : (
              <div className="divide-y divide-slate-100">
                {state.recentRequests.map((req) => (
                  <button
                    key={req.id}
                    type="button"
                    onClick={() => setSelectedRequestId(req.id)}
                    className="w-full min-h-14 py-3 px-2 -mx-2 rounded-xl flex items-center justify-between gap-4 text-left hover:bg-slate-50 transition-colors cursor-pointer"
                  >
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
                  </button>
                ))}
              </div>
            )}
          </div>

          {user.can_approve && state.approvalsData && (
            <div className="bg-white rounded-card border border-slate-200 p-6 space-y-4">
              <div className="flex flex-wrap items-center justify-between gap-4">
                <div className="flex items-center gap-2.5">
                  <h2 className="text-lg font-semibold text-slate-900">
                    Pending approvals
                  </h2>
                  <span className="inline-flex items-center justify-center min-w-6 h-6 px-2 rounded-full bg-status-pending-bg text-status-pending-text text-xs font-semibold">
                    {state.approvalsData.count}
                  </span>
                </div>
                <Link
                  to="/approvals"
                  className="inline-flex items-center h-11 px-2 text-sm font-medium text-primary hover:text-primary-hover"
                >
                  Review approvals
                </Link>
              </div>

              {state.approvalsData.results.length === 0 ? (
                <p className="text-sm text-slate-600">
                  No team requests waiting for your approval.
                </p>
              ) : (
                <ul className="divide-y divide-slate-100">
                  {state.approvalsData.results.map((req) => (
                    <li
                      key={req.id}
                      className="py-3 flex flex-wrap items-center justify-between gap-3 text-sm"
                    >
                      <div>
                        <p className="font-medium text-slate-900 break-words">
                          {req.employee.name}
                        </p>
                        <p className="text-xs text-slate-600">
                          {req.leave_type.name} Leave &middot;{' '}
                          {formatDateRange(req.start_date, req.end_date)}{' '}
                          &middot; {formatDayCount(req.total_days)}
                        </p>
                      </div>
                      <StatusBadge status={req.status} />
                    </li>
                  ))}
                </ul>
              )}
            </div>
          )}
        </>
      )}

      {selectedRequestId !== null && (
        <LeaveRequestDetailModal
          requestId={selectedRequestId}
          onClose={() => setSelectedRequestId(null)}
        />
      )}
    </section>
  );
}
