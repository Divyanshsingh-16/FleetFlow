import { NgTemplateOutlet } from '@angular/common';
import { Component, TemplateRef, input } from '@angular/core';
import { EmptyStateComponent } from './empty-state';

export interface TableColumn {
  key: string;
  label: string;
  align?: 'left' | 'right' | 'center';
  width?: string;
}

export interface TableCellContext<T> {
  $implicit: T;
  value: unknown;
  column: TableColumn;
}

@Component({
  selector: 'app-data-table',
  imports: [NgTemplateOutlet, EmptyStateComponent],
  template: `
    <div class="overflow-x-auto">
      <table class="ff-table">
        <thead>
          <tr>
            @for (column of columns(); track column.key) {
              <th [style.width]="column.width" [class.text-right]="column.align === 'right'" [class.text-center]="column.align === 'center'">
                {{ column.label }}
              </th>
            }
            @if (actions()) {
              <th class="text-right">Actions</th>
            }
          </tr>
        </thead>
        <tbody>
          @if (loading()) {
            @for (row of [1, 2, 3, 4]; track row) {
              <tr>
                @for (column of columns(); track column.key) {
                  <td><div class="h-3 w-24 animate-pulse rounded bg-slate-200"></div></td>
                }
                @if (actions()) {
                  <td></td>
                }
              </tr>
            }
          } @else {
            @for (row of rows(); track keyOf(row)) {
              <tr>
                @for (column of columns(); track column.key) {
                  <td [class.text-right]="column.align === 'right'" [class.text-center]="column.align === 'center'">
                    @if (cell()) {
                      <ng-container *ngTemplateOutlet="cell()!; context: { $implicit: row, value: valueOf(row, column.key), column }" />
                    } @else {
                      {{ valueOf(row, column.key) }}
                    }
                  </td>
                }
                @if (actions()) {
                  <td class="text-right">
                    <ng-container *ngTemplateOutlet="actions()!; context: { $implicit: row }" />
                  </td>
                }
              </tr>
            } @empty {
              <tr>
                <td [attr.colspan]="columns().length + (actions() ? 1 : 0)">
                  <app-empty-state [title]="emptyTitle()" [message]="emptyMessage()" icon="folder_open" />
                </td>
              </tr>
            }
          }
        </tbody>
      </table>
    </div>
  `,
})
export class DataTableComponent<T extends object = Record<string, unknown>> {
  columns = input.required<TableColumn[]>();
  rows = input.required<T[]>();
  loading = input(false);
  rowKey = input('id');
  cell = input<TemplateRef<TableCellContext<T>> | null>(null);
  actions = input<TemplateRef<{ $implicit: T }> | null>(null);
  emptyTitle = input('No records found');
  emptyMessage = input('Try adjusting your filters or create a new record.');

  keyOf(row: T): unknown {
    return (row as Record<string, unknown>)[this.rowKey()] ?? row;
  }

  valueOf(row: T, key: string): unknown {
    return (row as Record<string, unknown>)[key];
  }
}
