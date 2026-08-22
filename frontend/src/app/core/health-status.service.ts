import { HttpClient } from '@angular/common/http';
import { Injectable, inject, signal } from '@angular/core';
import { finalize } from 'rxjs';

type HealthState = 'idle' | 'checking' | 'ready' | 'unavailable';

interface HealthResponse {
  status: 'ready';
}

@Injectable({ providedIn: 'root' })
export class HealthStatusService {
  private readonly http = inject(HttpClient);
  private requestInFlight = false;

  readonly status = signal<HealthState>('idle');

  check(): void {
    if (this.requestInFlight) {
      return;
    }

    this.requestInFlight = true;
    this.status.set('checking');
    this.http
      .get<HealthResponse>('/health/ready')
      .pipe(finalize(() => (this.requestInFlight = false)))
      .subscribe({
        next: () => this.status.set('ready'),
        error: () => this.status.set('unavailable'),
      });
  }
}
