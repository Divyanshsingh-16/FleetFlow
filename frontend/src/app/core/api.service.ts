import { HttpClient, HttpParams } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { Observable } from 'rxjs';
import { environment } from '../../environments/environment';

export type QueryParams = Record<string, string | number | boolean | null | undefined>;

@Injectable({ providedIn: 'root' })
export class ApiService {
  private readonly http = inject(HttpClient);
  readonly baseUrl = environment.apiBaseUrl;

  private params(query?: QueryParams): HttpParams {
    let params = new HttpParams();
    for (const [key, value] of Object.entries(query ?? {})) {
      if (value !== null && value !== undefined && value !== '') {
        params = params.set(key, String(value));
      }
    }
    return params;
  }

  get<T>(path: string, query?: QueryParams): Observable<T> {
    return this.http.get<T>(`${this.baseUrl}${path}`, { params: this.params(query), withCredentials: true });
  }

  post<T>(path: string, body: unknown = {}, query?: QueryParams): Observable<T> {
    return this.http.post<T>(`${this.baseUrl}${path}`, body, { params: this.params(query), withCredentials: true });
  }

  patch<T>(path: string, body: unknown = {}): Observable<T> {
    return this.http.patch<T>(`${this.baseUrl}${path}`, body, { withCredentials: true });
  }

  put<T>(path: string, body: unknown = {}): Observable<T> {
    return this.http.put<T>(`${this.baseUrl}${path}`, body, { withCredentials: true });
  }

  delete<T>(path: string): Observable<T> {
    return this.http.delete<T>(`${this.baseUrl}${path}`, { withCredentials: true });
  }

  upload<T>(path: string, form: FormData): Observable<T> {
    return this.http.post<T>(`${this.baseUrl}${path}`, form, { withCredentials: true });
  }

  download(path: string): Observable<Blob> {
    return this.http.get(`${this.baseUrl}${path}`, { responseType: 'blob', withCredentials: true });
  }

  /** For file downloads that need a filename from Content-Disposition. */
  downloadWithMeta(path: string): Observable<{ blob: Blob; filename: string | null }> {
    return this.http
      .get(`${this.baseUrl}${path}`, { responseType: 'blob', observe: 'response', withCredentials: true })
      .pipe(
        // eslint-disable-next-line @typescript-eslint/no-explicit-any
        (source) =>
          new Observable((subscriber) => {
            source.subscribe({
              next: (response) => {
                const header = response.headers.get('content-disposition') ?? '';
                const match = /filename="?([^";]+)"?/.exec(header);
                subscriber.next({ blob: response.body as Blob, filename: match ? match[1] : null });
                subscriber.complete();
              },
              error: (error) => subscriber.error(error),
            });
          }),
      );
  }
}
