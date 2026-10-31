import { ComponentFixture, TestBed } from '@angular/core/testing';
import { Location } from '@angular/common';
import { ActivatedRoute, convertToParamMap, provideRouter, Router } from '@angular/router';
import { BehaviorSubject, of, Subject, throwError } from 'rxjs';
import { signal } from '@angular/core';
import { vi } from 'vitest';

import { AuthService } from '../core/auth.service';
import { FollowService, IncomingFollowersPageResponse } from '../core/follow.service';
import { FollowersPage } from './followers-page';

describe('FollowersPage', () => {
  afterEach(() => {
    sessionStorage.clear();
    TestBed.resetTestingModule();
  });

  it('renders safe active identity and a detail-free private follower with an exact total', async () => {
    const { fixture } = await createFixture(vi.fn(() => of(page)));
    const root = fixture.nativeElement as HTMLElement;
    expect(root.textContent).toContain('Public Follower');
    expect(root.textContent).toContain('@public-follower');
    expect(root.textContent).toContain('Private follower');
    expect(root.querySelector('.followers-count strong')?.textContent).toBe('2');
    expect(root.textContent).not.toContain('private@example.com');
    expect(root.querySelector('a[href^="/u/public-follower"]')).not.toBeNull();
  });

  it('records bounded return state on the source URL before profile navigation', async () => {
    const { fixture } = await createFixture(vi.fn(() => of(page)));
    const location = TestBed.inject(Location);
    const replaceState = vi.spyOn(location, 'replaceState');
    (
      fixture.componentInstance as unknown as {
        rememberReturn(entry: typeof activeEntry): void;
      }
    ).rememberReturn(activeEntry);
    expect(replaceState).toHaveBeenCalledWith(
      expect.stringMatching(/^\/followers\?followersReturn=/u),
      '',
      null,
    );
  });

  it('keeps a confirmed removal absent when the authoritative refresh fails', async () => {
    const listIncoming = vi
      .fn()
      .mockReturnValueOnce(of(page))
      .mockReturnValueOnce(throwError(() => new Error('refresh failed')));
    const removeIncomingRelationship = vi.fn(() => of(undefined));
    const { fixture } = await createFixture(listIncoming, removeIncomingRelationship);
    const root = fixture.nativeElement as HTMLElement;
    const buttons = [...root.querySelectorAll<HTMLButtonElement>('button')].filter((button) =>
      button.textContent?.includes('Remove'),
    );
    buttons[0]?.click();
    await fixture.whenStable();
    fixture.detectChanges();

    expect(removeIncomingRelationship).toHaveBeenCalledWith(activeEntry.relationship_id);
    expect(root.textContent).not.toContain('Public Follower');
    expect(root.textContent).toContain('was removed, but the list could not be refreshed');
    expect(root.querySelector('.followers-count strong')?.textContent).toBe('1');
  });

  it('rejects malformed route state without broadening to the first page', async () => {
    const query = new BehaviorSubject(convertToParamMap({ cursor: 'bad!', unknown: '1' }));
    const listIncoming = vi.fn(() => of(page));
    const { fixture } = await createFixture(listIncoming, undefined, query);
    const root = fixture.nativeElement as HTMLElement;
    expect(listIncoming).not.toHaveBeenCalled();
    expect(root.textContent).toContain('link is no longer valid');
  });

  it('offers an explicit first-page recovery for a server-rejected opaque cursor', async () => {
    const query = new BehaviorSubject(convertToParamMap({ cursor: 'opaque-but-stale' }));
    const listIncoming = vi.fn(() => throwError(() => new Error('invalid cursor')));
    const { fixture } = await createFixture(listIncoming, undefined, query, undefined, () => true);
    const router = TestBed.inject(Router);
    const navigate = vi.spyOn(router, 'navigate').mockResolvedValue(true);
    const root = fixture.nativeElement as HTMLElement;
    root.querySelector<HTMLButtonElement>('.workspace-message button')?.click();
    expect(navigate).toHaveBeenCalledWith(['/followers']);
  });

  it('fences a previous account response and reloads for the new account', async () => {
    const first = new Subject<IncomingFollowersPageResponse>();
    const secondPage = {
      items: [{ ...activeEntry, relationship_id: '20000000-0000-4000-8000-000000000099' }],
      total: 1,
      next_cursor: null,
    };
    const listIncoming = vi
      .fn()
      .mockReturnValueOnce(first.asObservable())
      .mockReturnValueOnce(of(secondPage));
    const account = signal<{ id: string } | null>({ id: 'owner-a' });
    const { fixture } = await createFixture(listIncoming, undefined, undefined, account);
    account.set({ id: 'owner-b' });
    fixture.detectChanges();
    await fixture.whenStable();
    first.next(page);
    first.complete();
    fixture.detectChanges();

    const root = fixture.nativeElement as HTMLElement;
    expect(listIncoming).toHaveBeenCalledTimes(2);
    expect(root.querySelector('.followers-count strong')?.textContent).toBe('1');
    expect(root.textContent).not.toContain('Private follower');
  });
});

async function createFixture(
  listIncoming: ReturnType<typeof vi.fn>,
  removeIncomingRelationship: ReturnType<typeof vi.fn> = vi.fn(() => of(undefined)),
  query = new BehaviorSubject(convertToParamMap({})),
  account = signal<{ id: string } | null>({ id: 'owner-a' }),
  isIncomingCursorInvalid = () => false,
): Promise<{ fixture: ComponentFixture<FollowersPage> }> {
  const route = {
    queryParamMap: query.asObservable(),
    snapshot: {
      get queryParamMap() {
        return query.value;
      },
    },
  };
  await TestBed.configureTestingModule({
    imports: [FollowersPage],
    providers: [
      provideRouter([]),
      { provide: ActivatedRoute, useValue: route },
      { provide: AuthService, useValue: { user: account } },
      {
        provide: FollowService,
        useValue: {
          listIncoming,
          removeIncomingRelationship,
          isIncomingCursorInvalid,
          errorMessage: () => 'Follow request unavailable',
        },
      },
    ],
  }).compileComponents();
  const fixture = TestBed.createComponent(FollowersPage);
  fixture.detectChanges();
  await fixture.whenStable();
  fixture.detectChanges();
  return { fixture };
}

const activeEntry = {
  relationship_id: '10000000-0000-4000-8000-000000000051',
  followed_at: '2026-10-31T08:00:00Z',
  available: true,
  profile: {
    handle: 'public-follower',
    display_name: 'Public Follower',
    profile_path: '/u/public-follower',
  },
};

const page: IncomingFollowersPageResponse = {
  items: [
    activeEntry,
    {
      relationship_id: '10000000-0000-4000-8000-000000000052',
      followed_at: '2026-10-30T08:00:00Z',
      available: false,
      profile: null,
    },
  ],
  total: 2,
  next_cursor: null,
};
