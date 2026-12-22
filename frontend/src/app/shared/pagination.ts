import { Component, input, output } from '@angular/core';

@Component({
  selector: 'app-pagination',
  template: `
    <div class="flex flex-col items-center justify-between gap-3 border-t border-slate-100 px-4 py-3 text-xs text-slate-500 sm:flex-row">
      <div class="flex items-center gap-3">
        <span>{{ total() }} result{{ total() === 1 ? '' : 's' }}</span>
        <label class="flex items-center gap-1">
          <span>Rows</span>
          <select class="rounded border border-slate-300 bg-white px-1.5 py-1 text-xs" [value]="pageSize()" (change)="pageSizeChange.emit(+($any($event.target).value))">
            @for (size of sizes; track size) {
              <option [value]="size">{{ size }}</option>
            }
          </select>
        </label>
      </div>
      <div class="flex items-center gap-2">
        <button class="ff-btn-secondary !px-2 !py-1" type="button" [disabled]="page() <= 1" (click)="pageChange.emit(page() - 1)">
          <span class="material-symbols-outlined !text-[16px]">chevron_left</span>
        </button>
        <span>Page {{ page() }} of {{ pages() || 1 }}</span>
        <button class="ff-btn-secondary !px-2 !py-1" type="button" [disabled]="page() >= pages()" (click)="pageChange.emit(page() + 1)">
          <span class="material-symbols-outlined !text-[16px]">chevron_right</span>
        </button>
      </div>
    </div>
  `,
})
export class PaginationComponent {
  page = input.required<number>();
  pages = input.required<number>();
  total = input.required<number>();
  pageSize = input.required<number>();
  pageChange = output<number>();
  pageSizeChange = output<number>();
  readonly sizes = [10, 20, 50, 100];
}
