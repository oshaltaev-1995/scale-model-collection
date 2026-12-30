import { ComponentFixture, TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import { Observable, of, Subject, throwError } from 'rxjs';
import { vi } from 'vitest';

import {
  NotificationPreferences,
  NotificationPreferenceKey,
  NotificationPreferencesService,
} from '../core/notification-preferences.service';
import { NotificationPreferencesPage } from './notification-preferences-page';

interface PreferencesServiceMock {
  get: () => Observable<NotificationPreferences>;
  update: (
    type: NotificationPreferenceKey,
    enabled: boolean,
  ) => Observable<NotificationPreferences>;
  loadErrorMessage: (error: unknown) => string;
  updateErrorMessage: () => string;
}

describe('NotificationPreferencesPage', () => {
  afterEach(() => TestBed.resetTestingModule());

  it('renders current event preferences and the default-off email channel', async () => {
    const { fixture } = await render({
      item_comment_created: true,
      comment_reply_created: true,
      mention_created: true,
      email_delivery_enabled: false,
    });
    const element = fixture.nativeElement as HTMLElement;
    const controls = [...element.querySelectorAll<HTMLInputElement>('input[type="checkbox"]')];
    expect(controls).toHaveLength(4);
    expect(element.querySelector('app-account-nav')).not.toBeNull();
    expect(element.querySelectorAll('.preference-grid section')).toHaveLength(2);
    expect(controls.slice(0, 3).every((control) => control.checked)).toBe(true);
    expect(controls[3].checked).toBe(false);
    expect(element.textContent).toContain('Comments on my items');
    expect(element.textContent).toContain('Replies to my comments');
    expect(element.textContent).toContain('Mentions');
    expect(element.textContent).toContain('Email notifications');
    expect(element.textContent).toContain('Send email copies');
  });

  it('saves each setting independently from the authoritative response', async () => {
    const { fixture, service } = await render({
      item_comment_created: true,
      comment_reply_created: true,
      mention_created: true,
      email_delivery_enabled: false,
    });
    const commentToggle = fixture.nativeElement.querySelector(
      '#item-comment-notifications',
    ) as HTMLInputElement;
    commentToggle.click();
    fixture.detectChanges();
    expect(service.update).toHaveBeenCalledWith('item_comment_created', false);
    expect(commentToggle.checked).toBe(false);
    expect(
      (fixture.nativeElement.querySelector('#comment-reply-notifications') as HTMLInputElement)
        .checked,
    ).toBe(true);
    expect((fixture.nativeElement as HTMLElement).textContent).toContain(
      'Notification settings saved',
    );
  });

  it('disables concurrent changes and restores authoritative state after failure', async () => {
    const pending = new Subject<NotificationPreferences>();
    const { fixture } = await render(
      {
        item_comment_created: true,
        comment_reply_created: false,
        mention_created: true,
        email_delivery_enabled: false,
      },
      { update: vi.fn(() => pending.asObservable()) },
    );
    const commentToggle = fixture.nativeElement.querySelector(
      '#item-comment-notifications',
    ) as HTMLInputElement;
    commentToggle.click();
    fixture.detectChanges();
    expect(
      [...(fixture.nativeElement as HTMLElement).querySelectorAll<HTMLInputElement>('input')].every(
        (control) => control.disabled,
      ),
    ).toBe(true);
    pending.error(new Error('offline'));
    fixture.detectChanges();
    expect(commentToggle.checked).toBe(true);
    expect((fixture.nativeElement as HTMLElement).textContent).toContain(
      'Unable to save notification settings',
    );
  });

  it('distinguishes loading failure and retry from a loaded settings form', async () => {
    const responses = [
      throwError(() => new Error('offline')),
      of({
        item_comment_created: true,
        comment_reply_created: true,
        mention_created: true,
        email_delivery_enabled: false,
      }),
    ];
    const failed = await render(
      {
        item_comment_created: true,
        comment_reply_created: true,
        mention_created: true,
        email_delivery_enabled: false,
      },
      { get: vi.fn(() => responses.shift()!) },
    );
    expect((failed.fixture.nativeElement as HTMLElement).textContent).toContain(
      'Unable to load notification settings',
    );
    (
      failed.fixture.nativeElement.querySelector('.retry-action button') as HTMLButtonElement
    ).click();
    failed.fixture.detectChanges();
    expect(failed.service.get).toHaveBeenCalledTimes(2);
    expect(failed.fixture.nativeElement.querySelectorAll('input')).toHaveLength(4);
  });
});

async function render(
  initial: NotificationPreferences,
  overrides: Partial<PreferencesServiceMock> = {},
): Promise<{
  fixture: ComponentFixture<NotificationPreferencesPage>;
  service: PreferencesServiceMock;
}> {
  const service: PreferencesServiceMock = {
    get: vi.fn(() => of(initial)),
    update: vi.fn((type, enabled) =>
      of({
        ...initial,
        [type === 'email_delivery' ? 'email_delivery_enabled' : type]: enabled,
      }),
    ),
    loadErrorMessage: vi.fn(() => 'Unable to load notification settings'),
    updateErrorMessage: vi.fn(() => 'Unable to save notification settings'),
    ...overrides,
  };
  await TestBed.configureTestingModule({
    imports: [NotificationPreferencesPage],
    providers: [provideRouter([]), { provide: NotificationPreferencesService, useValue: service }],
  }).compileComponents();
  const fixture = TestBed.createComponent(NotificationPreferencesPage);
  fixture.detectChanges();
  await fixture.whenStable();
  fixture.detectChanges();
  return { fixture, service };
}
