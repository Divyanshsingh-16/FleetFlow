import { DatePipe } from '@angular/common';
import { Component, OnInit, TemplateRef, ViewChild, inject, signal } from '@angular/core';
import { FormBuilder, ReactiveFormsModule, Validators } from '@angular/forms';
import { MatDialog, MatDialogModule } from '@angular/material/dialog';
import { ApiService } from '../../core/api.service';
import { AuthService } from '../../core/auth.service';
import { ConfirmService } from '../../core/confirm.service';
import { Membership, Role } from '../../core/models';
import { ToastService } from '../../core/toast.service';
import { DataTableComponent, TableColumn } from '../../shared/data-table';
import { PageHeaderComponent } from '../../shared/page-header';
import { StatusBadgeComponent } from '../../shared/status-badge';

@Component({
  selector: 'app-users-page',
  imports: [ReactiveFormsModule, MatDialogModule, DatePipe, DataTableComponent, PageHeaderComponent, StatusBadgeComponent],
  templateUrl: './users-page.html',
})
export class UsersPageComponent implements OnInit {
  private readonly api = inject(ApiService);
  private readonly toast = inject(ToastService);
  private readonly dialog = inject(MatDialog);
  private readonly confirm = inject(ConfirmService);
  private readonly fb = inject(FormBuilder);
  readonly auth = inject(AuthService);

  @ViewChild('inviteDialog') inviteTemplate!: TemplateRef<unknown>;
  @ViewChild('editDialog') editTemplate!: TemplateRef<unknown>;
  @ViewChild('cellTemplate') cellTemplate!: TemplateRef<never>;
  @ViewChild('actionTemplate') actionTemplate!: TemplateRef<never>;

  readonly rows = signal<Membership[]>([]);
  readonly roles = signal<Role[]>([]);
  readonly loading = signal(false);
  readonly saving = signal(false);
  readonly lastInvite = signal<{ email: string; activation_token?: string | null } | null>(null);
  readonly editing = signal<Membership | null>(null);

  readonly columns: TableColumn[] = [
    { key: 'user', label: 'User' },
    { key: 'roles', label: 'Roles' },
    { key: 'status', label: 'Status' },
    { key: 'created_at', label: 'Joined' },
  ];

  readonly inviteForm = this.fb.nonNullable.group({
    email: ['', [Validators.required, Validators.email]],
    full_name: ['', Validators.required],
    phone: [''],
    role_codes: [['dispatcher'] as string[]],
  });

  readonly editForm = this.fb.nonNullable.group({
    full_name: [''],
    phone: [''],
    is_active: [true],
    role_codes: [[] as string[]],
  });

  ngOnInit(): void {
    this.load();
    this.api.get<Role[]>('/roles').subscribe({ next: (roles) => this.roles.set(roles), error: () => undefined });
  }

  load(): void {
    this.loading.set(true);
    this.api.get<Membership[]>('/users').subscribe({
      next: (rows) => {
        this.rows.set(rows);
        this.loading.set(false);
      },
      error: (error) => {
        this.loading.set(false);
        this.toast.apiError(error, 'Could not load users');
      },
    });
  }

  assignableRoles(): Role[] {
    return this.roles().filter((role) => role.code !== 'super_admin');
  }

  toggleRole(form: 'invite' | 'edit', code: string): void {
    const control = form === 'invite' ? this.inviteForm.controls.role_codes : this.editForm.controls.role_codes;
    const current = new Set(control.value);
    current.has(code) ? current.delete(code) : current.add(code);
    control.setValue([...current]);
  }

  openInvite(): void {
    this.inviteForm.reset({ role_codes: ['dispatcher'] });
    this.lastInvite.set(null);
    this.dialog.open(this.inviteTemplate, { width: '560px', maxWidth: '95vw' });
  }

  invite(): void {
    if (this.inviteForm.invalid) return;
    this.saving.set(true);
    this.api.post<{ id: string; activation_token?: string | null; email_sent: boolean }>('/users/invite', this.inviteForm.getRawValue()).subscribe({
      next: (result) => {
        this.saving.set(false);
        this.dialog.closeAll();
        this.toast.success('User invited');
        this.lastInvite.set({ email: this.inviteForm.controls.email.value, activation_token: result.activation_token });
        this.load();
      },
      error: (error) => {
        this.saving.set(false);
        this.toast.apiError(error, 'Could not invite user');
      },
    });
  }

  openEdit(membership: Membership): void {
    this.editing.set(membership);
    this.editForm.reset({
      full_name: membership.user.full_name,
      phone: membership.user.phone ?? '',
      is_active: membership.user.is_active,
      role_codes: membership.roles.map((role) => role.code),
    });
    this.dialog.open(this.editTemplate, { width: '560px', maxWidth: '95vw' });
  }

  saveEdit(): void {
    const membership = this.editing();
    if (!membership) return;
    this.saving.set(true);
    this.api.patch(`/users/${membership.user_id}`, this.editForm.getRawValue()).subscribe({
      next: () => {
        this.saving.set(false);
        this.dialog.closeAll();
        this.toast.success('User updated');
        this.load();
      },
      error: (error) => {
        this.saving.set(false);
        this.toast.apiError(error, 'Could not update user');
      },
    });
  }

  remove(membership: Membership): void {
    this.confirm.confirm({ title: 'Remove user', message: `Remove ${membership.user.full_name} from this company?`, confirmLabel: 'Remove', danger: true }).subscribe((ok) => {
      if (!ok) return;
      this.api.delete(`/users/${membership.user_id}`).subscribe({
        next: () => {
          this.toast.success('User removed');
          this.load();
        },
        error: (error) => this.toast.apiError(error),
      });
    });
  }

  closeDialog(): void {
    this.dialog.closeAll();
  }
}
