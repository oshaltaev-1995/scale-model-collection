import { signal } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';

import { AuthService } from '../core/auth.service';
import { DEMO_WORKSPACE } from '../core/workspace-scope';
import { CatalogueSectionActions } from './catalogue-section-actions';

describe('CatalogueSectionActions', () => {
  const viewer = signal<{ is_owner_admin: boolean } | null>(null);

  beforeEach(() => {
    viewer.set({ is_owner_admin: true });
    TestBed.configureTestingModule({
      imports: [CatalogueSectionActions],
      providers: [
        provideRouter([]),
        { provide: AuthService, useValue: { user: viewer } },
        { provide: DEMO_WORKSPACE, useValue: false },
      ],
    });
  });
  afterEach(() => TestBed.resetTestingModule());

  it.each([
    [
      'model',
      '/catalogue/manage/items/new',
      'Add a model',
      { manufacturer: 'maker-a', series: 'series-a', group: 'group-a' },
    ],
    [
      'series',
      '/catalogue/manage',
      'Create a series',
      { kind: 'series', create: '1', manufacturer: 'maker-a' },
    ],
    [
      'manufacturer',
      '/catalogue/manage',
      'Create a manufacturer',
      { kind: 'manufacturers', create: '1' },
    ],
  ] as const)(
    'opens contextual %s creation without mixing edit actions into the list',
    (action, path, label, query) => {
      const fixture = TestBed.createComponent(CatalogueSectionActions);
      fixture.componentRef.setInput('action', action);
      fixture.componentRef.setInput('manufacturerId', 'maker-a');
      fixture.componentRef.setInput('seriesId', 'series-a');
      fixture.componentRef.setInput('groupKey', 'group-a');
      fixture.componentRef.setInput('returnUrl', '/catalogue/search?maker=maker-a&page=2');
      fixture.detectChanges();
      const links = fixture.nativeElement.querySelectorAll('a') as NodeListOf<HTMLAnchorElement>;
      expect(links).toHaveLength(1);
      expect(links[0].textContent?.trim()).toBe(label);
      const target = new URL(links[0].getAttribute('href')!, 'https://example.test');
      expect(target.pathname).toBe(path);
      expect(Object.fromEntries(target.searchParams)).toEqual({
        ...query,
        return: '/catalogue/search?maker=maker-a&page=2',
      });
    },
  );

  it.each([null, { is_owner_admin: false }])(
    'does not expose creation without Owner access: %j',
    (user) => {
      viewer.set(user);
      const fixture = TestBed.createComponent(CatalogueSectionActions);
      fixture.componentRef.setInput('returnUrl', '/catalogue');
      fixture.detectChanges();
      expect(fixture.nativeElement.querySelector('a')).toBeNull();
    },
  );

  it('does not expose creation in the demo workspace even for an Owner', () => {
    TestBed.overrideProvider(DEMO_WORKSPACE, { useValue: true });
    const fixture = TestBed.createComponent(CatalogueSectionActions);
    fixture.componentRef.setInput('returnUrl', '/catalogue');
    fixture.detectChanges();
    expect(fixture.nativeElement.querySelector('a')).toBeNull();
  });
});
