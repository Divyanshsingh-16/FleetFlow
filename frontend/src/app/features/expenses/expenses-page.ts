import { CurrencyPipe } from '@angular/common';
import { Component, ElementRef, OnInit, TemplateRef, ViewChild, inject, signal } from '@angular/core';
import { FormBuilder, ReactiveFormsModule, Validators } from '@angular/forms';
import { MatDialog, MatDialogModule } from '@angular/material/dialog';
import { ApiService } from '../../core/api.service';
import { AuthService } from '../../core/auth.service';
import { ConfirmService } from '../../core/confirm.service';
import { Expense, Page } from '../../core/models';
import { ReferenceDataService } from '../../core/reference-data.service';
import { ToastService } from '../../core/toast.service';
import { ChartComponent } from '../../shared/chart';
import { DataTableComponent, TableColumn } from '../../shared/data-table';
import { PageHeaderComponent } from '../../shared/page-header';
import { PaginationComponent } from '../../shared/pagination';
import { StatusBadgeComponent } from '../../shared/status-badge';

@Component({
  selector: 'app-expenses-page',
  imports: [ReactiveFormsModule, MatDialogModule, CurrencyPipe, DataTableComponent, PageHeaderComponent, PaginationComponent, StatusBadgeComponent, ChartComponent],
  templateUrl: './expenses-page.html',
})
export class ExpensesPageComponent implements OnInit {
  private readonly api = inject(ApiService);
  private readonly toast = inject(ToastService);
  private readonly dialog = inject(MatDialog);
  private readonly confirm = inject(ConfirmService);
  private readonly fb = inject(FormBuilder);
  readonly auth = inject(AuthService);
  readonly refs = inject(ReferenceDataService);

  @ViewChild('expenseForm') formTemplate!: TemplateRef<unknown>;
  @ViewChild('receiptInput') receiptInput!: ElementRef<HTMLInputElement>;

  readonly rows = signal<Expense[]>([]);
  readonly loading = signal(false);
  readonly saving = signal(false);
  readonly page = signal(1);
  readonly pageSize = signal(20);
  readonly total = signal(0);
  readonly pages = signal(0);
  readonly statusFilter = signal('');
  readonly categoryFilter = signal('');
  readonly chart = signal<{ labels: string[]; datasets: { data: number[]; backgroundColor: string[]; borderWidth: number }[] }>({ labels: [], datasets: [] });
  private receiptExpenseId: string | null = null;

  readonly categories = ['fuel', 'maintenance', 'tolls', 'driver_allowance', 'parking', 'insurance', 'permits', 'other'];

  readonly columns: TableColumn[] = [
    { key: 'incurred_on', label: 'Date' },
    { key: 'category', label: 'Category' },
    { key: 'description', label: 'Description' },
    { key: 'amount', label: 'Amount', align: 'right' },
    { key: 'status', label: 'Status' },
    { key: 'receipt_path', label: 'Receipt' },
  ];

  readonly form = this.fb.nonNullable.group({
    category: ['other', Validators.required],
    amount: [0, [Validators.required, Validators.min(0.01)]],
    incurred_on: [new Date().toISOString().slice(0, 10), Validators.required],
    vehicle_id: [''],
    trip_id: [''],
    description: [''],
  });

  ngOnInit(): void {
    this.refs.load();
    this.load();
    this.loadChart();
  }

  load(): void {
    this.loading.set(true);
    this.api
      .get<Page<Expense>>('/expenses', {
        page: this.page(), page_size: this.pageSize(),
        status: this.statusFilter() || undefined, category: this.categoryFilter() || undefined,
      })
      .subscribe({
        next: (result) => {
          this.rows.set(result.items);
          this.total.set(result.total);
          this.pages.set(result.pages);
          this.loading.set(false);
        },
        error: (error) => {
          this.loading.set(false);
          this.toast.apiError(error, 'Could not load expenses');
        },
      });
  }

  loadChart(): void {
    this.api.get<{ category: string; amount: number }[]>('/expenses/category-totals').subscribe({
      next: (rows) => {
        const palette = ['#2563eb', '#10b981', '#f59e0b', '#ef4444', '#8b5cf6', '#06b6d4', '#ec4899', '#64748b'];
        this.chart.set({
          labels: rows.map((r) => r.category.replaceAll('_', ' ')),
          datasets: [{ data: rows.map((r) => r.amount), backgroundColor: rows.map((_, i) => palette[i % palette.length]), borderWidth: 0 }],
        });
      },
    });
  }

  openCreate(): void {
    this.form.reset({ category: 'other', incurred_on: new Date().toISOString().slice(0, 10), amount: 0 });
    this.dialog.open(this.formTemplate, { width: '600px', maxWidth: '95vw' });
  }

  save(): void {
    if (this.form.invalid) {
      this.form.markAllAsTouched();
      return;
    }
    this.saving.set(true);
    const value = this.form.getRawValue() as Record<string, unknown>;
    if (!value['vehicle_id']) value['vehicle_id'] = null;
    if (!value['trip_id']) value['trip_id'] = null;
    this.api.post('/expenses', value).subscribe({
      next: () => {
        this.saving.set(false);
        this.dialog.closeAll();
        this.toast.success('Expense submitted for approval');
        this.load();
      },
      error: (error) => {
        this.saving.set(false);
        this.toast.apiError(error, 'Could not create expense');
      },
    });
  }

  decide(expense: Expense, decision: 'approved' | 'rejected'): void {
    const apply = () => {
      this.api.post(`/expenses/${expense.id}/decision`, { decision }).subscribe({
        next: () => {
          this.toast.success(`Expense ${decision}`);
          this.load();
          this.loadChart();
        },
        error: (error) => this.toast.apiError(error),
      });
    };
    if (decision === 'approved') {
      apply();
      return;
    }
    this.confirm.confirm({ title: 'Reject expense', message: 'Reject this expense? It will no longer count toward totals.', confirmLabel: 'Reject', danger: true }).subscribe((ok) => ok && apply());
  }

  pickReceipt(expense: Expense): void {
    this.receiptExpenseId = expense.id;
    this.receiptInput.nativeElement.value = '';
    this.receiptInput.nativeElement.click();
  }

  onReceiptSelected(event: Event): void {
    const file = (event.target as HTMLInputElement).files?.[0];
    if (!file || !this.receiptExpenseId) return;
    const form = new FormData();
    form.append('file', file);
    this.api.upload(`/expenses/${this.receiptExpenseId}/receipt`, form).subscribe({
      next: () => {
        this.toast.success('Receipt attached');
        this.load();
      },
      error: (error) => this.toast.apiError(error, 'Could not upload receipt'),
    });
  }

  vehicleLabel(vehicleId?: string | null): string {
    if (!vehicleId) return '–';
    return this.refs.vehicles().find((v) => v.id === vehicleId)?.registration_number ?? vehicleId.slice(0, 8);
  }

  closeDialog(): void {
    this.dialog.closeAll();
  }
}
