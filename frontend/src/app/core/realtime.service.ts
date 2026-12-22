import { Injectable, inject } from '@angular/core';
import { Observable, Subject, filter, map } from 'rxjs';
import { environment } from '../../environments/environment';
import { AuthService } from './auth.service';
import { LiveVehicle, LocationPoint, NotificationItem } from './models';

export interface RealtimeMessage {
  event: string;
  [key: string]: unknown;
}

export interface LocationEvent {
  vehicle_id: string;
  latitude: number;
  longitude: number;
  speed_kmh?: number;
  heading?: number;
  source: string;
  recorded_at: string;
  trip_id?: string | null;
}

@Injectable({ providedIn: 'root' })
export class RealtimeService {
  private readonly auth = inject(AuthService);
  private socket?: WebSocket;
  private closedByUser = false;
  private attempts = 0;
  private readonly messages = new Subject<RealtimeMessage>();

  readonly messages$ = this.messages.asObservable();
  readonly locations$ = this.messages$.pipe(
    filter((m) => m['event'] === 'location'),
    map((m) => m['location'] as LocationEvent),
  );
  readonly notifications$ = this.messages$.pipe(
    filter((m) => m['event'] === 'notification'),
    map((m) => m['notification'] as NotificationItem),
  );
  readonly snapshots$ = this.messages$.pipe(
    filter((m) => m['event'] === 'snapshot'),
    map((m) => m['vehicles'] as LiveVehicle[]),
  );

  private wsUrl(): string {
    const token = this.auth.requireToken();
    const base = environment.wsBaseUrl.startsWith('ws')
      ? environment.wsBaseUrl
      : `${location.protocol === 'https:' ? 'wss' : 'ws'}://${location.host}${environment.wsBaseUrl}`;
    return `${base}/tracking/ws?token=${encodeURIComponent(token)}`;
  }

  connect(): void {
    if (this.socket && this.socket.readyState <= WebSocket.OPEN) return;
    this.closedByUser = false;
    try {
      this.socket = new WebSocket(this.wsUrl());
    } catch {
      return;
    }
    this.socket.onopen = () => {
      this.attempts = 0;
    };
    this.socket.onmessage = (event) => {
      try {
        this.messages.next(JSON.parse(event.data));
      } catch {
        // ignore malformed frames
      }
    };
    this.socket.onclose = () => {
      this.socket = undefined;
      if (this.closedByUser || !this.auth.isAuthenticated()) return;
      this.attempts += 1;
      const delay = Math.min(30000, 1000 * 2 ** Math.min(this.attempts, 5));
      setTimeout(() => this.connect(), delay);
    };
  }

  send(payload: Record<string, unknown>): void {
    if (this.socket?.readyState === WebSocket.OPEN) this.socket.send(JSON.stringify(payload));
  }

  disconnect(): void {
    this.closedByUser = true;
    this.socket?.close();
    this.socket = undefined;
  }
}
