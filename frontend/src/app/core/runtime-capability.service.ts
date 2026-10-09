import { HttpClient } from '@angular/common/http';
import { inject, Injectable, signal } from '@angular/core';
import { catchError, map, Observable, of, shareReplay, tap } from 'rxjs';

import { API_BASE_URL } from './api-base-url';

interface RuntimeCapabilitiesResponse {
  messaging_exchange_enabled: boolean;
  community_network_enabled?: boolean;
}

@Injectable({ providedIn: 'root' })
export class RuntimeCapabilityService {
  private readonly apiBase = inject(API_BASE_URL);
  private readonly http = inject(HttpClient);
  private request?: Observable<RuntimeCapabilitiesResponse>;

  readonly messagingExchangeEnabled = signal(false);
  readonly communityNetworkEnabled = signal(false);

  load(): Observable<boolean> {
    return this.loadCapabilities().pipe(map((value) => value.messaging_exchange_enabled === true));
  }

  loadCommunity(): Observable<boolean> {
    return this.loadCapabilities().pipe(map((value) => value.community_network_enabled === true));
  }

  private loadCapabilities(): Observable<RuntimeCapabilitiesResponse> {
    if (!this.request) {
      this.request = this.http
        .get<RuntimeCapabilitiesResponse>(`${this.apiBase}/runtime-capabilities`)
        .pipe(
          catchError(() =>
            of({ messaging_exchange_enabled: false, community_network_enabled: false }),
          ),
          tap((response) => {
            this.messagingExchangeEnabled.set(response.messaging_exchange_enabled === true);
            this.communityNetworkEnabled.set(response.community_network_enabled === true);
          }),
          shareReplay({ bufferSize: 1, refCount: false }),
        );
    }
    return this.request;
  }

  reset(): void {
    this.request = undefined;
    this.messagingExchangeEnabled.set(false);
    this.communityNetworkEnabled.set(false);
  }
}
