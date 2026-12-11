import { useEffect, useRef, useState } from 'react';
import {
  getNotifications,
  getUnreadNotificationCount,
  markAllNotificationsRead,
  markNotificationRead,
} from '../api/notificationsApi';
import { useAuth } from '../context/AuthContext';
import { getApiErrorMessage } from '../utils/apiError';
import { formatDateTime } from '../utils/dateFormat';
import { EmptyState, ErrorState, LoadingState } from './FeedbackStates';
import { BellIcon } from './Icons';

const POLL_INTERVAL_MS = 60000;
const PAGE_SIZE = 10;
const BADGE_MAX = 9;

function formatBellAriaLabel(unreadCount) {
  if (unreadCount === 1) {
    return 'Notifications, 1 unread';
  }
  return `Notifications, ${unreadCount} unread`;
}

function NotificationRow({ item, isMarking, onSelect }) {
  const unread = !item.is_read;

  return (
    <li>
      <button
        type="button"
        disabled={isMarking}
        onClick={() => onSelect(item)}
        className={`w-full text-left px-4 py-3 min-h-11 flex items-start gap-3 transition-colors hover:bg-slate-50 disabled:opacity-60 cursor-pointer ${
          unread ? 'bg-primary-soft/50' : 'bg-white'
        }`}
      >
        <span
          aria-hidden="true"
          className={`mt-1.5 w-2 h-2 rounded-full shrink-0 ${
            unread ? 'bg-primary' : 'bg-transparent'
          }`}
        />
        <span className="min-w-0 flex-1">
          <span
            className={`block text-sm leading-snug break-words ${
              unread ? 'font-medium text-slate-900' : 'text-slate-700'
            }`}
          >
            {item.message}
          </span>
          <span className="block mt-1 text-xs text-slate-500">
            {formatDateTime(item.created_at)}
          </span>
        </span>
      </button>
    </li>
  );
}

function NotificationPanel({
  listState,
  actionError,
  markingAll,
  markingIds,
  unreadCount,
  onRetry,
  onMarkOne,
  onMarkAll,
}) {
  return (
    <div
      role="dialog"
      aria-label="Notifications"
      className="fixed inset-x-4 top-16 z-30 sm:absolute sm:inset-x-auto sm:right-0 sm:top-full sm:mt-2 sm:w-96 md:left-0 md:right-auto bg-white rounded-card border border-slate-200 shadow-xl overflow-hidden"
    >
      <div className="flex items-center justify-between gap-3 px-4 py-3 border-b border-slate-200">
        <h2 className="text-sm font-semibold text-slate-900">Notifications</h2>
        <button
          type="button"
          disabled={unreadCount === 0 || markingAll || listState.loading}
          onClick={onMarkAll}
          className="text-xs font-medium text-primary hover:text-primary-hover disabled:text-slate-400 disabled:cursor-not-allowed cursor-pointer py-1 px-2 rounded-lg"
        >
          {markingAll ? 'Marking...' : 'Mark all as read'}
        </button>
      </div>

      {actionError && (
        <div
          role="alert"
          className="px-4 py-2.5 bg-red-50 border-b border-red-200 text-xs text-red-700"
        >
          {actionError}
        </div>
      )}

      {listState.loading && (
        <div className="p-3">
          <LoadingState message="Loading notifications..." />
        </div>
      )}

      {!listState.loading && listState.errorMessage && (
        <div className="p-3">
          <ErrorState message={listState.errorMessage} onRetry={onRetry} />
        </div>
      )}

      {!listState.loading &&
        !listState.errorMessage &&
        listState.items.length === 0 && (
          <div className="p-3">
            <EmptyState
              title="No notifications"
              description="You have no notifications right now."
            />
          </div>
        )}

      {!listState.loading &&
        !listState.errorMessage &&
        listState.items.length > 0 && (
          <>
            <ul className="divide-y divide-slate-100 max-h-80 overflow-y-auto">
              {listState.items.map((item) => (
                <NotificationRow
                  key={item.id}
                  item={item}
                  isMarking={markingIds.has(item.id)}
                  onSelect={onMarkOne}
                />
              ))}
            </ul>
            {listState.totalCount > PAGE_SIZE && (
              <p className="px-4 py-2.5 bg-slate-50 border-t border-slate-200 text-xs text-slate-500 text-center">
                Showing latest 10
              </p>
            )}
          </>
        )}
    </div>
  );
}

export default function NotificationBell({ className = '' }) {
  const { user } = useAuth();
  const [open, setOpen] = useState(false);
  const [unreadCount, setUnreadCount] = useState(0);
  const [reloadTick, setReloadTick] = useState(0);
  const [actionError, setActionError] = useState('');
  const [markingAll, setMarkingAll] = useState(false);
  const [markingIds, setMarkingIds] = useState(() => new Set());
  const [listState, setListState] = useState({
    loading: false,
    errorMessage: '',
    totalCount: 0,
    items: [],
  });

  const containerRef = useRef(null);
  const bellButtonRef = useRef(null);
  const markingIdsRef = useRef(new Set());
  const markingAllRef = useRef(false);

  useEffect(() => {
    if (!user) {
      return undefined;
    }

    let cancelled = false;
    let intervalId = null;

    async function syncUnreadCount() {
      try {
        const data = await getUnreadNotificationCount();
        if (!cancelled) {
          setUnreadCount(data.unread_count);
        }
      } catch {
        // Keep last unread count silently during background polling.
      }
    }

    function stopPolling() {
      if (intervalId !== null) {
        window.clearInterval(intervalId);
        intervalId = null;
      }
    }

    function startPolling() {
      // Always clear any existing timer first so two intervals never run together.
      stopPolling();
      if (document.visibilityState === 'visible') {
        intervalId = window.setInterval(syncUnreadCount, POLL_INTERVAL_MS);
      }
    }

    function handleVisibilityChange() {
      if (document.visibilityState === 'hidden') {
        stopPolling();
        return;
      }
      syncUnreadCount();
      startPolling();
    }

    syncUnreadCount();
    startPolling();
    document.addEventListener('visibilitychange', handleVisibilityChange);

    return () => {
      cancelled = true;
      stopPolling();
      document.removeEventListener('visibilitychange', handleVisibilityChange);
    };
  }, [user]);

  useEffect(() => {
    if (!open || !user) {
      return undefined;
    }

    let cancelled = false;

    async function loadPanelData() {
      try {
        const [listData, countData] = await Promise.all([
          getNotifications({ page: 1 }),
          getUnreadNotificationCount(),
        ]);
        if (!cancelled) {
          setListState({
            loading: false,
            errorMessage: '',
            totalCount: listData.count,
            items: listData.results,
          });
          setUnreadCount(countData.unread_count);
        }
      } catch (error) {
        if (!cancelled) {
          setListState((prev) => ({
            ...prev,
            loading: false,
            errorMessage: getApiErrorMessage(error),
          }));
        }
      }
    }

    loadPanelData();
    return () => {
      cancelled = true;
    };
  }, [open, reloadTick, user]);

  useEffect(() => {
    if (!open) {
      return undefined;
    }

    function handleMouseDown(event) {
      if (!containerRef.current?.contains(event.target)) {
        setOpen(false);
      }
    }

    function handleKeyDown(event) {
      if (event.key !== 'Escape') {
        return;
      }
      // Never intercept Escape while a cancel, detail, or decision modal is open.
      if (document.querySelector('[role="dialog"][aria-modal="true"]')) {
        return;
      }
      event.preventDefault();
      setOpen(false);
      bellButtonRef.current?.focus();
    }

    document.addEventListener('mousedown', handleMouseDown);
    document.addEventListener('keydown', handleKeyDown);
    return () => {
      document.removeEventListener('mousedown', handleMouseDown);
      document.removeEventListener('keydown', handleKeyDown);
    };
  }, [open]);

  function handleToggleOpen() {
    if (open) {
      setOpen(false);
      return;
    }
    setActionError('');
    setListState((prev) => ({ ...prev, loading: true, errorMessage: '' }));
    setOpen(true);
  }

  function handleRetryPanel() {
    setActionError('');
    setListState((prev) => ({ ...prev, loading: true, errorMessage: '' }));
    setReloadTick((prev) => prev + 1);
  }

  async function handleMarkOneRead(item) {
    if (item.is_read || markingIdsRef.current.has(item.id)) {
      return;
    }

    markingIdsRef.current.add(item.id);
    setMarkingIds(new Set(markingIdsRef.current));
    setActionError('');

    try {
      await markNotificationRead(item.id);
      setListState((prev) => ({
        ...prev,
        items: prev.items.map((entry) =>
          entry.id === item.id ? { ...entry, is_read: true } : entry
        ),
      }));
      setUnreadCount((prev) => Math.max(0, prev - 1));
    } catch (error) {
      setActionError(getApiErrorMessage(error));
    } finally {
      markingIdsRef.current.delete(item.id);
      setMarkingIds(new Set(markingIdsRef.current));
    }
  }

  async function handleMarkAllRead() {
    if (markingAllRef.current || unreadCount === 0) {
      return;
    }

    markingAllRef.current = true;
    setMarkingAll(true);
    setActionError('');

    try {
      await markAllNotificationsRead();
      setListState((prev) => ({
        ...prev,
        items: prev.items.map((entry) => ({ ...entry, is_read: true })),
      }));
      setUnreadCount(0);
    } catch (error) {
      setActionError(getApiErrorMessage(error));
    } finally {
      markingAllRef.current = false;
      setMarkingAll(false);
    }
  }

  const badgeText = unreadCount > BADGE_MAX ? '9+' : String(unreadCount);

  return (
    <div ref={containerRef} className={`relative ${className}`}>
      <button
        ref={bellButtonRef}
        type="button"
        onClick={handleToggleOpen}
        aria-expanded={open}
        aria-haspopup="dialog"
        aria-label={formatBellAriaLabel(unreadCount)}
        className="relative w-11 h-11 flex items-center justify-center rounded-xl text-slate-700 hover:bg-slate-100 transition-colors cursor-pointer"
      >
        <BellIcon className="w-5 h-5" />
        {unreadCount > 0 && (
          <span className="absolute top-1.5 right-1.5 min-w-4 h-4 px-1 rounded-full bg-primary text-white text-[10px] font-semibold leading-4 text-center">
            {badgeText}
          </span>
        )}
      </button>

      {open && (
        <NotificationPanel
          listState={listState}
          actionError={actionError}
          markingAll={markingAll}
          markingIds={markingIds}
          unreadCount={unreadCount}
          onRetry={handleRetryPanel}
          onMarkOne={handleMarkOneRead}
          onMarkAll={handleMarkAllRead}
        />
      )}
    </div>
  );
}
