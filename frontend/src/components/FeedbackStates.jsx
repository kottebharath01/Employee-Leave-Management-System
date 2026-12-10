export function LoadingState({ message = 'Loading...' }) {
  return (
    <div
      role="status"
      className="bg-white rounded-card border border-slate-200 p-8 text-center text-sm text-slate-600"
    >
      {message}
    </div>
  );
}

export function EmptyState({ title, description, action = null }) {
  return (
    <div className="bg-white rounded-card border border-slate-200 p-8 text-center space-y-3">
      <h2 className="text-base font-semibold text-slate-900">{title}</h2>
      {description && <p className="text-sm text-slate-600">{description}</p>}
      {action && <div className="pt-1">{action}</div>}
    </div>
  );
}

export function ErrorState({ message, onRetry = null }) {
  return (
    <div
      role="alert"
      className="bg-white rounded-card border border-red-200 p-6 space-y-3"
    >
      <p className="text-sm font-medium text-red-700">{message}</p>
      {onRetry && (
        <button
          type="button"
          onClick={onRetry}
          className="inline-flex items-center justify-center h-11 px-4 rounded-xl bg-primary hover:bg-primary-hover text-white text-sm font-medium transition-colors cursor-pointer"
        >
          Try again
        </button>
      )}
    </div>
  );
}
