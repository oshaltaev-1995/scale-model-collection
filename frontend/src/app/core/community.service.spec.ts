import { HttpErrorResponse, provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';

import { API_BASE_URL } from './api-base-url';
import { CommunityService } from './community.service';

describe('CommunityService', () => {
  let service: CommunityService;
  let http: HttpTestingController;

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [
        provideHttpClient(),
        provideHttpClientTesting(),
        { provide: API_BASE_URL, useValue: '/api/v1' },
      ],
    });
    service = TestBed.inject(CommunityService);
    http = TestBed.inject(HttpTestingController);
  });

  afterEach(() => http.verify());

  it('asks the author to edit problematic wording without implying an account restriction', () => {
    const error = new HttpErrorResponse({
      status: 422,
      error: { detail: { code: 'COMMUNITY_WORDING_REJECTED' } },
    });
    expect(service.errorMessage(error)).toBe(
      'This wording could be read as a threat or harassment. Please rephrase it before publishing.',
    );
  });

  it('shows the restriction deadline and handles a missing or invalid date', () => {
    const message = (expires_at?: string) =>
      service.errorMessage(
        new HttpErrorResponse({
          status: 403,
          error: { detail: { code: 'COMMUNITY_POSTING_RESTRICTED', expires_at } },
        }),
      );
    expect(message('2027-01-03T11:15:00Z')).toContain('Posting is restricted until Jan 3, 2027');
    expect(message()).toContain('temporarily');
    expect(message('bad date')).toBe(message());
  });

  it('sends a domain-neutral typed link when creating a Post', () => {
    service
      .create({
        body: 'Collector note',
        audience: 'followers',
        links: [{ kind: 'catalogue_item', target_id: 'catalogue-a', role: 'subject' }],
      })
      .subscribe();
    const request = http.expectOne('/api/v1/community/posts');
    expect(request.request.method).toBe('POST');
    expect(request.request.body).toEqual({
      body: 'Collector note',
      audience: 'followers',
      links: [{ kind: 'catalogue_item', target_id: 'catalogue-a', role: 'subject' }],
    });
    request.flush({});
  });

  it('uses opaque keyset cursors for author listing', () => {
    service.listAuthor('collector-name', 'opaque-cursor').subscribe();
    const request = http.expectOne(
      (candidate) =>
        candidate.url === '/api/v1/public-profiles/collector-name/posts' &&
        candidate.params.get('cursor') === 'opaque-cursor' &&
        candidate.params.get('limit') === '12',
    );
    expect(request.request.method).toBe('GET');
    request.flush({ items: [], next_cursor: null });
  });

  it('keeps feed candidate sources behind one stable page contract', () => {
    service.listFeed('following', 'feed-cursor').subscribe();
    const request = http.expectOne(
      (candidate) =>
        candidate.url === '/api/v1/community/feed/following' &&
        candidate.params.get('cursor') === 'feed-cursor' &&
        candidate.params.get('limit') === '12',
    );
    expect(request.request.method).toBe('GET');
    request.flush({ source: 'following', items: [], next_cursor: null, impression_tokens: {} });

    service.listFeed('for_you').subscribe();
    const personalized = http.expectOne(
      (candidate) =>
        candidate.url === '/api/v1/community/feed/for-you' &&
        candidate.params.get('limit') === '12',
    );
    expect(personalized.request.method).toBe('GET');
    personalized.flush({
      source: 'for_you',
      items: [],
      next_cursor: null,
      impression_tokens: {},
    });
  });

  it('uses typed private recommendation impression and preference endpoints', () => {
    service.acknowledgeImpressions(['signed-a', 'signed-b']).subscribe();
    const impressions = http.expectOne('/api/v1/community/feed/impressions');
    expect(impressions.request.method).toBe('POST');
    expect(impressions.request.body).toEqual({ tokens: ['signed-a', 'signed-b'] });
    impressions.flush({ accepted: 2 });

    service.setPostRecommendationPreference('post-a', 'not_interested').subscribe();
    const postPreference = http.expectOne('/api/v1/community/feed/preferences/posts/post-a');
    expect(postPreference.request.method).toBe('PUT');
    expect(postPreference.request.body).toEqual({ kind: 'not_interested' });
    postPreference.flush({ id: 'preference-a', kind: 'not_interested' });

    service.clearPostRecommendationPreference('post-a').subscribe();
    expectEmptyJsonDelete(
      http.expectOne('/api/v1/community/feed/preferences/posts/post-a').request,
    );

    service.suppressRecommendationAuthor('collector name').subscribe();
    const authorPreference = http.expectOne(
      '/api/v1/community/feed/preferences/authors/collector%20name',
    );
    expect(authorPreference.request.method).toBe('PUT');
    expect(authorPreference.request.body).toEqual({});
    authorPreference.flush({ id: 'preference-b', kind: 'suppress' });

    service.clearRecommendationAuthor('collector name').subscribe();
    expectEmptyJsonDelete(
      http.expectOne('/api/v1/community/feed/preferences/authors/collector%20name').request,
    );
  });

  it('keeps Post media behind the mediated upload-intent/finalize workflow', () => {
    service.createMediaIntent('post-a', 'image.jpg', 'image/jpeg').subscribe();
    const intent = http.expectOne('/api/v1/community/posts/post-a/media/upload-intent');
    expect(intent.request.body).toEqual({ filename: 'image.jpg', media_type: 'image/jpeg' });
    intent.flush({ media_id: 'media-a', upload: {} });

    service.finalizeMedia('media-a').subscribe();
    const finalize = http.expectOne('/api/v1/community/posts/media/media-a/finalize');
    expect(finalize.request.method).toBe('POST');
    finalize.flush({});
  });

  it('uses idempotent typed reaction/save endpoints and private keyset saves', () => {
    service.react('post-a').subscribe();
    const react = http.expectOne('/api/v1/community/posts/post-a/reaction');
    expect(react.request.method).toBe('PUT');
    react.flush({ viewer_reacted: true, reaction_count: 1 });

    service.unsave('post-a').subscribe();
    const unsave = http.expectOne('/api/v1/community/posts/post-a/save');
    expectEmptyJsonDelete(unsave.request);
    unsave.flush({ viewer_saved: false, saved_id: null });

    service.listSaved('save-cursor').subscribe();
    const saved = http.expectOne(
      (candidate) =>
        candidate.url === '/api/v1/community/saved' &&
        candidate.params.get('cursor') === 'save-cursor' &&
        candidate.params.get('limit') === '12',
    );
    expect(saved.request.method).toBe('GET');
    saved.flush({ items: [], next_cursor: null });
  });

  it('uses explicit empty JSON for destructive and idempotent DELETE contracts', () => {
    service.remove('post-a').subscribe();
    expectEmptyJsonDelete(http.expectOne('/api/v1/community/posts/post-a').request);

    service.unreact('post-a').subscribe();
    expectEmptyJsonDelete(http.expectOne('/api/v1/community/posts/post-a/reaction').request);

    service.removeSaved('saved-a').subscribe();
    expectEmptyJsonDelete(http.expectOne('/api/v1/community/saved/saved-a').request);

    service.removeComment('comment-a').subscribe();
    expectEmptyJsonDelete(http.expectOne('/api/v1/community/comments/comment-a').request);
  });

  it('sends bounded comments, replies, edits, and typed reports', () => {
    service.createComment('post-a', 'Collector observation', 'comment-root').subscribe();
    const comment = http.expectOne('/api/v1/community/posts/post-a/comments');
    expect(comment.request.body).toEqual({
      body: 'Collector observation',
      parent_comment_id: 'comment-root',
    });
    comment.flush({});

    service
      .updateComment(
        {
          id: 'comment-a',
          post_id: 'post-a',
          parent_comment_id: null,
          author: { state: 'active', handle: 'collector', display_name: 'Collector' },
          state: 'available',
          body: 'Old',
          created_at: '2026-10-10T00:00:00Z',
          updated_at: '2026-10-10T00:00:00Z',
          edited_at: null,
          is_owner: true,
        },
        'Edited',
      )
      .subscribe();
    const edit = http.expectOne('/api/v1/community/comments/comment-a');
    expect(edit.request.body).toEqual({
      body: 'Edited',
      expected_updated_at: '2026-10-10T00:00:00Z',
    });
    edit.flush({});

    service.reportPost('post-a', 'privacy_or_personal_information', 'Private data').subscribe();
    const report = http.expectOne('/api/v1/community/posts/post-a/reports');
    expect(report.request.body).toEqual({
      reason: 'privacy_or_personal_information',
      details: 'Private data',
    });
    report.flush({ report_id: 'report-a', created: true });
  });

  it('maps an obvious-spam rejection to a neutral collector-facing message', () => {
    const message = service.errorMessage(
      new HttpErrorResponse({
        status: 422,
        error: { detail: { code: 'COMMUNITY_CONTENT_REJECTED' } },
      }),
    );
    expect(message).toBe('This content could not be published. Review it and try again.');
  });
});

function expectEmptyJsonDelete(request: {
  method: string;
  body: unknown;
  headers: { get(name: string): string | null };
}): void {
  expect(request.method).toBe('DELETE');
  expect(request.body).toEqual({});
  expect(request.headers.get('Content-Type')).toBe('application/json');
}
