/**
 * Design System - Main Export
 * Sistema de diseño unificado para SCGV
 */

// Tokens
export * from './tokens';

// Components
export { Button } from './components/Button';
export type { ButtonProps } from './components/Button';

export { Card, CardHeader, CardContent, CardFooter } from './components/Card';
export type { CardProps, CardHeaderProps, CardContentProps, CardFooterProps } from './components/Card';

export { Input } from './components/Input';
export type { InputProps } from './components/Input';

export { Badge } from './components/Badge';
export type { BadgeProps } from './components/Badge';

export { Modal } from './components/Modal';
export type { ModalProps } from './components/Modal';

export { Select } from './components/Select';
export type { SelectProps, SelectOption } from './components/Select';

export { DataTable } from './components/Table';
export type { DataTableProps, Column, TableProps } from './components/Table';

// Patterns
export { useDataTable } from './patterns/DataTable';
export type { UseDataTableOptions, UseDataTableReturn } from './patterns/DataTable';

// Hooks
export { useTable } from './hooks/useTable';
export type { UseTableOptions, UseTableReturn } from './hooks/useTable';

// Utils
export { cn } from '../utils/cn';