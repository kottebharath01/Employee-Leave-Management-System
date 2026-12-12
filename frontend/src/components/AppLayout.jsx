import { NavLink, Outlet } from 'react-router-dom';
import { useAuth } from '../context/AuthContext';
import ErrorBoundary from './ErrorBoundary';
import {
  ApprovalsIcon,
  BrandLogoIcon,
  DashboardIcon,
  LeavesIcon,
  LogoutIcon,
  PlusIcon,
} from './Icons';
import NotificationBell from './NotificationBell';

const BRAND_NAME = 'LeaveFlow';

const NAV_ITEMS = [
  { to: '/', label: 'Dashboard', icon: DashboardIcon, end: true },
  { to: '/apply', label: 'Apply Leave', icon: PlusIcon },
  { to: '/leaves', label: 'My Leaves', icon: LeavesIcon },
  {
    to: '/approvals',
    label: 'Approvals',
    icon: ApprovalsIcon,
    requiresApprover: true,
  },
];

function navLinkClasses(isActive) {
  return isActive
    ? 'bg-primary-soft text-primary font-medium'
    : 'text-slate-700 hover:bg-slate-100';
}

export default function AppLayout() {
  const { user, logout } = useAuth();
  const visibleItems = NAV_ITEMS.filter(
    (item) => !item.requiresApprover || user?.can_approve
  );
  const fullName = user ? `${user.first_name} ${user.last_name}` : '';

  return (
    <div className="min-h-screen bg-page text-slate-900">
      {/* Laptop full sidebar (>= 1024px) */}
      <aside className="hidden lg:flex lg:w-60 lg:flex-col lg:fixed lg:inset-y-0 bg-white border-r border-slate-200 px-4 py-6">
        <div className="flex items-center gap-2.5 px-2 text-primary font-semibold text-lg">
          <BrandLogoIcon className="w-5 h-5" />
          <span>{BRAND_NAME}</span>
        </div>

        <nav className="mt-8 flex-1 space-y-1.5" aria-label="Primary">
          {visibleItems.map(({ to, label, icon: Icon, end }) => (
            <NavLink
              key={to}
              to={to}
              end={end}
              className={({ isActive }) =>
                `flex items-center gap-3 px-3 h-11 rounded-xl text-sm transition-colors ${navLinkClasses(isActive)}`
              }
            >
              <Icon className="w-4 h-4 shrink-0" />
              <span>{label}</span>
            </NavLink>
          ))}
        </nav>

        <div className="pt-4 border-t border-slate-200 space-y-2">
          <div className="px-2">
            <p className="text-sm font-medium text-slate-900 truncate">
              {fullName}
            </p>
            <p className="text-xs text-slate-500 truncate">{user?.role}</p>
          </div>
          <button
            type="button"
            onClick={logout}
            className="w-full h-11 px-3 flex items-center gap-3 rounded-xl text-sm font-medium text-slate-700 hover:bg-slate-100 transition-colors cursor-pointer"
          >
            <LogoutIcon className="w-4 h-4 shrink-0" />
            <span>Sign out</span>
          </button>
        </div>
      </aside>

      {/* Tablet icon-only sidebar rail (768px - 1023px, inferred) */}
      <aside className="hidden md:flex lg:hidden md:w-20 md:flex-col md:fixed md:inset-y-0 bg-white border-r border-slate-200 py-6 items-center">
        <div
          className="text-primary p-2"
          title={BRAND_NAME}
          aria-label={BRAND_NAME}
        >
          <BrandLogoIcon className="w-6 h-6" />
        </div>

        <nav
          className="mt-20 flex-1 flex flex-col items-center gap-2 w-full px-3"
          aria-label="Tablet navigation"
        >
          {visibleItems.map(({ to, label, icon: Icon, end }) => (
            <NavLink
              key={to}
              to={to}
              end={end}
              title={label}
              aria-label={label}
              className={({ isActive }) =>
                `w-12 h-12 flex items-center justify-center rounded-xl transition-colors ${navLinkClasses(isActive)}`
              }
            >
              <Icon className="w-5 h-5" />
            </NavLink>
          ))}
        </nav>

        <div className="pt-4 border-t border-slate-200 w-full flex justify-center">
          <button
            type="button"
            onClick={logout}
            title="Sign out"
            aria-label="Sign out"
            className="w-12 h-12 flex items-center justify-center rounded-xl text-slate-700 hover:bg-slate-100 transition-colors cursor-pointer"
          >
            <LogoutIcon className="w-5 h-5" />
          </button>
        </div>
      </aside>

      {/* Mobile compact header (< 768px, inferred); collapses on md+ so only the single bell shows */}
      <header className="sticky top-0 z-30 bg-white border-b border-slate-200 px-4 h-14 flex items-center justify-between md:h-0 md:p-0 md:border-0 md:bg-transparent md:overflow-visible md:pointer-events-none">
        <div className="md:hidden flex items-center gap-2 text-primary font-semibold text-base">
          <BrandLogoIcon className="w-5 h-5" />
          <span>{BRAND_NAME}</span>
        </div>
        <div className="flex items-center gap-1.5">
          {/* Fixed above sidebar (z-auto) and mobile bars (z-20), below modals (z-40) on md+. */}
          <NotificationBell className="pointer-events-auto md:fixed md:top-[76px] md:left-[18px] md:z-30 lg:top-4 lg:left-[180px]" />
          <span className="md:hidden text-xs text-slate-600 max-w-20 truncate">
            {fullName}
          </span>
          <button
            type="button"
            onClick={logout}
            aria-label="Sign out"
            className="md:hidden h-11 px-2.5 flex items-center gap-1.5 rounded-lg text-xs font-medium text-slate-700 hover:bg-slate-100 cursor-pointer"
          >
            <LogoutIcon className="w-4 h-4" />
            <span>Sign out</span>
          </button>
        </div>
      </header>

      <main className="md:pl-20 lg:pl-60 min-h-screen">
        <div className="max-w-6xl mx-auto p-4 sm:p-6 lg:p-8 pb-24 md:pb-8">
          <ErrorBoundary>
            <Outlet />
          </ErrorBoundary>
        </div>
      </main>

      {/* Mobile bottom tab bar (< 768px, inferred) */}
      <nav
        className="md:hidden fixed bottom-0 inset-x-0 z-20 bg-white border-t border-slate-200 flex items-center justify-around px-1 py-1.5"
        aria-label="Mobile navigation"
      >
        {visibleItems.map(({ to, label, icon: Icon, end }) => (
          <NavLink
            key={to}
            to={to}
            end={end}
            className={({ isActive }) =>
              `flex flex-col items-center justify-center min-w-16 h-12 px-2 rounded-xl text-[11px] gap-0.5 transition-colors ${navLinkClasses(isActive)}`
            }
          >
            <Icon className="w-4 h-4" />
            <span>{label}</span>
          </NavLink>
        ))}
      </nav>
    </div>
  );
}
