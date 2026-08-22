import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';

import { HealthStatusService } from './health-status.service';

describe('HealthStatusService', () => {
  let controller: HttpTestingController;
  let service: HealthStatusService;

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [provideHttpClient(), provideHttpClientTesting()],
    });
    controller = TestBed.inject(HttpTestingController);
    service = TestBed.inject(HealthStatusService);
  });

  afterEach(() => controller.verify());

  it('uses the same-origin readiness endpoint', () => {
    service.check();
    expect(service.status()).toBe('checking');

    const request = controller.expectOne('/health/ready');
    expect(request.request.method).toBe('GET');
    request.flush({ status: 'ready' });

    expect(service.status()).toBe('ready');
  });

  it('reports an unavailable API without exposing response details', () => {
    service.check();
    controller.expectOne('/health/ready').flush('sensitive upstream response', {
      status: 503,
      statusText: 'Unavailable',
    });

    expect(service.status()).toBe('unavailable');
  });
});
