import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';

import { API_BASE_URL } from './api-base-url';
import { NotificationPreferencesService } from './notification-preferences.service';

describe('NotificationPreferencesService', () => {
  let service: NotificationPreferencesService;
  let http: HttpTestingController;

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [
        provideHttpClient(),
        provideHttpClientTesting(),
        { provide: API_BASE_URL, useValue: '/api/v1' },
      ],
    });
    service = TestBed.inject(NotificationPreferencesService);
    http = TestBed.inject(HttpTestingController);
  });

  afterEach(() => {
    http.verify();
    TestBed.resetTestingModule();
  });

  it('reads explicit effective defaults and updates one allowlisted type', () => {
    service.get().subscribe((result) => expect(result.item_comment_created).toBe(true));
    const get = http.expectOne('/api/v1/notification-preferences');
    expect(get.request.method).toBe('GET');
    get.flush({
      item_comment_created: true,
      comment_reply_created: true,
      mention_created: true,
      email_delivery_enabled: false,
    });

    service.update('comment_reply_created', false).subscribe((result) => {
      expect(result).toEqual({
        item_comment_created: true,
        comment_reply_created: false,
        mention_created: true,
        email_delivery_enabled: false,
      });
    });
    const update = http.expectOne('/api/v1/notification-preferences/comment_reply_created');
    expect(update.request.method).toBe('PUT');
    expect(update.request.body).toEqual({ enabled: false });
    update.flush({
      item_comment_created: true,
      comment_reply_created: false,
      mention_created: true,
      email_delivery_enabled: false,
    });

    service.update('email_delivery', true).subscribe((result) => {
      expect(result.email_delivery_enabled).toBe(true);
    });
    const emailUpdate = http.expectOne('/api/v1/notification-preferences/email_delivery');
    expect(emailUpdate.request.body).toEqual({ enabled: true });
    emailUpdate.flush({
      item_comment_created: true,
      comment_reply_created: false,
      mention_created: true,
      email_delivery_enabled: true,
    });
  });
});
