import { signal } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';

import { BehaviorSubject } from 'rxjs';
import { AdminService } from '../core/admin.service';
import { ModerationService } from '../core/moderation.service';
import { ReleaseFeatures } from '../core/release-features';
import { ManagementPage } from './management-page';

describe('ManagementPage', () => {
  it('offers five catalogue shortcuts and loads no lists on the landing page', () => {
    const registration = new BehaviorSubject({ inviteOnly: false, participation: true });
    const canModerate = signal(false);
    TestBed.configureTestingModule({
      imports: [ManagementPage],
      providers: [
        provideRouter([]),
        { provide: AdminService, useValue: { registrationControls: () => registration } },
        { provide: ReleaseFeatures, useValue: { socialEnabled: true } },
        { provide: ModerationService, useValue: { canModerate } },
      ],
    });
    const fixture = TestBed.createComponent(ManagementPage);
    fixture.detectChanges();
    const root = fixture.nativeElement as HTMLElement;
    const links = Array.from(root.querySelectorAll<HTMLAnchorElement>('.management-actions a'));
    expect(links.map((link) => [link.textContent?.trim(), link.getAttribute('href')])).toEqual([
      ['New manufacturer', '/catalogue/manage?kind=manufacturers&create=1&return=%2Fadmin'],
      ['New series', '/catalogue/manage?kind=series&create=1&return=%2Fadmin'],
      ['New model', '/catalogue/manage/items/new?return=%2Fadmin'],
      ['Catalogue groupings', '/admin/catalogue-groupings'],
      ['Catalogue archive', '/admin/catalogue-archive'],
    ]);
    expect(
      root.querySelector('a[href="/catalogue"], a[href="/catalogue/review"], .user-card'),
    ).toBeNull();
    expect(root.querySelector('a[href="/moderation"]')).toBeNull();
    expect(root.querySelector('a[href="/admin/invitations"]')).toBeNull();
    registration.next({ inviteOnly: true, participation: true });
    canModerate.set(true);
    fixture.detectChanges();
    expect(
      Array.from(root.querySelectorAll('.community-actions a'), (a) => a.getAttribute('href')),
    ).toEqual(['/admin/users', '/admin/invitations', '/moderation', '/admin/audit']);
  });
});
