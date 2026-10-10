import { TestBed } from '@angular/core/testing';

import { OnboardingService } from './onboarding.service';

describe('OnboardingService', () => {
  let service: OnboardingService;

  beforeEach(() => {
    localStorage.clear();
    TestBed.configureTestingModule({});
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
});
