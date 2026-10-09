import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';

import { API_BASE_URL } from './api-base-url';
import { RuntimeCapabilityService } from './runtime-capability.service';

describe('RuntimeCapabilityService', () => {
  let service: RuntimeCapabilityService;
  let http: HttpTestingController;

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [
        provideHttpClient(),
        provideHttpClientTesting(),
        { provide: API_BASE_URL, useValue: '/api/v1' },
      ],
    });
    service = TestBed.inject(RuntimeCapabilityService);
    http = TestBed.inject(HttpTestingController);
  });

  afterEach(() => http.verify());

  it('loads and caches the minimal runtime capability', () => {
    let first = false;
    let second = false;
    service.load().subscribe((value) => (first = value));
    http.expectOne('/api/v1/runtime-capabilities').flush({
      messaging_exchange_enabled: true,
      community_network_enabled: true,
    });
    service.load().subscribe((value) => (second = value));
    expect(first).toBe(true);
    expect(second).toBe(true);
    expect(service.messagingExchangeEnabled()).toBe(true);
    expect(service.communityNetworkEnabled()).toBe(true);
    http.expectNone('/api/v1/runtime-capabilities');
  });

  it('fails closed on request or malformed-value failure and can reset', () => {
    let enabled = true;
    service.load().subscribe((value) => (enabled = value));
    http
      .expectOne('/api/v1/runtime-capabilities')
      .flush({}, { status: 503, statusText: 'Unavailable' });
    expect(enabled).toBe(false);
    expect(service.messagingExchangeEnabled()).toBe(false);
    expect(service.communityNetworkEnabled()).toBe(false);

    service.reset();
    service.load().subscribe();
    http.expectOne('/api/v1/runtime-capabilities').flush({ messaging_exchange_enabled: false });
  });

  it('shares one request for the independently gated Community capability', () => {
    let community = false;
    service.loadCommunity().subscribe((value) => (community = value));
    service.load().subscribe();
    http.expectOne('/api/v1/runtime-capabilities').flush({
      messaging_exchange_enabled: false,
      community_network_enabled: true,
    });
    expect(community).toBe(true);
    expect(service.communityNetworkEnabled()).toBe(true);
    http.expectNone('/api/v1/runtime-capabilities');
  });
});
