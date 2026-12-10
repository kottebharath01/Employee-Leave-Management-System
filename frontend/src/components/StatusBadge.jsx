const STATUS_CLASSES = {
  Pending: 'bg-status-pending-bg text-status-pending-text',
  Approved: 'bg-status-approved-bg text-status-approved-text',
  Rejected: 'bg-status-rejected-bg text-status-rejected-text',
  Cancelled: 'bg-status-cancelled-bg text-status-cancelled-text',
};

const DEFAULT_BADGE_CLASS = 'bg-status-cancelled-bg text-status-cancelled-text';

export default function StatusBadge({ status }) {
  const badgeClasses = STATUS_CLASSES[status] || DEFAULT_BADGE_CLASS;

  return (
    <span
      className={`inline-flex items-center px-2.5 py-1 rounded-full text-xs font-medium ${badgeClasses}`}
    >
      {status}
    </span>
  );
}
