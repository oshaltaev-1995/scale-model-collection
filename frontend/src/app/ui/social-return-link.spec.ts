import { signal } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { ActivatedRoute, convertToParamMap, provideRouter } from '@angular/router';
import { BehaviorSubject } from 'rxjs';
import { vi } from 'vitest';

import { AuthService } from '../core/auth.service';
import { SocialJourneyContextService } from '../core/social-journey-context.service';
import { SocialReturnLink } from './social-return-link';

describe('SocialReturnLink', () => {
  afterEach(() => TestBed.resetTestingModule());

  it('updates for the current route key and drops an account-mismatched context', async () => {
    const firstKey = '11111111-1111-4111-8111-111111111111';
    const secondKey = '22222222-2222-4222-8222-222222222222';
    const query = new BehaviorSubject(convertToParamMap({ socialReturn: firstKey }));
    const user = signal<{ id: string } | null>({ id: 'viewer-a' });
    const read = vi.fn((key: string, accountId: string) => {
      if (accountId !== 'viewer-a') return null;
      return key === firstKey
        ? {
            version: 1 as const,
            userId: accountId,
            savedAt: Date.now(),
            source: 'community' as const,
            feed: 'following' as const,
            pageCursors: [],
            scrollY: 0,
            focusId: 'post-a',
          }
        : {
            version: 1 as const,
            userId: accountId,
            savedAt: Date.now(),
            source: 'profile' as const,
            handle: 'collector-a',
            collectionsPage: 2,
            itemsPage: 3,
            pageCursors: [],
            scrollY: 0,
            focusId: 'message-action',
          };
    });
    await TestBed.configureTestingModule({
      imports: [SocialReturnLink],
      providers: [
        provideRouter([]),
        {
          provide: ActivatedRoute,
          useValue: { queryParamMap: query, snapshot: { queryParamMap: query.value } },
        },
        { provide: AuthService, useValue: { user } },
        {
          provide: SocialJourneyContextService,
          useValue: { read, validKey: () => true },
        },
      ],
    }).compileComponents();
    const fixture = TestBed.createComponent(SocialReturnLink);
    fixture.detectChanges();
    expect(
      (fixture.nativeElement.querySelector('a') as HTMLAnchorElement).getAttribute('href'),
    ).toBe(`/community?feed=following&socialReturn=${firstKey}`);

    query.next(convertToParamMap({ socialReturn: secondKey }));
    fixture.detectChanges();
    expect(
      (fixture.nativeElement.querySelector('a') as HTMLAnchorElement).getAttribute('href'),
    ).toBe(`/u/collector-a?collectionsPage=2&itemsPage=3&socialReturn=${secondKey}`);

    user.set({ id: 'viewer-b' });
    fixture.detectChanges();
    expect(fixture.nativeElement.querySelector('a')).toBeNull();
  });
});
