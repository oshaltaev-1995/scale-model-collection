import { ComponentFixture, TestBed } from '@angular/core/testing';
import { ActivatedRoute, provideRouter } from '@angular/router';
import { convertToParamMap } from '@angular/router';
import { of } from 'rxjs';
import { vi } from 'vitest';

import { FollowService } from '../core/follow.service';
import { FollowingPage } from './following-page';

describe('FollowingPage', () => {
  afterEach(() => TestBed.resetTestingModule());

  it('lists only safe active identity fields and handles unavailable relationships', async () => {
    const fixture = await createFixture({
      items: [
        {
          relationship_id: '10000000-0000-4000-8000-000000000051',
          followed_at: '2026-09-20T10:00:00Z',
          available: true,
          profile: {
            handle: 'public-collector',
            display_name: 'Public Collector',
            bio: 'Public bio',
            location: null,
          },
        },
        {
          relationship_id: '10000000-0000-4000-8000-000000000052',
          followed_at: '2026-09-20T09:00:00Z',
          available: false,
          profile: null,
        },
      ],
      page: 1,
      page_size: 24,
      total: 2,
    });
    const text = (fixture.nativeElement as HTMLElement).textContent ?? '';
    expect(text).toContain('Public Collector');
    expect(text).toContain('@public-collector');
    expect(text).toContain('Profile unavailable');
    expect(text).not.toContain('private@example.com');
    expect(text).not.toContain('account status');
  });

  it('renders a recommendation-free empty state', async () => {
    const fixture = await createFixture({
      items: [],
      page: 1,
      page_size: 24,
      total: 0,
    });
    const text = (fixture.nativeElement as HTMLElement).textContent ?? '';
    expect(text).toContain('You are not following anyone yet');
    expect(text).not.toContain('Suggested');
    expect(text).not.toContain('People you may know');
  });
});

async function createFixture(result: {
  items: {
    relationship_id: string;
    followed_at: string;
    available: boolean;
    profile: {
      handle: string;
      display_name: string;
      bio: string | null;
      location: string | null;
    } | null;
  }[];
  page: number;
  page_size: number;
  total: number;
}): Promise<ComponentFixture<FollowingPage>> {
  await TestBed.configureTestingModule({
    imports: [FollowingPage],
    providers: [
      provideRouter([]),
      {
        provide: ActivatedRoute,
        useValue: { queryParamMap: of(convertToParamMap({})) },
      },
      {
        provide: FollowService,
        useValue: {
          list: vi.fn(() => of(result)),
          removeRelationship: vi.fn(() => of(undefined)),
          errorMessage: () => 'Follow unavailable',
        },
      },
    ],
  }).compileComponents();
  const fixture = TestBed.createComponent(FollowingPage);
  fixture.detectChanges();
  await fixture.whenStable();
  fixture.detectChanges();
  return fixture;
}
