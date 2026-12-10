import { ChevronLeftIcon, ChevronRightIcon } from './Icons';

export default function PaginationControls({
  count,
  page,
  pageSize = 10,
  hasNext,
  hasPrevious,
  onPageChange,
  disabled = false,
}) {
  const totalPages = Math.max(1, Math.ceil(count / pageSize));
  if (count <= pageSize && !hasPrevious && !hasNext) {
    return null;
  }

  return (
    <div className="flex flex-wrap items-center justify-between gap-3 pt-4">
      <p className="text-sm text-slate-600">
        Page {page} of {totalPages} ({count} total)
      </p>
      <div className="flex items-center gap-2">
        <button
          type="button"
          onClick={() => onPageChange(page - 1)}
          disabled={disabled || !hasPrevious}
          className="inline-flex items-center gap-1.5 h-11 px-3.5 rounded-xl border border-slate-300 bg-white text-sm font-medium text-slate-700 hover:bg-slate-50 disabled:opacity-50 disabled:cursor-not-allowed cursor-pointer"
        >
          <ChevronLeftIcon className="w-4 h-4" />
          <span>Previous</span>
        </button>
        <button
          type="button"
          onClick={() => onPageChange(page + 1)}
          disabled={disabled || !hasNext}
          className="inline-flex items-center gap-1.5 h-11 px-3.5 rounded-xl border border-slate-300 bg-white text-sm font-medium text-slate-700 hover:bg-slate-50 disabled:opacity-50 disabled:cursor-not-allowed cursor-pointer"
        >
          <span>Next</span>
          <ChevronRightIcon className="w-4 h-4" />
        </button>
      </div>
    </div>
  );
}
