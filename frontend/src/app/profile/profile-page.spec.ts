import { ComponentFixture, TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import { of } from 'rxjs';
import { vi } from 'vitest';

import { PublicProfileService } from '../core/public-profile.service';
import { ProfilePage } from './profile-page';

describe('ProfilePage', () => {
  let fixture: ComponentFixture<ProfilePage>;

  beforeEach(async () => {
    await TestBed.configureTestingModule({
      imports: [ProfilePage],
      providers: [
        provideRouter([]),
        {
          provide: PublicProfileService,
          useValue: {
            getOwn: () => of(profile()),
            create: vi.fn(),
            update: vi.fn(),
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
    updated_at: '2026-09-17T00:00:00Z',
    publication_consent_version: '2026-10-17',
    publication_consent_fields: ['handle', 'display_name'],
  };
}
