
import { Component, OnInit, TemplateRef, ViewChild, computed, inject, signal } from '@angular/core';
import { FormBuilder, ReactiveFormsModule, Validators } from '@angular/forms';
import { MatDialog, MatDialogModule } from '@angular/material/dialog';
import { ApiService } from '../../core/api.service';
import { AuthService } from '../../core/auth.service';
import { ConfirmService } from '../../core/confirm.service';
import { Permission, Role } from '../../core/models';
import { ToastService } from '../../core/toast.service';
import { PageHeaderComponent } from '../../shared/page-header';

@Component({
  selector: 'app-roles-page',
  imports: [ReactiveFormsModule, MatDialogModule, PageHeaderComponent],
  templateUrl: './roles-page.html',
})
export class RolesPageComponent implements OnInit {
  private readonly api = inject(ApiService);
  private readonly toast = inject(ToastService);
  private readonly dialog = inject(MatDialog);
  private readonly confirm = inject(ConfirmService);
  private readonly fb = inject(FormBuilder);
  readonly auth = inject(AuthService);

  @ViewChild('roleForm') formTemplate!: TemplateRef<unknown>;

  readonly roles = signal<Role[]>([]);
  readonly permissions = signal<Permission[]>([]);
  readonly saving = signal(false);
  readonly editing = signal<Role | null>(null);
  readonly selected = signal<Set<string>>(new Set());

  readonly groups = computed(() => {
    const grouped = new Map<string, Permission[]>();
    for (const permission of this.permissions()) {
      const prefix = permission.code.split(':')[0];
      const rows = grouped.get(prefix) ?? [];
      rows.push(permission);
      grouped.set(prefix, rows);
    }
    return [...grouped.entries()].sort((a, b) => a[0].localeCompare(b[0]));
  });

  readonly form = this.fb.nonNullable.group({
    code: ['', [Validators.required, Validators.pattern('^[a-z0-9_]+$')]],
    name: ['', Validators.required],
    description: [''],
  });

  ngOnInit(): void {
    this.load();
    this.api.get<Permission[]>('/roles/permissions').subscribe({ next: (permissions) => this.permissions.set(permissions), error: () => undefined });
  }

  load(): void {
    this.api.get<Role[]>('/roles').subscribe({
      next: (roles) => this.roles.set(roles),
      error: (error) => this.toast.apiError(error, 'Could not load roles'),
    });
  }

  openCreate(): void {
    this.editing.set(null);
    this.selected.set(new Set());
    this.form.reset({ code: '', name: '', description: '' });
    this.form.controls.code.enable();
    this.dialog.open(this.formTemplate, { width: '640px', maxWidth: '95vw' });
  }

  openEdit(role: Role): void {
    if (role.is_system) return;
    this.editing.set(role);
    this.selected.set(new Set(role.permissions));
    this.form.reset({ code: role.code, name: role.name, description: role.description ?? '' });
    this.form.controls.code.disable();
    this.dialog.open(this.formTemplate, { width: '640px', maxWidth: '95vw' });
  }

  toggle(code: string): void {
    const next = new Set(this.selected());
    next.has(code) ? next.delete(code) : next.add(code);
    this.selected.set(next);
  }

  toggleGroup(codes: string[]): void {
    const allSelected = codes.every((code) => this.selected().has(code));
    const next = new Set(this.selected());
    codes.forEach((code) => (allSelected ? next.delete(code) : next.add(code)));
    this.selected.set(next);
  }

  save(): void {
    if (this.form.invalid) {
      this.form.markAllAsTouched();
      return;
    }
    this.saving.set(true);
    const role = this.editing();
    const payload = { ...this.form.getRawValue(), permission_codes: [...this.selected()] };
    const request = role ? this.api.patch<Role>(`/roles/${role.id}`, payload) : this.api.post<Role>('/roles', payload);
    request.subscribe({
      next: () => {
        this.saving.set(false);
        this.dialog.closeAll();
        this.toast.success(role ? 'Role updated' : 'Role created');
        this.load();
      },
      error: (error) => {
        this.saving.set(false);
        this.toast.apiError(error, 'Could not save role');
      },
    });
  }

  remove(role: Role): void {
    this.confirm.confirm({ title: 'Delete role', message: `Delete the ${role.name} role? Users keep their other roles.`, confirmLabel: 'Delete', danger: true }).subscribe((ok) => {
      if (!ok) return;
      this.api.delete(`/roles/${role.id}`).subscribe({
        next: () => {
          this.toast.success('Role deleted');
          this.load();
        },
        error: (error) => this.toast.apiError(error),
      });
    });
  }

  isSelected(code: string): boolean {
    return this.selected().has(code);
  }

  groupSelected(codes: string[]): boolean {
    return codes.every((code) => this.selected().has(code));
  }

  closeDialog(): void {
    this.dialog.closeAll();
  }
}
