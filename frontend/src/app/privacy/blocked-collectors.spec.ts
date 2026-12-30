import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { ComponentFixture, TestBed } from '@angular/core/testing';

import { API_BASE_URL } from '../core/api-base-url';
import { BlockedCollectors } from './blocked-collectors';

const listUrl = '/api/v1/direct-conversations/blocked?limit=20';
const actionUrl = '/api/v1/direct-conversations/chat-a/block-other';
const blocked = {
  conversation_id: 'chat-a',
  blocked_at: '2026-10-10T12:00:00Z',
  other_participant: {
    state: 'available',
    handle: 'irina',
    display_name: 'Irina',
    label_code: null,
  },
};

describe('BlockedCollectors', () => {
  let http: HttpTestingController;
  let fixture: ComponentFixture<BlockedCollectors>;
  let root: HTMLElement;
  let details: HTMLDetailsElement;
  const toggle = (open: boolean) => {
    details.open = open;
    details.dispatchEvent(new Event('toggle'));
    fixture.detectChanges();
  };
  const button = () => root.querySelector('button')!;
  beforeEach(() => {
    TestBed.configureTestingModule({
      imports: [BlockedCollectors],
      providers: [
        provideHttpClient(),
        provideHttpClientTesting(),
        { provide: API_BASE_URL, useValue: '/api/v1' },
      ],
    });
    http = TestBed.inject(HttpTestingController);
    fixture = TestBed.createComponent(BlockedCollectors);
    root = fixture.nativeElement;
    fixture.detectChanges();
    details = root.querySelector('details')!;
    http.expectNone(listUrl);
  });
  afterEach(() => http.verify());

  it('only loads on demand and refreshes the list on reopening', () => {
    toggle(true);
    expect(root.textContent).toContain('Loading');
    http.expectOne(listUrl).flush({ items: [], next_cursor: null });
    fixture.detectChanges();
    expect(root.textContent).toContain('haven’t blocked anyone');
    toggle(false);
    toggle(true);
    http.expectOne(listUrl).flush({ items: [blocked], next_cursor: null });
    fixture.detectChanges();
    expect(root.textContent).toContain('Irina');
    expect(root.textContent).toContain('@irina');
    expect(button().getAttribute('aria-describedby')).toBe(root.querySelector('li div')!.id);
  });

  it.each([true, false])('reflects send availability after one unblock (%s)', (send_available) => {
    toggle(true);
    http.expectOne(listUrl).flush({ items: [blocked], next_cursor: null });
    fixture.detectChanges();
    button().click();
    button().click();
    fixture.detectChanges();
    expect(button().disabled).toBe(true);
    http
      .expectOne({ method: 'DELETE', url: actionUrl })
      .flush({ viewer_blocked_other: false, send_available });
    fixture.detectChanges();
    expect(root.querySelector('li')).toBeNull();
    expect(root.querySelector('[role=status]')?.textContent).toContain(
      send_available ? 'message each other again' : 'still unavailable',
    );
  });

  it('does not drop the row after a failed request or if it is blocked again', () => {
    toggle(true);
    http.expectOne(listUrl).flush({ items: [blocked], next_cursor: null });
    fixture.detectChanges();
    button().click();
    http.expectOne(actionUrl).flush(null, { status: 503, statusText: 'Retry' });
    fixture.detectChanges();
    expect(root.querySelector('[role=alert]')?.textContent).toContain('Could not unblock');
    button().click();
    http.expectOne(actionUrl).flush({ viewer_blocked_other: true, send_available: false });
    fixture.detectChanges();
    expect(root.querySelector('li')?.textContent).toContain('Irina');
    expect(button().disabled).toBe(false);
  });

  it('keeps earlier rows on retry and shows a neutral label for inactive collectors', () => {
    toggle(true);
    const more = listUrl + '&cursor=next';
    http.expectOne(listUrl).flush({ items: [blocked], next_cursor: 'next' });
    fixture.detectChanges();
    const next = () => root.querySelector<HTMLButtonElement>('details > button')!.click();
    next();
    http.expectOne(more).flush(null, { status: 503, statusText: 'Retry' });
    fixture.detectChanges();
    expect(root.querySelector('[role=alert]')).not.toBeNull();
    expect(root.querySelectorAll('li')).toHaveLength(1);
    next();
    http.expectOne(more).flush({
      items: [
        {
          ...blocked,
          conversation_id: 'chat-b',
          other_participant: {
            state: 'inactive',
            handle: null,
            display_name: null,
            label_code: 'COLLECTOR_UNAVAILABLE',
          },
        },
      ],
      next_cursor: null,
    });
    fixture.detectChanges();
    expect(root.querySelectorAll('li')).toHaveLength(2);
    expect(root.querySelector('li:last-child')?.textContent).toContain('Collector unavailable');
    expect(root.querySelector('[role=alert]')).toBeNull();
  });
});
