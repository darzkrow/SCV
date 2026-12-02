import React, { useState, useMemo, useCallback } from 'react';
import { DataTable, Column } from '../components/Table';

export interface UseDataTableOptions<T> {
  columns: Column<T>[];
  data: T[];
  keyAccessor: string | ((row: T) => string);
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

export function useDataTable<T = any>(options: UseDataTableOptions<T>) {
  const {
    columns,
    data,
    keyAccessor,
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
    className,
    striped = true,
    hoverable = true,
    bordered = true,
    compact = false,
  } = options;

  return {
    columns,
    data,
    keyAccessor,
    onRowClick,
    onSelectionChange,
    selectedRows,
    loading,
    emptyMessage,
    emptyIcon,
    pagination,
    sorting,
    filtering,
    actions,
    className,
    striped,
    hoverable,
    bordered,
    compact,
  };
}

export interface UseDataTableReturn<T> {
  columns: Column<T>[];
  data: T[];
  keyAccessor: string | ((row: T) => string);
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

export default useDataTable;