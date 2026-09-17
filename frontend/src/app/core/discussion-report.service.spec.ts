import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';

import { API_BASE_URL } from './api-base-url';
import { DiscussionReportService } from './discussion-report.service';

describe('DiscussionReportService', () => {
  let service: DiscussionReportService;
  let http: HttpTestingController;

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [
        provideHttpClient(),
        provideHttpClientTesting(),
        { provide: API_BASE_URL, useValue: '/api/v1' },
      ],
    });
    service = TestBed.inject(DiscussionReportService);
    http = TestBed.inject(HttpTestingController);
  });

  afterEach(() => http.verify());

  it('loads bounded owner state without a user identifier', () => {
    service.state(['comment-1', 'comment-2']).subscribe((state) => {
      expect(state.reported_comment_ids).toEqual(['comment-2']);
    });
    const request = http.expectOne(
      (candidate) =>
        candidate.url === '/api/v1/discussion-reports/state' &&
        candidate.params.getAll('comment_ids')?.join(',') === 'comment-1,comment-2',
    );
    expect(request.request.method).toBe('GET');
    request.flush({ reported_comment_ids: ['comment-2'] });
  });

  it('submits only reason and optional private details', () => {
    service.create('comment/1', 'other', '<script>plain text</script>').subscribe();
    const request = http.expectOne('/api/v1/comments/comment%2F1/reports');
    expect(request.request.method).toBe('POST');
    expect(request.request.body).toEqual({
      reason: 'other',
      details: '<script>plain text</script>',
    });
    expect(request.request.body.reporter_user_id).toBeUndefined();
    request.flush({ reported: true });
  });
});
