
import { Component, OnInit, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { ApiService } from '../../core/api.service';
import { AuditLog, Page } from '../../core/models';
import { ToastService } from '../../core/toast.service';
import { DataTableComponent, TableColumn } from '../../shared/data-table';
import { PageHeaderComponent } from '../../shared/page-header';
import { PaginationComponent } from '../../shared/pagination';

@Component({
  selector: 'app-audit-logs-page',
  imports: [FormsModule, DataTableComponent, PageHeaderComponent, PaginationComponent],
  template: `
    <app-page-header title="Audit Logs" subtitle="Security-relevant actions performed in your company.">
      <button class="ff-btn-secondary" type="button" (click)="load()"><span class="material-symbols-outlined !text-[18px]">refresh</span> Refresh</button>
    </app-page-header>

    <div class="ff-card overflow-hidden">
      <div class="flex flex-wrap items-center gap-2 border-b border-slate-100 p-3">
        <input class="ff-input !w-auto min-w-[180px]" placeholder="Filter by action (e.g. vehicle.create)" [(ngModel)]="action" (change)="page.set(1); load()" />
        <input class="ff-input !w-auto min-w-[160px]" placeholder="Entity type (e.g. trip)" [(ngModel)]="entityType" (change)="page.set(1); load()" />
        <button class="ff-btn-secondary" type="button" (click)="action = ''; entityType = ''; page.set(1); load()">Reset</button>
      </div>
      <app-data-table [columns]="columns" [rows]="$any(rows())" [loading]="loading()" emptyTitle="No audit entries" emptyMessage="Actions performed by your team will appear here." />
      <app-pagination [page]="page()" [pages]="pages()" [total]="total()" [pageSize]="pageSize()" (pageChange)="page.set($event); load()" (pageSizeChange)="pageSize.set($event); page.set(1); load()" />
    </div>
  `,
})
export class AuditLogsPageComponent implements OnInit {
  private readonly api = inject(ApiService);
  private readonly toast = inject(ToastService);

  action = '';
  entityType = '';
  readonly rows = signal<AuditLog[]>([]);
  readonly loading = signal(false);
  readonly page = signal(1);
  readonly pageSize = signal(20);
  readonly total = signal(0);
  readonly pages = signal(0);

  readonly columns: TableColumn[] = [
    { key: 'action', label: 'Action' },
    { key: 'entity_type', label: 'Entity' },
    { key: 'entity_id', label: 'Entity id' },
    { key: 'actor_user_id', label: 'Actor' },
    { key: 'request_id', label: 'Request id' },
    { key: 'created_at', label: 'When' },
  ];

  ngOnInit(): void {
    this.load();
  }

  load(): void {
    this.loading.set(true);
    this.api
      .get<Page<AuditLog>>('/audit-logs', {
        page: this.page(), page_size: this.pageSize(),
        action: this.action || undefined, entity_type: this.entityType || undefined,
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
          this.toast.apiError(error, 'Could not load audit logs');
        },
      });
  }
}
