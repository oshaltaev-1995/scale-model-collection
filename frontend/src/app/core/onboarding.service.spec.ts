import { TestBed } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';

import { OnboardingService } from './onboarding.service';
import { API_BASE_URL } from './api-base-url';

describe('OnboardingService', () => {
  let service: OnboardingService;

  beforeEach(() => {
    localStorage.clear();
    TestBed.configureTestingModule({
      providers: [
        provideHttpClient(),
        provideHttpClientTesting(),
        { provide: API_BASE_URL, useValue: '/api/v1' },
      ],
    });
    service = TestBed.inject(OnboardingService);
  });

  it('starts only for an empty collector without a local decision', () => {
    expect(service.shouldStartAutomatically('new-user', 0)).toBe(true);
    expect(service.shouldStartAutomatically('populated-user', 12)).toBe(false);
  });

  it('persists explicit skip independently per account', () => {
    service.dismiss('user-a');
    expect(service.shouldStartAutomatically('user-a', 0)).toBe(false);
    expect(service.state('user-a')?.outcome).toBe('skipped');
    expect(service.shouldStartAutomatically('user-b', 0)).toBe(true);
  });

  it('records a real first success without treating an open walkthrough as completion', () => {
    expect(service.state('collector')).toBeNull();
    service.complete('collector', 'import');
    expect(service.state('collector')?.outcome).toBe('import');
    expect(service.shouldStartAutomatically('collector', 0)).toBe(false);
  });

  it('fails open when stored state is malformed', () => {
    localStorage.setItem('oma-verstas.onboarding.v1.collector', '{broken');
    expect(service.shouldStartAutomatically('collector', 0)).toBe(true);
  });

  it('keeps an undecided account eligible for the optional introduction', () => {
    let state: unknown = 'pending';
    service.loadState('new-user').subscribe((value) => (state = value));
    TestBed.inject(HttpTestingController)
      .expectOne('/api/v1/account/onboarding')
      .flush({ version: 1, outcome: null, completed_at: null });

    expect(state).toBeNull();
    expect(service.shouldStartAutomatically('new-user', 0)).toBe(true);
  });
});
