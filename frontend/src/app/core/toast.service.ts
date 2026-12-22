import { Injectable, inject } from '@angular/core';
import { MatSnackBar } from '@angular/material/snack-bar';

@Injectable({ providedIn: 'root' })
export class ToastService {
  private readonly snack = inject(MatSnackBar);

  success(message: string): void {
    this.snack.open(message, 'Dismiss', { duration: 4000, panelClass: 'ff-snack-success', horizontalPosition: 'right', verticalPosition: 'top' });
  }

  error(message: string): void {
    this.snack.open(message, 'Dismiss', { duration: 6000, panelClass: 'ff-snack-error', horizontalPosition: 'right', verticalPosition: 'top' });
  }

  info(message: string): void {
    this.snack.open(message, 'Dismiss', { duration: 4000, horizontalPosition: 'right', verticalPosition: 'top' });
  }

  apiError(error: unknown, fallback = 'Something went wrong'): void {
    const message =
      (error as { error?: { error?: { message?: string } } })?.error?.error?.message ??
      (error as { message?: string })?.message ??
      fallback;
    this.error(message);
  }
}
