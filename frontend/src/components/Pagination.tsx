interface PaginationProps {
  /** Page courante, à partir de 1. */
  page: number;
  pageCount: number;
  onPageChange: (page: number) => void;
  /** Nom accessible de la navigation, ex. « Pagination des derniers passages ». */
  label: string;
  disabled?: boolean;
}

/** Navigation Précédent / Suivant ; masquée lorsqu'il n'y a qu'une page. */
export default function Pagination({
  page,
  pageCount,
  onPageChange,
  label,
  disabled = false,
}: PaginationProps) {
  if (pageCount <= 1) return null;

  return (
    <nav className="pagination" aria-label={label}>
      <button
        type="button"
        className="button button--secondary"
        disabled={disabled || page <= 1}
        onClick={() => onPageChange(page - 1)}
      >
        Précédent
      </button>
      <span className="pagination-status tabular" aria-live="polite">
        Page {page} sur {pageCount}
      </span>
      <button
        type="button"
        className="button button--secondary"
        disabled={disabled || page >= pageCount}
        onClick={() => onPageChange(page + 1)}
      >
        Suivant
      </button>
    </nav>
  );
}
