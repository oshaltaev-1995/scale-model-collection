import { ComponentFixture, TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import { of, Subject, throwError } from 'rxjs';
import { vi } from 'vitest';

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
    expect(root.textContent).toContain('email and private collection data are never shown');
    expect(root.querySelector<HTMLInputElement>('[name="handle"]')?.readOnly).toBe(true);
    expect(root.textContent).toContain('It cannot be changed later.');
    const confirmation = root.querySelector<HTMLInputElement>('[name="consentConfirmed"]');
    expect(confirmation?.checked).toBe(false);
    expect(root.textContent).toContain('This is separate from the Terms.');
    expect(root.textContent).toContain('Show my profile in collector search');
    expect(root.textContent).toContain('does not hide an active profile from its direct link');
    expect(root.textContent).toContain('Who can start a new conversation?');
    expect(root.textContent).toContain('you currently follow them');
    expect(root.querySelector<HTMLInputElement>('input[value="people_i_follow"]')?.checked).toBe(
      true,
    );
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
