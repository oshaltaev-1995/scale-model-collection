import { HttpClient } from '@angular/common/http';
import { inject, Injectable, signal } from '@angular/core';
import { catchError, map, Observable, of, shareReplay, tap } from 'rxjs';

import { API_BASE_URL } from './api-base-url';

interface RuntimeCapabilitiesResponse {
  messaging_exchange_enabled: boolean;
}

@Injectable({ providedIn: 'root' })
export class RuntimeCapabilityService {
  private readonly apiBase = inject(API_BASE_URL);
  private readonly http = inject(HttpClient);
  private request?: Observable<boolean>;

  readonly messagingExchangeEnabled = signal(false);

  load(): Observable<boolean> {
    if (!this.request) {
      this.request = this.http
        .get<RuntimeCapabilitiesResponse>(`${this.apiBase}/runtime-capabilities`)
        .pipe(
          map((response) => response.messaging_exchange_enabled === true),
          catchError(() => of(false)),
          tap((enabled) => this.messagingExchangeEnabled.set(enabled)),
          shareReplay({ bufferSize: 1, refCount: false }),
        );
    }
    return this.request;
  }

  reset(): void {
    this.request = undefined;
    this.messagingExchangeEnabled.set(false);
  }
}
