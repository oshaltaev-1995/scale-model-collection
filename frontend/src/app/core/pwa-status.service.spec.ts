import { TestBed } from '@angular/core/testing';
import { SwUpdate, VersionEvent } from '@angular/service-worker';
import { Subject } from 'rxjs';

import { PwaStatusService } from './pwa-status.service';

describe('PwaStatusService', () => {
  afterEach(() => vi.unstubAllGlobals());

  it('reports failed reachability, recovery and a ready app-shell update', async () => {
    const versions = new Subject<VersionEvent>();
    const fetchMock = vi
      .fn<typeof fetch>()
      .mockRejectedValueOnce(new TypeError('network unavailable'))
      .mockResolvedValueOnce(new Response(null, { status: 200 }));
    vi.stubGlobal('fetch', fetchMock);
    TestBed.configureTestingModule({
      providers: [
        PwaStatusService,
        {
          provide: SwUpdate,
          useValue: {
            isEnabled: true,
            versionUpdates: versions.asObservable(),
            activateUpdate: vi.fn(async () => true),
          },
        },
      ],
    });
    const service = TestBed.inject(PwaStatusService);
    await vi.waitFor(() => expect(service.online()).toBe(false));
    expect(fetchMock).toHaveBeenCalledWith(
      new URL('/health/live', window.location.origin),
      expect.objectContaining({ cache: 'no-store', credentials: 'omit', method: 'HEAD' }),
    );

    window.dispatchEvent(new Event('offline'));
    expect(service.online()).toBe(false);
    window.dispatchEvent(new Event('online'));
    await vi.waitFor(() => expect(service.online()).toBe(true));

    versions.next({
      type: 'VERSION_READY',
      currentVersion: { hash: 'old', appData: undefined },
      latestVersion: { hash: 'new', appData: undefined },
    });
    expect(service.updateAvailable()).toBe(true);
    service.ngOnDestroy();
  });
});
