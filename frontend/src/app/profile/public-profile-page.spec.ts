import { ComponentFixture, TestBed } from '@angular/core/testing';
import { ActivatedRoute, provideRouter } from '@angular/router';
import { of, throwError } from 'rxjs';
import { vi } from 'vitest';

import { PublicProfileService } from '../core/public-profile.service';
import { PublicProfilePage } from './public-profile-page';

describe('PublicProfilePage', () => {
  afterEach(() => TestBed.resetTestingModule());

  it('renders only public allowlisted identity fields and safe links', async () => {
    const getPublic = vi.fn(() =>
      of({
        handle: 'collector-43',
        display_name: 'Коллекционер 43',
        bio: 'A public biography',
        location: 'Helsinki',
        interests: ['Soviet models'],
        links: [{ label: 'Reference', url: 'https://example.com' }],
        joined_at: '2026-09-17T00:00:00Z',
      }),
    );
    const fixture = await createFixture(getPublic);
    const root = fixture.nativeElement as HTMLElement;
    expect(root.textContent).toContain('Коллекционер 43');
    expect(root.textContent).toContain('@collector-43');
    expect(root.textContent).toContain('Soviet models');
    expect(root.querySelector('a[href="https://example.com"]')?.getAttribute('rel')).toContain(
      'noopener',
    );
    expect(root.textContent).not.toContain('email');
    expect(getPublic).toHaveBeenCalledWith('collector-43');
  });

  it('uses the same privacy-preserving unavailable state for absent and hidden profiles', async () => {
    const fixture = await createFixture(
      vi.fn(() => throwError(() => ({ status: 404 }))),
      true,
    );
    expect((fixture.nativeElement as HTMLElement).textContent).toContain(
      'may not exist, or the collector may have chosen to hide it',
    );
  });
});

async function createFixture(
  getPublic: ReturnType<typeof vi.fn>,
  notFound = false,
): Promise<ComponentFixture<PublicProfilePage>> {
  await TestBed.configureTestingModule({
    imports: [PublicProfilePage],
    providers: [
      provideRouter([]),
      {
        provide: ActivatedRoute,
        useValue: { snapshot: { paramMap: { get: () => 'collector-43' } } },
      },
      {
        provide: PublicProfileService,
        useValue: {
          getPublic,
          isNotFound: () => notFound,
          errorMessage: () => 'Profile unavailable',
        },
      },
    ],
  }).compileComponents();
  const fixture = TestBed.createComponent(PublicProfilePage);
  fixture.detectChanges();
  await fixture.whenStable();
  fixture.detectChanges();
  return fixture;
}
