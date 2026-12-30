import { ComponentFixture, TestBed } from '@angular/core/testing';
import { ActivatedRoute, convertToParamMap, provideRouter, Router } from '@angular/router';
import { of, Subject, throwError } from 'rxjs';
import { vi } from 'vitest';

import { AuthService } from '../core/auth.service';
import { ProfileAccessService } from '../core/profile-onboarding.service';
import { ReleaseFeatures } from '../core/release-features';
import { PublicProfileService } from '../core/public-profile.service';
import { ProfilePage } from './profile-page';

describe('ProfilePage', () => {
  let fixture: ComponentFixture<ProfilePage>;
  const update = vi.fn();

  beforeEach(async () => {
    update.mockReset();
    await TestBed.configureTestingModule({
      imports: [ProfilePage],
      providers: [
        provideRouter([]),
        {
          provide: PublicProfileService,
          useValue: {
            getOwn: () => of(profile()),
            create: vi.fn(),
            update,
            revokePublicationConsent: vi.fn(),
            isNotFound: () => false,
            errorMessage: () => 'Profile unavailable',
          },
        },
      ],
    }).compileComponents();
    fixture = TestBed.createComponent(ProfilePage);
    fixture.detectChanges();
    await fixture.whenStable();
    fixture.detectChanges();
  });

  afterEach(() => TestBed.resetTestingModule());

  it('makes opt-in visibility explicit and keeps the permanent handle read-only', () => {
    const root = fixture.nativeElement as HTMLElement;
    expect(root.textContent).toContain('Active — visible to anyone with the link.');
    const about = root.querySelector<HTMLButtonElement>('.settings-title .info-trigger')!;
    expect(about.getAttribute('aria-expanded')).toBe('false');
    about.click();
    fixture.detectChanges();
    expect(root.textContent).toContain('email and private information stay hidden');
    expect(root.querySelector<HTMLInputElement>('[name="handle"]')?.readOnly).toBe(true);
    expect(root.textContent).toContain('It cannot be changed later.');
    const confirmation = root.querySelector<HTMLInputElement>('[name="consentConfirmed"]');
    expect(confirmation?.checked).toBe(false);
    expect(root.textContent).toContain('This is separate from the Terms.');
    expect(root.textContent).toContain('Show my profile in collector search');
    root.querySelector<HTMLButtonElement>('.directory-preference .info-trigger')!.click();
    fixture.detectChanges();
    expect(root.textContent).toContain('does not hide an active profile from its direct link');
    expect(root.textContent).toContain('Who can start a new conversation?');
    expect(root.textContent).toContain('active Exchange offers');
    expect(root.textContent).not.toContain('one request');
    root.querySelector<HTMLButtonElement>('.message-preference .info-trigger')!.click();
    fixture.detectChanges();
    expect(root.querySelectorAll('[role="note"]')).toHaveLength(1);
    expect(root.querySelector('[role="note"]')?.textContent).toContain('one request');
    expect(root.querySelector<HTMLInputElement>('input[value="people_i_follow"]')?.checked).toBe(
      true,
    );
  });

  it('keeps unsaved edits when hiding a profile and resets consent confirmation', async () => {
    update.mockReturnValueOnce(of({ ...profile(), status: 'inactive' }));
    const root = fixture.nativeElement as HTMLElement;
    const name = root.querySelector<HTMLInputElement>('[name="displayName"]')!;
    name.value = 'Draft';
    name.dispatchEvent(new Event('input'));
    const policy = root.querySelector<HTMLInputElement>('input[value="nobody"]')!;
    policy.click();
    const confirmation = root.querySelector<HTMLInputElement>('[name="consentConfirmed"]')!;
    confirmation.click();
    fixture.detectChanges();
    await fixture.whenStable();
    expect(confirmation.checked).toBe(true);
    root.querySelector<HTMLButtonElement>('.visibility-row button')!.click();
    await fixture.whenStable();
    fixture.detectChanges();
    await fixture.whenStable();

    expect(update).toHaveBeenCalledWith({
      expected_updated_at: '2026-09-17T00:00:00Z',
      active: false,
      publication_consent: undefined,
    });
    expect(name.value).toBe('Draft');
    expect(policy.checked).toBe(true);
    expect(confirmation.checked).toBe(false);
    expect(root.querySelector('.profile-preview')).toBeNull();
    expect(root.querySelector('.directory-preference, .message-preference')).toBeNull();
  });

  it('updates only the directory preference without discarding an unsaved profile draft', async () => {
    update.mockReturnValueOnce(
      of({
        ...profile(),
        directory_discoverable: true,
        updated_at: '2026-09-17T00:01:00Z',
      }),
    );
    const root = fixture.nativeElement as HTMLElement;
    const displayName = root.querySelector<HTMLInputElement>('[name="displayName"]');
    const directory = root.querySelector<HTMLInputElement>('[name="directoryDiscoverable"]');
    expect(displayName).not.toBeNull();
    expect(directory).not.toBeNull();
    displayName!.value = 'Unsaved collector draft';
    displayName!.dispatchEvent(new Event('input'));
    directory!.click();
    await fixture.whenStable();
    fixture.detectChanges();

    expect(update).toHaveBeenCalledWith({
      expected_updated_at: '2026-09-17T00:00:00Z',
      directory_discoverable: true,
    });
    expect(root.querySelector<HTMLInputElement>('[name="displayName"]')?.value).toBe(
      'Unsaved collector draft',
    );
    expect(root.textContent).toContain('can now appear in collector search');
  });

  it('keeps the stored preference and draft intact when the preference save fails', async () => {
    update.mockReturnValueOnce(throwError(() => new Error('offline')));
    const root = fixture.nativeElement as HTMLElement;
    const displayName = root.querySelector<HTMLInputElement>('[name="displayName"]');
    const directory = root.querySelector<HTMLInputElement>('[name="directoryDiscoverable"]');
    displayName!.value = 'Draft survives failure';
    displayName!.dispatchEvent(new Event('input'));
    directory!.click();
    await fixture.whenStable();
    fixture.detectChanges();

    expect(directory!.checked).toBe(false);
    expect(displayName!.value).toBe('Draft survives failure');
    expect(root.textContent).toContain('Profile unavailable');
    expect(root.textContent).not.toContain('can now appear in collector search');
  });

  it('updates only the incoming-message policy without discarding an unsaved profile draft', async () => {
    update.mockReturnValueOnce(
      of({
        ...profile(),
        incoming_message_policy: 'any_active_profile' as const,
        updated_at: '2026-09-17T00:02:00Z',
      }),
    );
    const root = fixture.nativeElement as HTMLElement;
    const displayName = root.querySelector<HTMLInputElement>('[name="displayName"]')!;
    displayName.value = 'Unsaved messaging draft';
    displayName.dispatchEvent(new Event('input'));
    root.querySelector<HTMLInputElement>('input[value="any_active_profile"]')!.click();
    fixture.detectChanges();
    const save = [...root.querySelectorAll('button')].find((button) =>
      button.textContent?.includes('Save conversation preference'),
    )!;
    save.click();
    await fixture.whenStable();
    fixture.detectChanges();

    expect(update).toHaveBeenCalledWith({
      expected_updated_at: '2026-09-17T00:00:00Z',
      incoming_message_policy: 'any_active_profile',
    });
    expect(displayName.value).toBe('Unsaved messaging draft');
    expect(root.textContent).toContain('preference for new conversations was saved');
  });

  it('restores the stored incoming-message policy and draft after a save failure', async () => {
    update.mockReturnValueOnce(throwError(() => new Error('offline')));
    const root = fixture.nativeElement as HTMLElement;
    const displayName = root.querySelector<HTMLInputElement>('[name="displayName"]')!;
    displayName.value = 'Message policy draft survives';
    displayName.dispatchEvent(new Event('input'));
    root.querySelector<HTMLInputElement>('input[value="nobody"]')!.click();
    fixture.detectChanges();
    const save = [...root.querySelectorAll('button')].find((button) =>
      button.textContent?.includes('Save conversation preference'),
    )!;
    save.click();
    await fixture.whenStable();
    fixture.detectChanges();

    expect(root.querySelector<HTMLInputElement>('input[value="people_i_follow"]')?.checked).toBe(
      true,
    );
    expect(displayName.value).toBe('Message policy draft survives');
    expect(root.textContent).toContain('Profile unavailable');
  });

  it('preserves an unsaved conversation-policy draft when public profile fields are saved', async () => {
    const response = new Subject<ReturnType<typeof profile>>();
    update.mockReturnValueOnce(response.asObservable());
    const root = fixture.nativeElement as HTMLElement;
    root.querySelector<HTMLInputElement>('input[value="nobody"]')!.click();
    const displayName = root.querySelector<HTMLInputElement>('[name="displayName"]')!;
    displayName.value = 'Saved public name';
    displayName.dispatchEvent(new Event('input'));
    root.querySelector<HTMLInputElement>('[name="consentConfirmed"]')!.click();
    [...root.querySelectorAll<HTMLButtonElement>('button')]
      .find((button) => button.textContent?.includes('Save profile'))!
      .click();
    response.next({
      ...profile(),
      display_name: 'Saved public name',
      updated_at: '2026-09-17T00:03:00Z',
    });
    response.complete();
    await fixture.whenStable();
    fixture.detectChanges();

    const component = fixture.componentInstance as unknown as {
      incomingMessagePolicy(): 'people_i_follow' | 'any_active_profile' | 'nobody';
    };
    expect(component.incomingMessagePolicy()).toBe('nobody');
    expect(root.querySelector<HTMLInputElement>('input[value="nobody"]')?.checked).toBe(true);
    expect(root.querySelector<HTMLInputElement>('input[value="people_i_follow"]')?.checked).toBe(
      false,
    );
    expect(root.textContent).toContain('public profile was saved');
  });

  it('does not replace newer public-profile edits with an older save response', async () => {
    const response = new Subject<ReturnType<typeof profile>>();
    update.mockReturnValueOnce(response.asObservable());
    const root = fixture.nativeElement as HTMLElement;
    const displayName = root.querySelector<HTMLInputElement>('[name="displayName"]')!;
    displayName.value = 'Submitted name';
    displayName.dispatchEvent(new Event('input'));
    root.querySelector<HTMLInputElement>('[name="consentConfirmed"]')!.click();
    [...root.querySelectorAll<HTMLButtonElement>('button')]
      .find((button) => button.textContent?.includes('Save profile'))!
      .click();

    displayName.value = 'Newer unsaved name';
    displayName.dispatchEvent(new Event('input'));
    response.next({
      ...profile(),
      display_name: 'Submitted name',
      updated_at: '2026-09-17T00:04:00Z',
    });
    response.complete();
    await fixture.whenStable();
    fixture.detectChanges();

    expect(displayName.value).toBe('Newer unsaved name');
    expect(root.textContent).toContain('public profile was saved');
  });
});

function profile() {
  return {
    handle: 'collector-43',
    display_name: 'Collector',
    bio: null,
    location: null,
    interests: [],
    links: [],
    joined_at: '2026-09-17T00:00:00Z',
    status: 'active' as const,
    directory_discoverable: false,
    incoming_message_policy: 'people_i_follow' as const,
    updated_at: '2026-09-17T00:00:00Z',
    publication_consent_version: '2026-10-17',
    publication_consent_fields: ['handle', 'display_name'],
  };
}

describe('Optional public profile setup', () => {
  const getOwn = vi.fn();
  const create = vi.fn();
  const update = vi.fn();
  let fixture: ComponentFixture<ProfilePage>;
  let root: HTMLElement;
  let access: ProfileAccessService;

  async function render(welcome = true) {
    await TestBed.configureTestingModule({
      imports: [ProfilePage],
      providers: [
        provideRouter([]),
        { provide: ReleaseFeatures, useValue: { socialEnabled: true } },
        { provide: AuthService, useValue: { user: () => ({ id: 'new-viewer' }) } },
        {
          provide: ActivatedRoute,
          useValue: {
            snapshot: { queryParamMap: convertToParamMap(welcome ? { welcome: 'profile' } : {}) },
          },
        },
        {
          provide: PublicProfileService,
          useValue: {
            getOwn,
            create,
            update,
            isNotFound: (error: number) => error === 404,
            errorMessage: () => 'Unavailable',
          },
        },
      ],
    }).compileComponents();
    access = TestBed.inject(ProfileAccessService);
    fixture = TestBed.createComponent(ProfilePage);
    root = fixture.nativeElement;
    fixture.detectChanges();
    await fixture.whenStable();
    fixture.detectChanges();
  }

  beforeEach(() => {
    getOwn.mockReset().mockReturnValue(throwError(() => 404));
    create.mockReset().mockReturnValue(of(profile()));
    update.mockReset().mockReturnValue(of(profile()));
  });
  afterEach(() => TestBed.resetTestingModule());

  function click(selector: string) {
    root.querySelector<HTMLButtonElement>(selector)!.click();
    fixture.detectChanges();
  }

  function fill(name: string, value: string) {
    const input = root.querySelector<HTMLInputElement>('[name="' + name + '"]')!;
    input.value = value;
    input.dispatchEvent(new Event('input'));
    fixture.detectChanges();
  }

  it('explains benefits, confirms postponement, then continues privately without creating anything', async () => {
    await render();
    const navigate = vi.spyOn(TestBed.inject(Router), 'navigateByUrl').mockResolvedValue(true);
    expect(root.querySelector('dialog')?.textContent).toContain('Join the community?');
    expect(root.querySelector('dialog')?.textContent).toContain('A public profile is optional.');
    expect(root.querySelector('dialog')?.textContent).toContain('shared collections');
    expect(root.querySelector('app-account-nav a[href="/profile"]')?.textContent).toContain(
      'Create public profile',
    );
    expect(root.querySelector('app-account-nav a[href="/notifications/preferences"]')).toBeNull();
    click('dialog .cancel');
    expect(root.querySelector('dialog')?.textContent).toContain(
      'Continue without a public profile?',
    );
    expect(navigate).not.toHaveBeenCalled();
    click('dialog .confirm');
    expect(navigate).toHaveBeenCalledWith('/collections', { replaceUrl: true });
    expect(create).not.toHaveBeenCalled();
    expect(access.postponed()).toBe(true);
    expect(fixture.componentInstance.canDeactivate()).toBe(true);
  });

  it('guards navigation without discarding the draft on cancel', async () => {
    await render();
    click('dialog .confirm');
    fill('displayName', 'My draft');
    const cancel = fixture.componentInstance.canDeactivate();
    fixture.detectChanges();
    click('dialog .cancel');
    expect(await cancel).toBe(false);
    expect(root.querySelector<HTMLInputElement>('[name="displayName"]')?.value).toBe('My draft');
    expect(access.postponed()).toBe(false);
    const allow = fixture.componentInstance.canDeactivate();
    fixture.detectChanges();
    click('dialog .confirm');
    expect(await allow).toBe(true);
    expect(access.postponed()).toBe(true);
  });

  it('allows later creation from Settings, then updates access after create and hide', async () => {
    await render(false);
    expect(root.querySelector('dialog, [name="links"], [name="removeLinks"]')).toBeNull();
    expect(root.querySelector('app-account-nav a[href="/privacy"]')).not.toBeNull();
    expect(root.querySelectorAll('app-account-nav a')).toHaveLength(3);
    fill('handle', 'collector-43');
    fill('displayName', 'Collector');
    click('.profile-form button[type="submit"]');
    expect(create).not.toHaveBeenCalled();
    const fields = root.querySelectorAll<HTMLInputElement>('.consent-field-grid input');
    fields[0].click();
    fields[1].click();
    click('[name="consentConfirmed"]');
    click('.profile-form button[type="submit"]');
    await fixture.whenStable();
    fixture.detectChanges();
    expect(create).toHaveBeenCalledWith(
      expect.objectContaining({ links: [], handle: 'collector-43' }),
    );
    expect(access.active()).toBe(true);
    expect(root.querySelectorAll('app-account-nav a')).toHaveLength(4);
    expect(
      root.querySelector('app-account-nav a[href="/notifications/preferences"]'),
    ).not.toBeNull();
    update.mockReturnValueOnce(of({ ...profile(), status: 'inactive' }));
    click('.visibility-row button');
    expect(access.active()).toBe(false);
    expect(root.querySelector('app-account-nav a[href="/notifications/preferences"]')).toBeNull();
    expect(root.querySelector('app-account-nav a[href="/profile"]')?.textContent?.trim()).toBe(
      'Public profile',
    );
  });

  it('leaves legacy links alone until the owner explicitly requests removal', async () => {
    const legacy = {
      ...profile(),
      links: [{ label: 'Legacy', url: 'https://example.test/' }],
      publication_consent_fields: ['handle', 'display_name', 'links'],
    };
    getOwn.mockReturnValueOnce(of(legacy));
    update.mockReturnValueOnce(of(legacy));
    await render(false);
    expect(root.querySelector('[name="links"]')).toBeNull();
    expect(root.textContent).not.toContain('https://example.test/');
    click('[name="consentConfirmed"]');
    click('.profile-form button[type="submit"]');
    expect(update.mock.calls[0][0]).not.toHaveProperty('links');
    await fixture.whenStable();
    click('[name="removeLinks"]');
    click('[name="consentConfirmed"]');
    click('.profile-form button[type="submit"]');
    expect(update.mock.calls[1][0]).toMatchObject({
      links: [],
      publication_consent: { fields: ['handle', 'display_name'] },
    });
  });

  it('prevents a failed lookup from presenting an empty registration form', async () => {
    getOwn.mockReturnValueOnce(throwError(() => 503));
    await render();
    expect(root.querySelector('dialog, .profile-form')).toBeNull();
    expect(root.querySelector('[role="alert"]')?.textContent).toContain('Unavailable');
  });
});
