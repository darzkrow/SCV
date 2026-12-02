import { useState, useMemo, useCallback } from 'react';

export interface UseTableOptions<T> {
  data: T[];
  keyAccessor: string | ((row: T) => string);
  pagination?: {
    enabled: boolean;
    pageSize?: number;
    pageSizeOptions?: number[];
  };
  sorting?: {
    defaultColumn?: string;
    defaultDirection?: 'asc' | 'desc';
  };
  filtering?: {
    global?: boolean;
    columns?: string[];
  };
}

export interface UseTableReturn<T> {
  // Datos procesados
  filteredData: T[];
  paginatedData: T[];
  totalPages: number;

  // Estado
  sorting: { column: string; direction: 'asc' | 'desc' } | null;
  filters: Record<string, string>;
  globalSearch: string;
  pagination: { page: number; pageSize: number; total: number };
  selection: Set<string>;

  // Acciones
  setSorting: (column: string) => void;
  setFilter: (column: string, value: string) => void;
  setGlobalSearch: (value: string) => void;
  setPage: (page: number) => void;
  setPageSize: (pageSize: number) => void;
  toggleSelection: (id: string, selected: boolean) => void;
  selectAll: (selected: boolean) => void;
  clearSelection: () => void;
  clearFilters: () => void;
  resetPagination: () => void;
}

export function useTable<T extends Record<string, any>>(
  data: T[],
  options: UseTableOptions<T>
) {
  const {
    keyAccessor,
    pagination = { enabled: true, pageSize: 10, pageSizeOptions: [10, 20, 50, 100] },
    sorting,
    filtering = { global: true, columns: [] },
  } = options;

  // Estado
  const [sortingState, setSortingState] = useState<{ column: string; direction: 'asc' | 'desc' } | null>(
    options.sorting?.defaultColumn
      ? { column: options.sorting.defaultColumn, direction: options.sorting.defaultDirection || 'asc' }
      : null
  );
  const [filters, setFilters] = useState<Record<string, string>>({});
  const [globalSearch, setGlobalSearch] = useState('');
  const [paginationState, setPaginationState] = useState({
    page: 1,
    pageSize: pagination?.pageSize || 10,
    total: 0,
  });
  const [selection, setSelection] = useState<Set<string>>(new Set());

  // Función para obtener la clave única de una fila
  const getRowKey = useCallback((row: any) => {
    if (typeof keyAccessor === 'function') {
      return keyAccessor(row);
    }
    return row[keyAccessor];
  }, [keyAccessor]);

  // Filtrar datos
  const filteredData = useMemo(() => {
    let result = [...data];

    // Aplicar filtros de columna
    Object.entries(filters).forEach(([key, value]) => {
      if (value) {
        result = result.filter((row) => {
          const val = row[key];
          return String(val).toLowerCase().includes(value.toLowerCase());
        });
      }
    });

    // Búsqueda global
    if (globalSearch) {
      result = result.filter((row) =>
        Object.values(row).some((val) =>
          String(val).toLowerCase().includes(globalSearch.toLowerCase())
        )
      );
    }

    // Ordenamiento
    if (sortingState) {
      const { column, direction } = sortingState;
      result.sort((a, b) => {
        const aVal = a[column];
        const bVal = b[column];
        const comparison = String(aVal).localeCompare(String(bVal));
        return direction === 'asc' ? comparison : -comparison;
      });
    }

    return result;
  }, [data, filters, globalSearch, sortingState]);

  // Paginación
  const paginatedData = useMemo(() => {
    if (!pagination?.enabled) return filteredData;
    const start = (paginationState.page - 1) * paginationState.pageSize;
    return filteredData.slice(start, start + paginationState.pageSize);
  }, [filteredData, pagination, paginationState]);

  const totalPages = Math.ceil(filteredData.length / (pagination.pageSize || 10));

  // Acciones
  const handleSort = useCallback((column: string) => {
    setSortingState((prev) => {
      if (prev?.column === column) {
        return { column, direction: prev.direction === 'asc' ? 'desc' : 'asc' };
      }
      return { column, direction: 'asc' };
    });
  }, []);

  const setFilter = useCallback((column: string, value: string) => {
    setFilters((prev) => ({ ...prev, [column]: value }));
    setPaginationState((prev) => ({ ...prev, page: 1 }));
  }, []);

  const setGlobalSearchValue = useCallback((value: string) => {
    setGlobalSearch(value);
    setPaginationState((prev) => ({ ...prev, page: 1 }));
  }, []);

  const setPage = useCallback((page: number) => {
    setPaginationState((prev) => ({ ...prev, page }));
  }, []);

  const setPageSize = useCallback((pageSize: number) => {
    setPaginationState((prev) => ({ ...prev, pageSize, page: 1 }));
  }, []);

  const toggleSelection = useCallback((id: string, selected: boolean) => {
    setSelection((prev) => {
      const next = new Set(prev);
      if (selected) next.add(id);
      else next.delete(id);
      return next;
    });
  }, []);

  const selectAll = useCallback((selected: boolean) => {
    if (selected) {
      setSelection(new Set(paginatedData.map(getRowKey)));
    } else {
      setSelection(new Set());
    }
  }, [paginatedData, getRowKey]);

  const clearSelection = useCallback(() => {
    setSelection(new Set());
  }, []);

  const clearFilters = useCallback(() => {
    setFilters({});
    setGlobalSearch('');
    setPaginationState((prev) => ({ ...prev, page: 1 }));
  }, []);

  const resetPagination = useCallback(() => {
    setPaginationState((prev) => ({ ...prev, page: 1 }));
  }, []);

  return {
    // Datos
    filteredData,
    paginatedData,
    totalPages: Math.ceil(filteredData.length / (pagination.pageSize || 10)),

    // Estado
    sorting: sortingState,
    filters,
    globalSearch,
    pagination: paginationState,
    selection,

    // Acciones
    setSorting: handleSort,
    setFilter,
    setGlobalSearch: setGlobalSearchValue,
    setPage,
    setPageSize,
    toggleSelection,
    selectAll,
    clearSelection,
    clearFilters,
    resetPagination,
  };
}

export default useTable;