import { signal } from '@angular/core';
import { ComponentFixture, TestBed } from '@angular/core/testing';
import { ActivatedRoute, convertToParamMap, provideRouter } from '@angular/router';
import { BehaviorSubject } from 'rxjs';

import { AuthService } from '../core/auth.service';
import { CollectorDirectoryContextService } from '../core/collector-directory-context.service';
import { CollectorDirectoryReturnLink } from './collector-directory-return-link';

describe('CollectorDirectoryReturnLink', () => {
  afterEach(() => {
    sessionStorage.clear();
    TestBed.resetTestingModule();
  });

  it('renders only an exact account-scoped return context', async () => {
    const key = '11111111-1111-4111-8111-111111111111';
    const params = new BehaviorSubject(
      convertToParamMap({
        directoryReturn: key,
        directoryQ: 'collector',
        directoryCursor: 'page-two',
      }),
    );
    const user = signal<{ id: string } | null>({ id: 'viewer-a' });
    await TestBed.configureTestingModule({
      imports: [CollectorDirectoryReturnLink],
      providers: [
        provideRouter([]),
        { provide: ActivatedRoute, useValue: { queryParamMap: params.asObservable() } },
        { provide: AuthService, useValue: { user } },
      ],
    }).compileComponents();
    const contexts = TestBed.inject(CollectorDirectoryContextService);
    contexts.save(key, {
      version: 1,
      userId: 'viewer-a',
      savedAt: Date.now(),
      query: 'collector',
      cursor: 'page-two',
      scrollY: 420,
      focusHandle: 'collector-one',
    });

    const fixture: ComponentFixture<CollectorDirectoryReturnLink> = TestBed.createComponent(
      CollectorDirectoryReturnLink,
    );
    fixture.detectChanges();
    const link = fixture.nativeElement.querySelector('a') as HTMLAnchorElement;
    expect(link.getAttribute('href')).toContain('/collectors?q=collector');
    expect(link.getAttribute('href')).toContain('cursor=page-two');
    expect(link.getAttribute('href')).toContain(`directoryReturn=${key}`);

    user.set({ id: 'viewer-b' });
    fixture.detectChanges();
    expect(fixture.nativeElement.querySelector('a')).toBeNull();
  });

  it('rejects URL state that does not match the stored context', async () => {
    const key = '11111111-1111-4111-8111-111111111111';
    await TestBed.configureTestingModule({
      imports: [CollectorDirectoryReturnLink],
      providers: [
        provideRouter([]),
        {
          provide: ActivatedRoute,
          useValue: {
            queryParamMap: new BehaviorSubject(
              convertToParamMap({
                directoryReturn: key,
                directoryQ: 'tampered',
              }),
            ),
          },
        },
        { provide: AuthService, useValue: { user: signal({ id: 'viewer-a' }) } },
      ],
    }).compileComponents();
    const contexts = TestBed.inject(CollectorDirectoryContextService);
    contexts.save(key, {
      version: 1,
      userId: 'viewer-a',
      savedAt: Date.now(),
      query: 'collector',
      cursor: null,
      scrollY: 0,
      focusHandle: 'collector-one',
    });
    const fixture = TestBed.createComponent(CollectorDirectoryReturnLink);
    fixture.detectChanges();
    expect(fixture.nativeElement.querySelector('a')).toBeNull();
  });
});
