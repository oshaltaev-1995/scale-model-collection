import { Location } from '@angular/common';
import { provideLocationMocks } from '@angular/common/testing';
import { Component, signal } from '@angular/core';
import { ComponentFixture, TestBed } from '@angular/core/testing';
import {
  ActivatedRoute,
  convertToParamMap,
  NavigationEnd,
  provideRouter,
  Router,
} from '@angular/router';
import { RouterTestingHarness } from '@angular/router/testing';
import { BehaviorSubject, filter, firstValueFrom, of, Subject, take, throwError } from 'rxjs';
import { vi } from 'vitest';

import { AuthService } from '../core/auth.service';
import { CollectorDirectoryContextService } from '../core/collector-directory-context.service';
import {
  CollectorDirectoryPage,
  CollectorDirectoryService,
} from '../core/collector-directory.service';
import { CollectorDirectoryPageComponent } from './collector-directory-page';

const page: CollectorDirectoryPage = {
  query: 'collector',
  items: [
    {
      handle: 'collector-one',
      display_name: 'Collector One',
      profile_path: '/u/collector-one',
    },
  ],
  next_cursor: 'next-page',
};

@Component({ template: '<h1>Collector profile</h1>' })
class CollectorProfileRouteTarget {}

describe('CollectorDirectoryPageComponent', () => {
  afterEach(() => {
    vi.unstubAllGlobals();
    vi.restoreAllMocks();
    sessionStorage.clear();
    TestBed.resetTestingModule();
  });

  it('starts empty and sends the normalized applied query without an All-style fallback', async () => {
    const query = new BehaviorSubject(convertToParamMap({}));
    const search = vi.fn(() => of(page));
    const fixture = await render(query, search);
    expect(search).not.toHaveBeenCalled();
    expect(fixture.nativeElement.textContent).toContain('Search by name or handle');

    const input = fixture.nativeElement.querySelector('#collector-search') as HTMLInputElement;
    input.value = '  COLLECTOR   ';
    input.dispatchEvent(new Event('input'));
    const form = fixture.nativeElement.querySelector('form') as HTMLFormElement;
    form.dispatchEvent(new Event('submit'));
    await fixture.whenStable();

    const router = TestBed.inject(Router);
    expect(router.url).toBe('/collectors?q=collector');
  });

  it('submits using the magnifier and clears both the field and the result URL in place', async () => {
    const search = vi.fn(() => of(page));
    const harness = await renderWithRouter('/collectors', search);
    const container = harness.routeNativeElement!;
    const input = container.querySelector<HTMLInputElement>('#collector-search')!;
    const submit = container.querySelector<HTMLButtonElement>('.search-row button')!;
    expect(submit.type).toBe('submit');
    expect(submit.getAttribute('aria-label')).toBe('Search');
    expect(submit.querySelector('svg')).not.toBeNull();
    input.value = 'Collector';
    input.dispatchEvent(new Event('input'));
    await waitForNavigation(() => submit.click());
    harness.detectChanges();
    expect(search).toHaveBeenCalledExactlyOnceWith('collector', null);
    expect(container.querySelector('button[aria-label="Refresh"]')).toBeNull();
    const clear = container.querySelector<HTMLButtonElement>('.search-row button[type="button"]')!;
    expect(clear.getAttribute('aria-label')).toBe('Clear search');
    await waitForNavigation(() => clear.click());
    harness.detectChanges();
    expect(TestBed.inject(Router).url).toBe('/collectors');
    expect(document.activeElement).toBe(input);
    expect(container.querySelector('.collector-list')).toBeNull();
    expect(search).toHaveBeenCalledOnce();
  });

  it('clears inline validation even when the initial directory URL stays unchanged', async () => {
    const search = vi.fn(() => of(page));
    const fixture = await render(new BehaviorSubject(convertToParamMap({})), search);
    const input = fixture.nativeElement.querySelector('#collector-search') as HTMLInputElement;
    input.value = 'a';
    input.dispatchEvent(new Event('input'));
    fixture.nativeElement.querySelector('[type="submit"]').click();
    fixture.detectChanges();
    expect(input.getAttribute('aria-invalid')).toBe('true');
    expect(fixture.nativeElement.querySelector('[role="alert"]')).not.toBeNull();
    fixture.nativeElement.querySelector('.search-row button[type="button"]').click();
    fixture.detectChanges();
    await fixture.whenStable();
    expect(input.value).toBe('');
    expect(fixture.nativeElement.querySelector('[role="alert"]')).toBeNull();
    expect(search).not.toHaveBeenCalled();
  });

  it('does not request directory data without an authenticated viewer', async () => {
    const search = vi.fn(() => of(page));
    const user = signal<{ id: string } | null>(null);
    const fixture = await render(
      new BehaviorSubject(convertToParamMap({ q: 'collector' })),
      search,
      {},
      user,
    );
    expect(search).not.toHaveBeenCalled();
    user.set({ id: 'viewer-a' });
    fixture.detectChanges();
    expect(search).toHaveBeenCalledExactlyOnceWith('collector', null);
  });

  it('uses the same dotted-I and Greek-sigma search identity as the API cursor', async () => {
    const query = new BehaviorSubject(convertToParamMap({}));
    const fixture = await render(
      query,
      vi.fn(() => of(page)),
    );
    const input = fixture.nativeElement.querySelector('#collector-search') as HTMLInputElement;
    const form = fixture.nativeElement.querySelector('form') as HTMLFormElement;

    input.value = 'İPEK';
    input.dispatchEvent(new Event('input'));
    form.dispatchEvent(new Event('submit'));
    await fixture.whenStable();
    expect(TestBed.inject(Router).url).toBe('/collectors?q=ipek');

    input.value = 'ΟΣ';
    input.dispatchEvent(new Event('input'));
    form.dispatchEvent(new Event('submit'));
    await fixture.whenStable();
    expect(decodeURIComponent(TestBed.inject(Router).url)).toBe('/collectors?q=οσ');
  });

  it('rejects malformed URL state without a request and recovers only through a new search', async () => {
    const query = new BehaviorSubject(convertToParamMap({ cursor: 'orphan-page' }));
    const search = vi.fn(() => of(page));
    const fixture = await render(query, search);
    expect(search).not.toHaveBeenCalled();
    expect(fixture.nativeElement.textContent).toContain('not valid');
    expect(fixture.nativeElement.textContent).toContain('Start a new search');
  });

  it('fences obsolete successes, errors and finalizers after a newer query', async () => {
    const query = new BehaviorSubject(convertToParamMap({ q: 'collector' }));
    const old = new Subject<CollectorDirectoryPage>();
    const newer: CollectorDirectoryPage = {
      query: 'second',
      items: [
        {
          handle: 'second-result',
          display_name: 'Second Result',
          profile_path: '/u/second-result',
        },
      ],
      next_cursor: null,
    };
    const search = vi.fn().mockReturnValueOnce(old).mockReturnValueOnce(of(newer));
    const fixture = await render(query, search);

    query.next(convertToParamMap({ q: 'second' }));
    await fixture.whenStable();
    fixture.detectChanges();
    old.next(page);
    old.error(new Error('obsolete'));
    await fixture.whenStable();
    fixture.detectChanges();

    const text = fixture.nativeElement.textContent as string;
    expect(text).toContain('Second Result');
    expect(text).not.toContain('Collector One');
    expect(text).not.toContain('temporarily unavailable');
  });

  it('retries the exact valid query and keeps a transient failure distinct from no results', async () => {
    const query = new BehaviorSubject(convertToParamMap({ q: 'collector' }));
    const search = vi
      .fn()
      .mockReturnValueOnce(throwError(() => new Error('offline')))
      .mockReturnValueOnce(of(page));
    const fixture = await render(query, search);
    expect(fixture.nativeElement.textContent).toContain('temporarily unavailable');
    const retry = [...fixture.nativeElement.querySelectorAll('button')].find((button: Element) =>
      button.textContent?.includes('Retry'),
    ) as HTMLButtonElement;
    retry.click();
    await fixture.whenStable();
    fixture.detectChanges();
    expect(search).toHaveBeenLastCalledWith('collector', null);
    expect(fixture.nativeElement.textContent).toContain('Collector One');
  });

  it('records a known predecessor and uses first-page recovery for an unknown cursor', async () => {
    const query = new BehaviorSubject(convertToParamMap({ q: 'collector' }));
    const rememberPredecessor = vi.fn();
    const predecessor = vi.fn(() => null);
    const fixture = await render(
      query,
      vi.fn(() => of(page)),
      {
        rememberPredecessor,
        predecessor,
      },
    );
    const next = [...fixture.nativeElement.querySelectorAll('button')].find((button: Element) =>
      button.textContent?.includes('Next'),
    ) as HTMLButtonElement;
    next.click();
    await fixture.whenStable();
    expect(rememberPredecessor).toHaveBeenCalledWith('viewer-a', 'collector', 'next-page', null);
    expect(TestBed.inject(Router).url).toBe('/collectors?q=collector&cursor=next-page');

    query.next(convertToParamMap({ q: 'collector', cursor: 'direct-page' }));
    fixture.detectChanges();
    const previous = [...fixture.nativeElement.querySelectorAll('button')].find((button: Element) =>
      button.textContent?.includes('Previous'),
    ) as HTMLButtonElement;
    previous.click();
    await fixture.whenStable();
    expect(predecessor).toHaveBeenCalledWith('viewer-a', 'collector', 'direct-page');
    expect(TestBed.inject(Router).url).toBe('/collectors?q=collector');
  });

  it('keeps explicit first-page and predecessor recovery on an emptied later page', async () => {
    const query = new BehaviorSubject(
      convertToParamMap({ q: 'collector', cursor: 'emptied-page' }),
    );
    const fixture = await render(
      query,
      vi.fn(() => of({ query: 'collector', items: [], next_cursor: null })),
    );
    const text = fixture.nativeElement.textContent as string;
    expect(text).toContain('No opted-in profiles found');
    expect(fixture.nativeElement.querySelector('button[aria-label="Refresh"]')).not.toBeNull();
    expect(text).toContain('Previous');
  });

  it('isolates a pending search when the authenticated account changes', async () => {
    const query = new BehaviorSubject(convertToParamMap({ q: 'collector' }));
    const old = new Subject<CollectorDirectoryPage>();
    const newAccountPage: CollectorDirectoryPage = {
      query: 'collector',
      items: [
        {
          handle: 'viewer-b-result',
          display_name: 'Viewer B Result',
          profile_path: '/u/viewer-b-result',
        },
      ],
      next_cursor: null,
    };
    const user = signal<{ id: string } | null>({ id: 'viewer-a' });
    const search = vi.fn().mockReturnValueOnce(old).mockReturnValueOnce(of(newAccountPage));
    const fixture = await render(query, search, {}, user);

    user.set({ id: 'viewer-b' });
    fixture.detectChanges();
    await fixture.whenStable();
    old.next(page);
    old.complete();
    fixture.detectChanges();

    const text = fixture.nativeElement.textContent as string;
    expect(text).toContain('Viewer B Result');
    expect(text).not.toContain('Collector One');
    expect(search).toHaveBeenCalledTimes(2);
  });

  it('cancels queued return focus when a newer directory visit replaces it', async () => {
    let queued: FrameRequestCallback | undefined;
    vi.stubGlobal('requestAnimationFrame', (callback: FrameRequestCallback) => {
      queued = callback;
      return 1;
    });
    vi.stubGlobal('CSS', { escape: (value: string) => value });
    const scrollTo = vi.spyOn(window, 'scrollTo').mockImplementation(() => undefined);
    const query = new BehaviorSubject(
      convertToParamMap({
        q: 'collector',
        directoryReturn: '11111111-1111-4111-8111-111111111111',
      }),
    );
    const fixture = await render(
      query,
      vi.fn(() => of(page)),
      {
        read: vi.fn(() => ({
          version: 1 as const,
          userId: 'viewer-a',
          savedAt: Date.now(),
          query: 'collector',
          cursor: null,
          scrollY: 240,
          focusHandle: 'collector-one',
        })),
      },
    );
    expect(queued).toBeDefined();

    query.next(convertToParamMap({ q: 'second' }));
    fixture.detectChanges();
    queued?.(0);

    expect(scrollTo).not.toHaveBeenCalled();
  });

  it('uses the page heading as a safe focus fallback when a returned result disappeared', async () => {
    const queued: FrameRequestCallback[] = [];
    vi.stubGlobal('requestAnimationFrame', (callback: FrameRequestCallback) => {
      queued.push(callback);
      return queued.length;
    });
    vi.stubGlobal('CSS', { escape: (value: string) => value });
    const scrollTo = vi.spyOn(window, 'scrollTo').mockImplementation(() => undefined);
    const query = new BehaviorSubject(
      convertToParamMap({
        q: 'collector',
        directoryReturn: '11111111-1111-4111-8111-111111111111',
      }),
    );
    const fixture = await render(
      query,
      vi.fn(() => of(page)),
      {
        read: vi.fn(() => ({
          version: 1 as const,
          userId: 'viewer-a',
          savedAt: Date.now(),
          query: 'collector',
          cursor: null,
          scrollY: 320,
          focusHandle: 'no-longer-eligible',
        })),
      },
    );
    document.body.appendChild(fixture.nativeElement);
    const heading = fixture.nativeElement.querySelector(
      '#collector-directory-heading',
    ) as HTMLElement;
    const focus = vi.spyOn(heading, 'focus');
    expect(queued.length).toBeGreaterThan(0);
    queued.forEach((callback) => callback(0));

    expect(focus).toHaveBeenCalledWith({ preventScroll: true });
    expect(scrollTo).toHaveBeenCalledWith({ top: 0, behavior: 'auto' });
    fixture.destroy();
    fixture.nativeElement.remove();
  });

  it('records the activation-time scroll and direct-Back return key on the original list entry', async () => {
    const scrollY = vi.spyOn(window, 'scrollY', 'get').mockReturnValue(0);
    const queued: FrameRequestCallback[] = [];
    vi.stubGlobal('requestAnimationFrame', (callback: FrameRequestCallback) => {
      queued.push(callback);
      return queued.length;
    });
    vi.stubGlobal('CSS', { escape: (value: string) => value });
    vi.spyOn(window, 'scrollTo').mockImplementation(() => undefined);
    const harness = await renderWithRouter(
      '/collectors?q=collector&cursor=page-two',
      vi.fn(() => of({ ...page, next_cursor: null })),
    );
    const location = TestBed.inject(Location);
    const stateBeforeDeparture = {
      ...(location.getState() as Record<string, unknown>),
      retainedMarker: 'directory-visit',
    };
    location.replaceState(location.path(), '', stateBeforeDeparture);
    harness.detectChanges();
    scrollY.mockReturnValue(640);

    const link = harness.routeNativeElement?.querySelector(
      'a[href*="/u/collector-one"]',
    ) as HTMLAnchorElement;
    await waitForNavigation(() => link.click());
    harness.detectChanges();

    const profileUrl = new URL(TestBed.inject(Router).url, 'https://example.test');
    const returnKey = profileUrl.searchParams.get('directoryReturn');
    expect(returnKey).toBeTruthy();
    const context = TestBed.inject(CollectorDirectoryContextService).read(returnKey!, 'viewer-a');
    expect(context?.scrollY).toBe(640);

    await waitForNavigation(() => location.back());
    harness.detectChanges();
    queued.splice(0).forEach((callback) => callback(0));
    expect(location.path()).toContain('cursor=page-two');
    expect(location.path()).toContain(`directoryReturn=${returnKey}`);
    expect(location.getState()).toEqual(
      expect.objectContaining({ retainedMarker: 'directory-visit' }),
    );
    expect(
      harness.routeNativeElement?.querySelector('[data-collector-handle="collector-one"]'),
    ).toBe(document.activeElement);

    await waitForNavigation(() => location.forward());
    harness.detectChanges();
    expect(harness.routeNativeElement?.textContent).toContain('Collector profile');
    await waitForNavigation(() => location.back());
    harness.detectChanges();
    queued.splice(0).forEach((callback) => callback(0));
    expect(
      harness.routeNativeElement?.querySelector('[data-collector-handle="collector-one"]'),
    ).toBe(document.activeElement);
  });

  it('keeps selected focus isolated across same-query visits to different cursor pages', async () => {
    const queued: FrameRequestCallback[] = [];
    vi.stubGlobal('requestAnimationFrame', (callback: FrameRequestCallback) => {
      queued.push(callback);
      return queued.length;
    });
    vi.stubGlobal('CSS', { escape: (value: string) => value });
    vi.spyOn(window, 'scrollTo').mockImplementation(() => undefined);
    const firstPage: CollectorDirectoryPage = {
      query: 'collector',
      items: [
        {
          handle: 'collector-one',
          display_name: 'Collector One',
          profile_path: '/u/collector-one',
        },
      ],
      next_cursor: 'page-two',
    };
    const secondPage: CollectorDirectoryPage = {
      query: 'collector',
      items: [
        {
          handle: 'collector-two',
          display_name: 'Collector Two',
          profile_path: '/u/collector-two',
        },
      ],
      next_cursor: null,
    };
    const search = vi.fn((_query: string, cursor: string | null) =>
      of(cursor === 'page-two' ? secondPage : firstPage),
    );
    const harness = await renderWithRouter('/collectors?q=collector', search);
    const location = TestBed.inject(Location);

    const firstLink = harness.routeNativeElement?.querySelector(
      'a[href*="/u/collector-one"]',
    ) as HTMLAnchorElement;
    await waitForNavigation(() => firstLink.click());
    const firstProfileUrl = new URL(TestBed.inject(Router).url, 'https://example.test');
    const firstKey = firstProfileUrl.searchParams.get('directoryReturn');
    await waitForNavigation(() => location.back());
    harness.detectChanges();
    queued.splice(0).forEach((callback) => callback(0));
    expect(
      harness.routeNativeElement?.querySelector('[data-collector-handle="collector-one"]'),
    ).toBe(document.activeElement);

    await harness.navigateByUrl(
      '/collectors?q=collector&cursor=page-two',
      CollectorDirectoryPageComponent,
    );
    harness.detectChanges();
    const secondLink = harness.routeNativeElement?.querySelector(
      'a[href*="/u/collector-two"]',
    ) as HTMLAnchorElement;
    await waitForNavigation(() => secondLink.click());
    const secondProfileUrl = new URL(TestBed.inject(Router).url, 'https://example.test');
    const secondKey = secondProfileUrl.searchParams.get('directoryReturn');
    expect(secondKey).not.toBe(firstKey);

    await waitForNavigation(() => location.back());
    harness.detectChanges();
    queued.splice(0).forEach((callback) => callback(0));
    expect(location.path()).toContain('cursor=page-two');
    expect(
      harness.routeNativeElement?.querySelector('[data-collector-handle="collector-two"]'),
    ).toBe(document.activeElement);

    await waitForNavigation(() => location.back());
    harness.detectChanges();
    queued.splice(0).forEach((callback) => callback(0));
    expect(location.path()).not.toContain('cursor=page-two');
    expect(location.path()).toContain(`directoryReturn=${firstKey}`);
    expect(
      harness.routeNativeElement?.querySelector('[data-collector-handle="collector-one"]'),
    ).toBe(document.activeElement);
  });
});

async function render(
  query: BehaviorSubject<ReturnType<typeof convertToParamMap>>,
  search: ReturnType<typeof vi.fn>,
  contextOverrides: Partial<CollectorDirectoryContextService> = {},
  user = signal<{ id: string } | null>({ id: 'viewer-a' }),
): Promise<ComponentFixture<CollectorDirectoryPageComponent>> {
  const context = {
    createKey: () => '11111111-1111-4111-8111-111111111111',
    validKey: (value: string | null | undefined) => Boolean(value),
    save: vi.fn(),
    read: vi.fn(() => null),
    rememberPredecessor: vi.fn(),
    predecessor: vi.fn(() => null),
    ...contextOverrides,
  };
  await TestBed.configureTestingModule({
    imports: [CollectorDirectoryPageComponent],
    providers: [
      provideRouter([{ path: 'collectors', component: CollectorDirectoryPageComponent }]),
      { provide: ActivatedRoute, useValue: { queryParamMap: query.asObservable() } },
      {
        provide: CollectorDirectoryService,
        useValue: {
          search,
          errorMessage: () => 'Collector search is temporarily unavailable. Try again.',
        },
      },
      { provide: CollectorDirectoryContextService, useValue: context },
      { provide: AuthService, useValue: { user } },
    ],
  }).compileComponents();
  const fixture = TestBed.createComponent(CollectorDirectoryPageComponent);
  fixture.detectChanges();
  await fixture.whenStable();
  fixture.detectChanges();
  return fixture;
}

async function renderWithRouter(
  initialUrl: string,
  search: ReturnType<typeof vi.fn>,
): Promise<RouterTestingHarness> {
  await TestBed.configureTestingModule({
    providers: [
      provideRouter([
        { path: 'collectors', component: CollectorDirectoryPageComponent },
        { path: 'u/:handle', component: CollectorProfileRouteTarget },
      ]),
      provideLocationMocks(),
      {
        provide: CollectorDirectoryService,
        useValue: {
          search,
          errorMessage: () => 'Collector search is temporarily unavailable. Try again.',
        },
      },
      { provide: AuthService, useValue: { user: signal({ id: 'viewer-a' }) } },
    ],
  }).compileComponents();
  TestBed.inject(Router).setUpLocationChangeListener();
  const harness = await RouterTestingHarness.create(initialUrl);
  harness.detectChanges();
  return harness;
}

async function waitForNavigation(action: () => void): Promise<void> {
  const router = TestBed.inject(Router);
  const complete = firstValueFrom(
    router.events.pipe(
      filter((event): event is NavigationEnd => event instanceof NavigationEnd),
      take(1),
    ),
  );
  action();
  await complete;
}
