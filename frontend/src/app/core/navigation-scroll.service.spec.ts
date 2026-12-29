import { DOCUMENT, ViewportScroller } from '@angular/common';
import { TestBed } from '@angular/core/testing';
import {
  NavigationEnd,
  NavigationStart,
  NavigationSkipped,
  NavigationSkippedCode,
  Router,
  Scroll,
} from '@angular/router';
import { Subject } from 'rxjs';
import { vi } from 'vitest';

import { NavigationScrollService } from './navigation-scroll.service';

describe('NavigationScrollService', () => {
  const events = new Subject<Scroll | NavigationStart>();
  const router = { url: '/catalogue?q=one', events };
  const viewport = {
    scrollToAnchor: vi.fn(),
    scrollToPosition: vi.fn(),
    setHistoryScrollRestoration: vi.fn(),
    setOffset: vi.fn(),
  };
  let documentRef: Document;
  let service: NavigationScrollService;

  beforeEach(() => {
    vi.useFakeTimers();
    router.url = '/catalogue?q=one';
    viewport.scrollToAnchor.mockReset();
    viewport.scrollToPosition.mockReset();
    viewport.setHistoryScrollRestoration.mockReset();
    viewport.setOffset.mockReset();
    TestBed.configureTestingModule({
      providers: [
        NavigationScrollService,
        { provide: Router, useValue: router },
        { provide: ViewportScroller, useValue: viewport },
      ],
    });
    documentRef = TestBed.inject(DOCUMENT);
    service = TestBed.inject(NavigationScrollService);
  });

  afterEach(() => {
    service.stop();
    documentRef.querySelectorAll('[data-navigation-scroll-test]').forEach((node) => node.remove());
    vi.useRealTimers();
  });

  it('uses manual browser history and resets only distinct logical paths', () => {
    service.start();
    service.start();

    expect(viewport.setHistoryScrollRestoration).toHaveBeenCalledOnce();
    expect(viewport.setHistoryScrollRestoration).toHaveBeenCalledWith('manual');

    events.next(scroll('/catalogue?q=two'));
    expect(viewport.scrollToPosition).not.toHaveBeenCalled();

    events.next(scroll('/wishlist'));
    expect(viewport.scrollToPosition).toHaveBeenCalledOnce();
    expect(viewport.scrollToPosition).toHaveBeenCalledWith([0, 0]);
  });

  it('lets imperative catalogue search reveal its field while keeping history restoration first', async () => {
    router.url = '/catalogue/series/example';
    service.start();
    events.next(new NavigationStart(1, '/catalogue?focusSearch=true', 'imperative'));
    events.next(scroll('/catalogue?focusSearch=true'));
    expect(viewport.scrollToPosition).not.toHaveBeenCalled();
    events.next(new NavigationStart(2, '/catalogue?focusSearch=true', 'popstate'));
    events.next(scroll('/catalogue?focusSearch=true', [0, 0]));
    await vi.advanceTimersByTimeAsync(0);
    expect(viewport.scrollToPosition).toHaveBeenCalledExactlyOnceWith([0, 0]);
  });

  it.each(['mobile-header', 'native-site-header', 'phone-bar'])(
    'keeps fragment targets below .%s and resets the offset',
    (headerClass) => {
      const header = documentRef.createElement('header');
      header.className = headerClass;
      header.dataset['navigationScrollTest'] = 'true';
      header.getBoundingClientRect = vi.fn(() => ({
        bottom: 68,
        height: 68,
        left: 0,
        right: 390,
        top: 0,
        width: 390,
        x: 0,
        y: 0,
        toJSON: () => ({}),
      }));
      documentRef.body.append(header);
      service.start();

      const offset = viewport.setOffset.mock.calls[0]?.[0] as () => [number, number];
      expect(offset()).toEqual([0, 80]);

      service.stop();
      expect(viewport.setOffset).toHaveBeenLastCalledWith([0, 0]);
    },
  );

  it('preserves query-only navigation for native hash-location logical URLs', () => {
    router.url = '#/collections/local?view=cards#photos';
    service.start();

    events.next(scroll('#/collections/local?view=list#photos', null, 'photos'));

    expect(viewport.scrollToPosition).not.toHaveBeenCalled();
    expect(viewport.scrollToAnchor).not.toHaveBeenCalled();
  });

  it('does not re-scroll an unchanged fragment during a query-only transition', async () => {
    router.url = '/catalogue?q=one#results';
    const target = documentRef.createElement('section');
    target.id = 'results';
    target.dataset['navigationScrollTest'] = 'true';
    documentRef.body.append(target);
    service.start();

    events.next(scroll('/catalogue?q=two#results', null, 'results'));
    await vi.runAllTimersAsync();

    expect(viewport.scrollToPosition).not.toHaveBeenCalled();
    expect(viewport.scrollToAnchor).not.toHaveBeenCalled();
  });

  it('scrolls when the fragment really changes on the same path', async () => {
    router.url = '/catalogue#top';
    const target = documentRef.createElement('section');
    target.id = 'results';
    target.dataset['navigationScrollTest'] = 'true';
    documentRef.body.append(target);
    service.start();

    events.next(scroll('/catalogue#results', null, 'results'));
    await vi.advanceTimersByTimeAsync(0);

    expect(viewport.scrollToPosition).not.toHaveBeenCalled();
    expect(viewport.scrollToAnchor).toHaveBeenCalledWith('results');
  });

  it('restores a Back or Forward position before applying path defaults', async () => {
    service.start();

    events.next(scroll('/collections', [0, 0]));
    await vi.advanceTimersByTimeAsync(0);

    expect(viewport.scrollToPosition).toHaveBeenCalledOnce();
    expect(viewport.scrollToPosition).toHaveBeenCalledWith([0, 0]);
  });

  it('restores an explicit bounded return position through the shared retry path', async () => {
    service.restorePosition([Number.NaN, -20]);
    await vi.advanceTimersByTimeAsync(0);

    expect(viewport.scrollToPosition).toHaveBeenCalledOnce();
    expect(viewport.scrollToPosition).toHaveBeenCalledWith([0, 0]);
  });

  it('waits for an asynchronously rendered fragment target', async () => {
    router.url = '/notifications';
    service.start();

    events.next(scroll('/community/posts/post-a#discussion', null, 'discussion'));
    expect(viewport.scrollToPosition).toHaveBeenCalledWith([0, 0]);
    expect(viewport.scrollToAnchor).not.toHaveBeenCalled();

    await vi.advanceTimersByTimeAsync(25);
    const discussion = documentRef.createElement('section');
    discussion.id = 'discussion';
    discussion.dataset['navigationScrollTest'] = 'true';
    documentRef.body.append(discussion);
    await vi.advanceTimersByTimeAsync(25);

    expect(viewport.scrollToAnchor).toHaveBeenCalledOnce();
    expect(viewport.scrollToAnchor).toHaveBeenCalledWith('discussion');
  });

  it('handles a direct initial URL whose first Scroll repeats the startup fragment', async () => {
    router.url = '/community/posts/post-a#discussion';
    const discussion = documentRef.createElement('section');
    discussion.id = 'discussion';
    discussion.dataset['navigationScrollTest'] = 'true';
    documentRef.body.append(discussion);
    service.start();

    events.next(scroll('/community/posts/post-a#discussion', null, 'discussion'));
    await vi.advanceTimersByTimeAsync(0);

    expect(viewport.scrollToAnchor).toHaveBeenCalledOnce();
    expect(viewport.scrollToAnchor).toHaveBeenCalledWith('discussion');
  });

  it('re-activates an anchor when same-URL navigation is explicitly retried', async () => {
    router.url = '/community/posts/post-a#discussion';
    const discussion = documentRef.createElement('section');
    discussion.id = 'discussion';
    discussion.dataset['navigationScrollTest'] = 'true';
    documentRef.body.append(discussion);
    service.start();
    events.next(scroll('/community/posts/post-a#discussion', null, 'discussion'));
    await vi.advanceTimersByTimeAsync(0);
    viewport.scrollToAnchor.mockClear();

    events.next(skippedScroll('/community/posts/post-a#discussion', 'discussion'));
    await vi.advanceTimersByTimeAsync(0);

    expect(viewport.scrollToAnchor).toHaveBeenCalledOnce();
    expect(viewport.scrollToAnchor).toHaveBeenCalledWith('discussion');
  });

  it('decodes safe fragment identifiers before checking delayed targets', async () => {
    service.start();
    const target = documentRef.createElement('section');
    target.id = 'discussion notes';
    target.dataset['navigationScrollTest'] = 'true';
    documentRef.body.append(target);

    events.next(scroll('/catalogue#discussion%20notes', null, 'discussion%20notes'));
    await vi.advanceTimersByTimeAsync(0);

    expect(viewport.scrollToAnchor).toHaveBeenCalledWith('discussion notes');
  });

  it('cancels a stale fragment retry when another navigation wins', async () => {
    service.start();
    events.next(scroll('/community/posts/post-a#missing', null, 'missing'));
    events.next(scroll('/account'));

    const staleTarget = documentRef.createElement('section');
    staleTarget.id = 'missing';
    staleTarget.dataset['navigationScrollTest'] = 'true';
    documentRef.body.append(staleTarget);
    await vi.runAllTimersAsync();

    expect(viewport.scrollToAnchor).not.toHaveBeenCalled();
    expect(viewport.scrollToPosition).toHaveBeenLastCalledWith([0, 0]);
  });

  it('stops listening and restores native browser history behavior', () => {
    service.start();
    service.stop();
    viewport.scrollToPosition.mockClear();

    events.next(scroll('/account'));

    expect(viewport.setHistoryScrollRestoration).toHaveBeenLastCalledWith('auto');
    expect(viewport.setOffset).toHaveBeenLastCalledWith([0, 0]);
    expect(viewport.scrollToPosition).not.toHaveBeenCalled();
  });
});

function scroll(
  url: string,
  position: [number, number] | null = null,
  anchor: string | null = null,
): Scroll {
  return new Scroll(new NavigationEnd(1, url, url), position, anchor);
}

function skippedScroll(url: string, anchor: string): Scroll {
  return new Scroll(
    new NavigationSkipped(
      2,
      url,
      'The target URL is already active.',
      NavigationSkippedCode.IgnoredSameUrlNavigation,
    ),
    null,
    anchor,
  );
}
