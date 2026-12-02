import Swal, { type SweetAlertOptions } from 'sweetalert2';

function getThemeColors() {
  if (typeof window === 'undefined') {
    return {
      background: '#ffffff',
      color: '#0f172a',
      confirmButtonColor: '#1e3a8a',
      cancelButtonColor: '#64748b',
    };
  }
  const style = getComputedStyle(document.documentElement);
  return {
    background: style.getPropertyValue('--color-surface-card').trim() || '#ffffff',
    color: style.getPropertyValue('--color-text-primary').trim() || '#0f172a',
    confirmButtonColor: style.getPropertyValue('--color-primary').trim() || '#1e3a8a',
    cancelButtonColor: style.getPropertyValue('--color-text-tertiary').trim() || '#64748b',
  };
}

function baseSwal(options: SweetAlertOptions) {
  const theme = getThemeColors();
  return Swal.fire({
    background: theme.background,
    color: theme.color,
    confirmButtonColor: theme.confirmButtonColor,
    cancelButtonColor: theme.cancelButtonColor,
    confirmButtonText: 'Aceptar',
    ...options,
  });
}

export function swalSuccess(title: string, text?: string) {
  return baseSwal({ icon: 'success', title, text, timer: 2400, showConfirmButton: false });
}

export function swalError(title: string, text?: string) {
  return baseSwal({ icon: 'error', title, text });
}

export function swalWarning(title: string, text?: string) {
  return baseSwal({ icon: 'warning', title, text });
}

export async function swalConfirm(
  title: string,
  text: string,
  confirmButtonText = 'Confirmar',
  icon: 'warning' | 'question' | 'info' = 'question'
): Promise<boolean> {
  const res = await baseSwal({
    icon,
    title,
    text,
    showCancelButton: true,
    confirmButtonText,
    cancelButtonText: 'Cancelar',
    reverseButtons: true,
  });
  return Boolean(res.isConfirmed);
}

export function swalToast(title: string, icon: 'success' | 'error' | 'info' | 'warning' = 'success') {
  const theme = getThemeColors();
  return Swal.fire({
    toast: true,
    position: 'top-end',
    icon,
    title,
    showConfirmButton: false,
    timer: 3000,
    timerProgressBar: true,
    background: theme.background,
    color: theme.color,
  });
}
