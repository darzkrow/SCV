import React, { forwardRef, useState, useMemo } from 'react';
import { cn } from '../../../utils/cn';
import { ChevronUp, ChevronDown, Search, Filter, ChevronLeft, ChevronRight } from 'lucide-react';

export interface Column<T = any> {
  key: string;
  header: string;
  accessor: string | ((row: T) => React.ReactNode);
  width?: string;
  minWidth?: string;
  maxWidth?: string;
  align?: 'left' | 'center' | 'right';
  sortable?: boolean;
  filterable?: boolean;
  render?: (value: any, row: T, index: number) => React.ReactNode;
  className?: string;
  headerClassName?: string;
  cellClassName?: string;
}

export interface TableProps<T = any> {
  columns: Column<T>[];
  data: T[];
  keyAccessor: string | ((row: T) => string);
  sortable?: boolean;
  filterable?: boolean;
  searchable?: boolean;
  selectable?: boolean;
  onRowClick?: (row: T) => void;
  onSelectionChange?: (selectedRows: T[]) => void;
  selectedRows?: string[];
  loading?: boolean;
  emptyMessage?: string;
  emptyIcon?: React.ReactNode;
  pagination?: {
    enabled: boolean;
    pageSize?: number;
    pageSizeOptions?: number[];
    showPageSize?: boolean;
    showTotal?: boolean;
  };
  sorting?: {
    defaultColumn?: string;
    defaultDirection?: 'asc' | 'desc';
  };
  filtering?: {
    global?: boolean;
    columns?: string[];
  };
  actions?: {
    column?: string;
    render?: (row: T) => React.ReactNode;
  };
  className?: string;
  striped?: boolean;
  hoverable?: boolean;
  bordered?: boolean;
  compact?: boolean;
}

export interface TableState<T = any> {
  sorting: { column: string; direction: 'asc' | 'desc' } | null;
  filters: Record<string, string>;
  pagination: {
    page: number;
    pageSize: number;
    total: number;
  };
  selection: Set<string>;
}

export const DataTable = forwardRef<HTMLTableElement, TableProps>(
  function DataTable({
    columns,
    data,
    keyAccessor,
    sortable = true,
    filterable = true,
    searchable = true,
    selectable = false,
    onRowClick,
    onSelectionChange,
    selectedRows = [],
    loading = false,
    emptyMessage = 'No hay datos disponibles',
    emptyIcon,
    pagination,
    sorting,
    filtering,
    actions,
    className = '',
    striped = true,
    hoverable = true,
    bordered = true,
    compact = false,
  }: TableProps,
  ref
) {
  const effectivePagination = useMemo(
    () => ({
      enabled: true,
      pageSize: 10,
      pageSizeOptions: [10, 20, 50, 100],
      showPageSize: true,
      showTotal: true,
      ...pagination,
    }),
    [pagination]
  );

  const [sortingState, setSortingState] = useState<{ column: string; direction: 'asc' | 'desc' } | null>(
    sorting?.defaultColumn
      ? { column: sorting.defaultColumn, direction: sorting.defaultDirection || 'asc' }
      : null
  );
  const [filters, setFilters] = useState<Record<string, string>>({});
  const [globalSearch, setGlobalSearch] = useState('');
  const [paginationState, setPaginationState] = useState({
    page: 1,
    pageSize: effectivePagination.pageSize || 10,
    total: 0,
  });
  const [selection, setSelection] = useState<Set<string>>(new Set(selectedRows));

  const getRowKey = (row: any) =>
    typeof keyAccessor === 'function' ? keyAccessor(row) : row[keyAccessor];

  const getCellValue = (row: any, column: Column) => {
    if (typeof column.accessor === 'function') {
      return column.accessor(row);
    }
    return row[column.accessor as string];
  };

  // Filtrar datos
  const filteredData = useMemo(() => {
    let result = [...data];

    // Aplicar filtros
    Object.entries(filters).forEach(([filterKey, filterValue]) => {
      if (filterValue) {
        result = result.filter((row) => {
          const value = getCellValue(row, { accessor: filterKey } as Column);
          if (typeof value === 'string') {
            return value.toLowerCase().includes(filterValue.toLowerCase());
          }
          return String(value).toLowerCase().includes(filterValue.toLowerCase());
        });
      }
    });

    // Aplicar búsqueda global
    if (searchable && globalSearch) {
      result = result.filter((row) =>
        columns.some((col) => {
          const value = getCellValue(row, col);
          return String(value).toLowerCase().includes(globalSearch.toLowerCase());
        })
      );
    }

    // Ordenar
    if (sortingState) {
      const { column, direction } = sortingState;
      const columnDef = columns.find((c) => c.key === column);
      if (columnDef && columnDef.sortable !== false) {
        result.sort((a, b) => {
          const aVal = getCellValue(a, columnDef);
          const bVal = getCellValue(b, columnDef);
          const comparison = String(aVal).localeCompare(String(bVal));
          return direction === 'asc' ? comparison : -comparison;
        });
      }
    }

    return result;
  }, [data, filters, globalSearch, sortingState]);

  // Paginación
  const paginatedData = useMemo(() => {
    if (!effectivePagination.enabled) return filteredData;
    const start = (paginationState.page - 1) * paginationState.pageSize;
    return filteredData.slice(start, start + paginationState.pageSize);
  }, [filteredData, effectivePagination.enabled, paginationState]);

  const totalPages = Math.max(1, Math.ceil(filteredData.length / paginationState.pageSize));

  const handleSort = (column: string) => {
    if (!sortable) return;
    setSortingState((prev) => {
      if (prev?.column === column) {
        return { column, direction: prev.direction === 'asc' ? 'desc' : 'asc' };
      }
      return { column, direction: 'asc' };
    });
  };

  const handleFilterChange = (column: string, value: string) => {
    setFilters((prev) => ({
      ...prev,
      [column]: value,
    }));
    setPaginationState((prev) => ({ ...prev, page: 1 }));
  };

  const handlePageChange = (page: number) => {
    setPaginationState((prev) => ({ ...prev, page }));
  };

  const handlePageSizeChange = (pageSize: number) => {
    setPaginationState((prev) => ({ ...prev, pageSize, page: 1 }));
  };

  const handleRowSelection = (rowId: string, selected: boolean) => {
    setSelection((prev) => {
      const next = new Set(prev);
      if (selected) next.add(rowId);
      else next.delete(rowId);
      return next;
    });
  };

  const handleSelectAll = (selected: boolean) => {
    if (selected) {
      setSelection(new Set(paginatedData.map((row) => String(getRowKey(row)))));
    } else {
      setSelection(new Set());
    }
  };

  const renderCell = (row: any, column: Column, rowIndex: number) => {
    const value = getCellValue(row, column);
    if (column.render) {
      return column.render(value, row, rowIndex);
    }
    if (React.isValidElement(value)) {
      return value;
    }
    return String(value ?? '');
  };

  const handleRowClick = (row: any) => {
    if (onRowClick) {
      onRowClick(row);
    }
  };

  const handleRowSelect = (rowId: string, selected: boolean) => {
    setSelection((prev) => {
      const next = new Set(prev);
      if (selected) next.add(rowId);
      else next.delete(rowId);
      return next;
    });
    onSelectionChange?.(
      Array.from(
        selected ? new Set([...selection, rowId]) : new Set([...selection].filter((id) => id !== rowId))
      ).map((id) => data.find((r) => String(getRowKey(r)) === id)).filter(Boolean)
    );
  };

  return (
    <div
      className={cn('w-full overflow-hidden rounded-xl border', className)}
      style={{ backgroundColor: 'var(--color-surface-card)', borderColor: 'var(--color-border)' }}
    >
      {/* Toolbar */}
      {searchable && (
        <div className="flex flex-col sm:flex-row gap-4 p-4 border-b" style={{ borderColor: 'var(--color-border)' }}>
          {searchable && (
            <div className="relative flex-1 max-w-xs">
              <label htmlFor="global-search" className="sr-only">
                Buscar
              </label>
              <div className="relative">
                <Search className="absolute left-3 top-1/2 -translate-y-1/2 w-5 h-5 text-slate-400" />
                <input
                  type="text"
                  placeholder="Buscar..."
                  className="w-full pl-10 pr-4 py-2 text-sm rounded-lg border border-slate-300 dark:border-slate-600 bg-white dark:bg-slate-800 text-slate-900 dark:text-white placeholder:text-slate-400 focus:outline-none focus:ring-2 focus:ring-blue-500 focus:border-transparent"
                  onChange={(e) => setGlobalSearch(e.target.value)}
                />
              </div>
            </div>
          )}
        </div>
      )}

      {/* Table */}
      <div className="overflow-x-auto">
        <table ref={ref} className="w-full" role="grid">
          <thead>
            <tr className="bg-slate-50 dark:bg-slate-800/50">
              {selectable && (
                <th className="px-4 py-3 text-left">
                  <input
                    type="checkbox"
                    checked={selection.size === paginatedData.length && paginatedData.length > 0}
                    onChange={(e) => handleSelectAll(e.target.checked)}
                    className="w-4 h-4 rounded border-slate-300 text-blue-600 focus:ring-blue-500"
                    aria-label="Seleccionar todo"
                  />
                </th>
              )}
              {columns.map((column) => (
                <th
                  key={column.key}
                  scope="col"
                  className={cn(
                    'px-4 py-3 text-left text-xs font-semibold text-slate-500 dark:text-slate-400 uppercase tracking-wider',
                    column.align === 'center' && 'text-center',
                    column.align === 'right' && 'text-right',
                    column.sortable && 'cursor-pointer hover:bg-slate-100 dark:hover:bg-slate-800/50',
                    column.className,
                    column.headerClassName
                  )}
                  style={{ width: column.width, minWidth: column.minWidth, maxWidth: column.maxWidth }}
                  onClick={() => column.sortable && handleSort(column.key)}
                >
                  <div className="flex items-center gap-2">
                    <span>{column.header}</span>
                    {sortingState?.column === column.key && (
                      <span className="inline-flex">
                        {sortingState.direction === 'asc' ? (
                          <ChevronUp className="w-4 h-4 text-blue-600" />
                        ) : (
                          <ChevronDown className="w-4 h-4 text-blue-600" />
                        )}
                      </span>
                    )}
                    {column.filterable && (
                      <button
                        type="button"
                        className="p-1 rounded hover:bg-slate-100 dark:hover:bg-slate-800 transition-colors"
                        aria-label={`Filtrar por ${column.header}`}
                      >
                        <Filter className="w-4 h-4 text-slate-400" />
                      </button>
                    )}
                  </div>
                </th>
              ))}
              {actions?.render && (
                <th className="px-4 py-3 text-right">
                  <span className="text-xs font-semibold text-slate-500 dark:text-slate-400 uppercase tracking-wider">
                    Acciones
                  </span>
                </th>
              )}
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-200 dark:divide-slate-700">
            {loading ? (
              <tr>
                <td colSpan={columns.length + (selectable ? 1 : 0) + (actions?.render ? 1 : 0)} className="px-4 py-12 text-center">
                  <div className="flex flex-col items-center gap-3 text-slate-500">
                    <div className="animate-spin rounded-full h-8 w-8 border-b-2 border-blue-600" />
                    <span className="text-sm">Cargando...</span>
                  </div>
                </td>
              </tr>
            ) : paginatedData.length === 0 ? (
              <tr>
                <td colSpan={columns.length + (selectable ? 1 : 0) + (actions?.render ? 1 : 0)} className="px-4 py-12 text-center">
                  <div className="flex flex-col items-center gap-3 text-slate-500">
                    {emptyIcon || (
                      <svg className="w-12 h-12 text-slate-300" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                        <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.5} d="M9 12h6m-6 4h6m2 5H7a2 2 0 01-2-2V5a2 2 0 012-2h5.586a1 1 0 01.707.293l5.414 5.414a1 1 0 010 1.414l-3 3a1 1 0 01-1.414 0L11 17H7a2 2 0 01-2-2V7a2 2 0 012-2h5.586a1 1 0 01.707.293l5.414 5.414a1 1 0 010 1.414l-3 3a1 1 0 01-1.414 0L11 17H7a2 2 0 01-2-2V7a2 2 0 012-2h5.586a1 1 0 01.707.293l5.414 5.414a1 1 0 010 1.414l-3 3a1 1 0 01-1.414 0L11 17H7a2 2 0 01-2-2V7a2 2 0 012-2h5.586a1 1 0 01.707.293l5.414 5.414a1 1 0 010 1.414l-3 3a1 1 0 01-1.414 0z" />
                      </svg>
                    )}
                    <p className="text-sm font-medium text-slate-700 dark:text-slate-300">
                      {emptyMessage}
                    </p>
                  </div>
                </td>
              </tr>
            ) : (
              paginatedData.map((row, rowIndex) => (
                <tr
                  key={getRowKey(row)}
                  className={cn(
                    'transition-colors',
                    hoverable && 'hover:bg-slate-50 dark:hover:bg-slate-800/50',
                    'cursor-pointer',
                    'transition-colors duration-150'
                  )}
                  onClick={() => handleRowClick(row)}
                >
                  {selectable && (
                    <td className="px-4 py-3">
                      <input
                        type="checkbox"
                        checked={selection.has(getRowKey(row))}
                        onChange={(e) => handleRowSelection(getRowKey(row), e.target.checked)}
                        className="w-4 h-4 rounded border-slate-300 text-blue-600 focus:ring-blue-500"
                        aria-label="Seleccionar fila"
                      />
                    </td>
                  )}
                  {columns.map((column) => (
                    <td
                      key={column.key}
                      className={cn(
                        'px-4 py-3 text-sm',
                        column.align === 'center' && 'text-center',
                        column.align === 'right' && 'text-right',
                        column.cellClassName
                      )}
                      style={{ width: column.width, minWidth: column.minWidth, maxWidth: column.maxWidth }}
                    >
                      {renderCell(row, column, rowIndex)}
                    </td>
                  ))}
                  {actions?.render && (
                    <td className="px-4 py-3 text-right">
                      {actions.render(row)}
                    </td>
                  )}
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>

      {/* Pagination */}
      {effectivePagination.enabled && filteredData.length > 0 && (
        <div
          className="px-4 py-3 border-t flex flex-col sm:flex-row items-center justify-between gap-4"
          style={{ borderColor: 'var(--color-border)', backgroundColor: 'var(--color-surface-card)' }}
        >
          <div className="flex items-center gap-4 flex-wrap">
            <span className="text-sm" style={{ color: 'var(--color-text-secondary)' }}>
              Mostrando {((paginationState.page - 1) * paginationState.pageSize) + 1} a {Math.min(paginationState.page * paginationState.pageSize, filteredData.length)} de {filteredData.length}
            </span>
            {effectivePagination.showPageSize && (
              <select
                value={paginationState.pageSize}
                onChange={(e) => handlePageSizeChange(Number(e.target.value))}
                className="px-3 py-1 text-sm border rounded-lg focus:outline-none"
                style={{
                  backgroundColor: 'var(--color-surface)',
                  borderColor: 'var(--color-border)',
                  color: 'var(--color-text-primary)',
                }}
              >
                {effectivePagination.pageSizeOptions?.map((size) => (
                  <option key={size} value={size}>
                    {size} por página
                  </option>
                ))}
              </select>
            )}
          </div>
          <div className="flex items-center gap-2">
            <button
              onClick={() => handlePageChange(paginationState.page - 1)}
              disabled={paginationState.page === 1}
              className="px-3 py-1.5 text-sm border rounded-lg disabled:opacity-50 disabled:cursor-not-allowed transition-colors"
              style={{ borderColor: 'var(--color-border)', color: 'var(--color-text-primary)' }}
            >
              <ChevronLeft className="w-4 h-4" />
            </button>
            <span className="px-3 py-1.5 text-sm" style={{ color: 'var(--color-text-secondary)' }}>
              Página {paginationState.page} de {totalPages}
            </span>
            <button
              onClick={() => handlePageChange(paginationState.page + 1)}
              disabled={paginationState.page === totalPages}
              className="px-3 py-1.5 text-sm border rounded-lg disabled:opacity-50 disabled:cursor-not-allowed transition-colors"
              style={{ borderColor: 'var(--color-border)', color: 'var(--color-text-primary)' }}
            >
              <ChevronRight className="w-4 h-4" />
            </button>
          </div>
        </div>
      )}
    </div>
  );
}
);

DataTable.displayName = 'DataTable';

export default DataTable;