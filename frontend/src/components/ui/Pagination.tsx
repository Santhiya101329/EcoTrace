import { ChevronLeft, ChevronRight } from 'lucide-react';
import { Button } from './Button';

interface PaginationProps {
  page: number;
  totalPages: number;
  totalRecords: number;
  onPageChange: (nextPage: number) => void;
  disabled?: boolean;
}

export function Pagination({
  page,
  totalPages,
  totalRecords,
  onPageChange,
  disabled = false,
}: PaginationProps) {
  if (totalRecords === 0) return null;

  const safeTotalPages = Math.max(1, totalPages);

  return (
    <nav
      aria-label="Pagination"
      className="flex flex-wrap items-center justify-between gap-3 pt-4 border-t border-eco-border text-xs text-eco-muted"
    >
      <span>
        Page <strong className="text-eco-dark">{page}</strong> of{' '}
        <strong className="text-eco-dark">{safeTotalPages}</strong> ·{' '}
        <strong className="text-eco-dark">{totalRecords}</strong> total record(s)
      </span>
      <div className="flex items-center gap-2">
        <Button
          type="button"
          size="sm"
          variant="outline"
          disabled={disabled || page <= 1}
          onClick={() => onPageChange(page - 1)}
        >
          <ChevronLeft className="w-4 h-4" />
          Previous
        </Button>
        <Button
          type="button"
          size="sm"
          variant="outline"
          disabled={disabled || page >= safeTotalPages}
          onClick={() => onPageChange(page + 1)}
        >
          Next
          <ChevronRight className="w-4 h-4" />
        </Button>
      </div>
    </nav>
  );
}
