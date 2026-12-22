import { TestBed } from '@angular/core/testing';
import { DataTableComponent, TableColumn } from './data-table';
import { StatusBadgeComponent } from './status-badge';

describe('StatusBadgeComponent', () => {
  it('renders a human readable label and a tone class', () => {
    const fixture = TestBed.createComponent(StatusBadgeComponent);
    fixture.componentRef.setInput('status', 'in_transit');
    fixture.detectChanges();
    const element = fixture.nativeElement as HTMLElement;
    expect(element.textContent).toContain('In Transit');
    expect(element.querySelector('span')?.className).toContain('text-indigo-700');
  });

  it('falls back to a neutral tone for unknown statuses', () => {
    const fixture = TestBed.createComponent(StatusBadgeComponent);
    fixture.componentRef.setInput('status', 'something_unknown');
    fixture.detectChanges();
    expect((fixture.nativeElement as HTMLElement).textContent).toContain('Something Unknown');
  });
});

describe('DataTableComponent', () => {
  const columns: TableColumn[] = [
    { key: 'name', label: 'Name' },
    { key: 'status', label: 'Status' },
  ];

  it('renders one row per record', () => {
    const fixture = TestBed.createComponent(DataTableComponent);
    fixture.componentRef.setInput('columns', columns);
    fixture.componentRef.setInput('rows', [
      { id: '1', name: 'Alpha', status: 'active' },
      { id: '2', name: 'Beta', status: 'inactive' },
    ]);
    fixture.detectChanges();
    const rows = (fixture.nativeElement as HTMLElement).querySelectorAll('tbody tr');
    expect(rows.length).toBe(2);
    expect(rows[0].textContent).toContain('Alpha');
  });

  it('shows the empty state when there are no rows', () => {
    const fixture = TestBed.createComponent(DataTableComponent);
    fixture.componentRef.setInput('columns', columns);
    fixture.componentRef.setInput('rows', []);
    fixture.componentRef.setInput('emptyTitle', 'Nothing found');
    fixture.detectChanges();
    expect((fixture.nativeElement as HTMLElement).textContent).toContain('Nothing found');
  });
});
