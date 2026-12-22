import { Injectable, inject } from '@angular/core';
import { ApiService } from './api.service';

@Injectable({ providedIn: 'root' })
export class DownloadService {
  private readonly api = inject(ApiService);

  download(path: string, fallbackName = 'download'): void {
    this.api.downloadWithMeta(path).subscribe({
      next: ({ blob, filename }) => {
        const url = URL.createObjectURL(blob);
        const anchor = document.createElement('a');
        anchor.href = url;
        anchor.download = filename ?? fallbackName;
        anchor.click();
        setTimeout(() => URL.revokeObjectURL(url), 1000);
      },
    });
  }
}
