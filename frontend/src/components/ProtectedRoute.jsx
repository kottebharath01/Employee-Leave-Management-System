import { Navigate, Outlet } from 'react-router-dom';
import { useAuth } from '../context/AuthContext';
import { ErrorState } from './FeedbackStates';

export default function ProtectedRoute({ requireApprover = false }) {
  const { user, loading, sessionError, retryRestore, logout } = useAuth();

  if (loading) {
    return (
      <div className="min-h-screen bg-page flex items-center justify-center p-6">
        <div className="text-sm text-slate-600" role="status">
          Restoring session...
        </div>
      </div>
    );
  }

  if (sessionError) {
    return (
      <div className="min-h-screen bg-page flex items-center justify-center p-6">
        <div className="w-full max-w-md space-y-3">
          <ErrorState message={sessionError} onRetry={retryRestore} />
          <button
            type="button"
            onClick={logout}
            className="w-full inline-flex items-center justify-center h-11 px-4 rounded-xl border border-slate-300 bg-white text-sm font-medium text-slate-700 hover:bg-slate-50 cursor-pointer"
          >
            Sign out
          </button>
        </div>
      </div>
    );
  }

  if (!user) {
    return <Navigate to="/login" replace />;
  }

  if (requireApprover && !user.can_approve) {
    return <Navigate to="/" replace />;
  }

  return <Outlet />;
}
