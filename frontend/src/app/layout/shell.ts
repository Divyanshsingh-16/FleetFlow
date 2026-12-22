import { Component, ElementRef, HostListener, OnDestroy, OnInit, computed, inject, signal } from '@angular/core';
import { Router, RouterLink, RouterLinkActive, RouterOutlet } from '@angular/router';
import { DatePipe } from '@angular/common';
import { Subscription } from 'rxjs';
import { AuthService } from '../core/auth.service';
import { NAV_SECTIONS, NavSection } from '../core/nav';
import { NotificationItem } from '../core/models';
import { ApiService } from '../core/api.service';
import { RealtimeService } from '../core/realtime.service';
import { Page } from '../core/models';

@Component({
  selector: 'app-shell',
  imports: [RouterOutlet, RouterLink, RouterLinkActive, DatePipe],
  templateUrl: './shell.html',
})
export class ShellComponent implements OnInit, OnDestroy {
  readonly auth = inject(AuthService);
  private readonly api = inject(ApiService);
  private readonly realtime = inject(RealtimeService);
  private readonly router = inject(Router);
  private readonly el = inject(ElementRef<HTMLElement>);

  readonly sidebarOpen = signal(false);
  readonly notificationsOpen = signal(false);
  readonly userMenuOpen = signal(false);
  readonly notifications = signal<NotificationItem[]>([]);
  readonly unreadCount = signal(0);
  readonly sections = computed<NavSection[]>(() =>
    NAV_SECTIONS.map((section) => ({
      ...section,
      items: section.items.filter((item) => this.auth.canAny(item.permissions ?? [])),
    })).filter((section) => section.items.length > 0),
  );

  private subscriptions: Subscription[] = [];

  ngOnInit(): void {
    this.realtime.connect();
    this.loadNotifications();
    this.subscriptions.push(
      this.realtime.notifications$.subscribe((notification) => {
        this.notifications.update((items) => [
          { ...notification, company_id: '', user_id: '', data: {}, created_at: notification.created_at },
          ...items,
        ].slice(0, 8));
        this.unreadCount.update((count) => count + 1);
      }),
    );
  }

  ngOnDestroy(): void {
    this.subscriptions.forEach((s) => s.unsubscribe());
    this.realtime.disconnect();
  }

  @HostListener('document:click', ['$event'])
  onDocumentClick(event: MouseEvent): void {
    const target = event.target as HTMLElement;
    if (!target.closest('[data-popover]')) {
      this.notificationsOpen.set(false);
      this.userMenuOpen.set(false);
    }
  }

  loadNotifications(): void {
    this.api.get<Page<NotificationItem>>('/notifications', { page_size: 8 }).subscribe({
      next: (page) => this.notifications.set(page.items),
      error: () => undefined,
    });
    this.api.get<{ count: number }>('/notifications/unread-count').subscribe({
      next: (result) => this.unreadCount.set(result.count),
      error: () => undefined,
    });
  }

  toggleNotifications(): void {
    this.notificationsOpen.update((open) => !open);
    this.userMenuOpen.set(false);
    if (this.notificationsOpen()) this.loadNotifications();
  }

  markAllRead(): void {
    this.api.post('/notifications/read', {}).subscribe({
      next: () => {
        this.unreadCount.set(0);
        this.notifications.update((items) => items.map((item) => ({ ...item, read_at: item.read_at ?? new Date().toISOString() })));
      },
    });
  }

  switchCompany(companyId: string): void {
    if (companyId === this.auth.activeCompanyId()) return;
    this.auth.switchCompany(companyId).subscribe({
      next: () => {
        this.userMenuOpen.set(false);
        void this.router.navigateByUrl('/dashboard');
      },
    });
  }

  logout(): void {
    this.auth.logout();
  }

  closeSidebar(): void {
    this.sidebarOpen.set(false);
  }

  initials(): string {
    const name = this.auth.me()?.user.full_name ?? '';
    return name
      .split(' ')
      .map((part) => part[0])
      .slice(0, 2)
      .join('')
      .toUpperCase();
  }
}
