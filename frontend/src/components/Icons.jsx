function BaseSvg({ className = 'w-5 h-5', children }) {
  return (
    <svg
      className={className}
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.8"
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
    >
      {children}
    </svg>
  );
}

export function BrandLogoIcon({ className = 'w-5 h-5' }) {
  return (
    <BaseSvg className={className}>
      <rect x="3" y="4" width="18" height="17" rx="3" />
      <path d="M8 2v4M16 2v4M3 9h18M9 14l2 2 4-4" />
    </BaseSvg>
  );
}

export function DashboardIcon({ className }) {
  return (
    <BaseSvg className={className}>
      <rect x="3" y="3" width="7" height="7" rx="1.5" />
      <rect x="14" y="3" width="7" height="7" rx="1.5" />
      <rect x="3" y="14" width="7" height="7" rx="1.5" />
      <rect x="14" y="14" width="7" height="7" rx="1.5" />
    </BaseSvg>
  );
}

export function PlusIcon({ className }) {
  return (
    <BaseSvg className={className}>
      <path d="M12 5v14M5 12h14" />
    </BaseSvg>
  );
}

export function LeavesIcon({ className }) {
  return (
    <BaseSvg className={className}>
      <path d="M9 6h11M9 12h11M9 18h11M4 6h.01M4 12h.01M4 18h.01" />
    </BaseSvg>
  );
}

export function ApprovalsIcon({ className }) {
  return (
    <BaseSvg className={className}>
      <path d="M5 13l4 4L19 7" />
    </BaseSvg>
  );
}

export function EyeIcon({ className }) {
  return (
    <BaseSvg className={className}>
      <path d="M2 12s3.5-7 10-7 10 7 10 7-3.5 7-10 7S2 12 2 12z" />
      <circle cx="12" cy="12" r="3" />
    </BaseSvg>
  );
}

export function EyeOffIcon({ className }) {
  return (
    <BaseSvg className={className}>
      <path d="M3 3l18 18M10.6 10.6a3 3 0 004.2 4.2" />
      <path d="M9.9 5.1A10.7 10.7 0 0112 5c6.5 0 10 7 10 7a16.8 16.8 0 01-4.3 5.2" />
      <path d="M6.6 6.6A16.5 16.5 0 002 12s3.5 7 10 7c1.8 0 3.4-.5 4.8-1.2" />
    </BaseSvg>
  );
}

export function LogoutIcon({ className }) {
  return (
    <BaseSvg className={className}>
      <path d="M9 21H5a2 2 0 01-2-2V5a2 2 0 012-2h4M16 17l5-5-5-5M21 12H9" />
    </BaseSvg>
  );
}

export function CloseIcon({ className }) {
  return (
    <BaseSvg className={className}>
      <path d="M18 6L6 18M6 6l12 12" />
    </BaseSvg>
  );
}

export function ChevronLeftIcon({ className }) {
  return (
    <BaseSvg className={className}>
      <path d="M15 18l-6-6 6-6" />
    </BaseSvg>
  );
}

export function ChevronRightIcon({ className }) {
  return (
    <BaseSvg className={className}>
      <path d="M9 18l6-6-6-6" />
    </BaseSvg>
  );
}

export function BellIcon({ className }) {
  return (
    <BaseSvg className={className}>
      <path d="M18 8a6 6 0 10-12 0c0 7-3 9-3 9h18s-3-2-3-9" />
      <path d="M13.73 21a2 2 0 01-3.46 0" />
    </BaseSvg>
  );
}
