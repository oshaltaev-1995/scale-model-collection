import { HttpErrorResponse, provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';

import { API_BASE_URL } from './api-base-url';
import { DiscussionService } from './discussion.service';

describe('DiscussionService', () => {
  let service: DiscussionService;
  let http: HttpTestingController;

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [
        provideHttpClient(),
        provideHttpClientTesting(),
        { provide: API_BASE_URL, useValue: '/api/v1' },
      ],
    });
    service = TestBed.inject(DiscussionService);
    http = TestBed.inject(HttpTestingController);
  });

  afterEach(() => {
    http.verify();
    TestBed.resetTestingModule();
  });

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

  it('uses the canonical public Item route for bounded anonymous reads and creates', () => {
    service.list('collector name', 'item/id', 2).subscribe();
    const list = http.expectOne(
      (request) =>
        request.url === '/api/v1/public-profiles/collector%20name/items/item%2Fid/comments',
    );
    expect(list.request.method).toBe('GET');
    expect(list.request.params.get('page')).toBe('2');
    expect(list.request.params.get('page_size')).toBe('20');
    list.flush({ comments: [], page: 2, page_size: 20, total: 0, comment_count: 0 });

    service.create('collector name', 'item/id', 'Plain text').subscribe();
    const create = http.expectOne(
      '/api/v1/public-profiles/collector%20name/items/item%2Fid/comments',
    );
    expect(create.request.method).toBe('POST');
    expect(create.request.body).toEqual({ body: 'Plain text' });
    create.flush({
      kind: 'comment',
      id: 'comment-id',
      author: { handle: 'commenter', display_name: 'Commenter' },
      body: 'Plain text',
      created_at: '2026-09-24T10:00:00Z',
      edited_at: null,
      mentions: [],
    });
  });

  it('uses bounded root reply and author-owned edit routes', () => {
    service.listReplies('root/id', 2).subscribe();
    const list = http.expectOne((request) => request.url === '/api/v1/comments/root%2Fid/replies');
    expect(list.request.method).toBe('GET');
    expect(list.request.params.get('page')).toBe('2');
    expect(list.request.params.get('page_size')).toBe('20');
    list.flush({ replies: [], page: 2, page_size: 20, total: 0 });

    service.reply('root/id', 'Reply text').subscribe();
    const reply = http.expectOne('/api/v1/comments/root%2Fid/replies');
    expect(reply.request.method).toBe('POST');
    expect(reply.request.body).toEqual({ body: 'Reply text' });
    reply.flush({});

    service.edit('comment/id', 'Edited text').subscribe();
    const edit = http.expectOne('/api/v1/comments/comment%2Fid');
    expect(edit.request.method).toBe('PATCH');
    expect(edit.request.body).toEqual({ body: 'Edited text' });
    edit.flush({});
  });

  it('deletes only through the opaque comment id endpoint', () => {
    service.remove('comment/id').subscribe();
    const remove = http.expectOne('/api/v1/comments/comment%2Fid');
    expect(remove.request.method).toBe('DELETE');
    expect(remove.request.body).toEqual({});
    expect(remove.request.headers.get('Content-Type')).toBe('application/json');
    remove.flush(null);
  });
});
