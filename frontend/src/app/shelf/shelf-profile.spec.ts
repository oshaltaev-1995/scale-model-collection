import { signal } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { ActivatedRoute, convertToParamMap, provideRouter, Router } from '@angular/router';
import { of } from 'rxjs';
import { AuthService } from '../core/auth.service';
import { CollectionService } from '../core/collection.service';
import { ExchangeService } from '../core/exchange.service';
import { PostDraft } from '../core/post-draft';
import { ProfileAccessService } from '../core/profile-onboarding.service';
import { PublicProfileService } from '../core/public-profile.service';
import { ReleaseFeatures } from '../core/release-features';
import { RuntimeCapabilityService } from '../core/runtime-capability.service';
import { ShelfModelPage } from './shelf-model-page';

describe('Social actions on personal copies', () => {
  it('keeps duplicates private until a profile is active and blocks stale share handlers after deactivation', async () => {
    const params = convertToParamMap({ itemId: 'copy' });
    const row = {
      id: 'copy',
      name: 'Owned duplicate',
      lifecycle_status: 'owned',
      holding_role: 'duplicate',
      catalogue_item_id: 'base',
    };
    const active = signal(false);
    const getOwnerState = vi.fn(() => of({ offered: false }));
    const start = vi.fn();
    TestBed.configureTestingModule({
      providers: [
        provideRouter([]),
        {
          provide: ActivatedRoute,
          useValue: { paramMap: of(params), snapshot: { paramMap: params, queryParamMap: params } },
        },
        {
          provide: AuthService,
          useValue: { user: () => ({ id: 'user', default_collection_id: 'main' }) },
        },
        { provide: CollectionService, useValue: { getItem: () => of(row) } },
        { provide: ProfileAccessService, useValue: { active } },
        { provide: ReleaseFeatures, useValue: { socialEnabled: true } },
        {
          provide: RuntimeCapabilityService,
          useValue: {
            communityNetworkEnabled: signal(true),
            messagingExchangeEnabled: signal(true),
          },
        },
        { provide: PublicProfileService, useValue: {} },
        { provide: ExchangeService, useValue: { getOwnerState } },
        { provide: PostDraft, useValue: { start } },
      ],
    });
    const navigate = vi.spyOn(TestBed.inject(Router), 'navigate').mockResolvedValue(true);
    const fixture = TestBed.createComponent(ShelfModelPage);
    const root: HTMLElement = fixture.nativeElement;
    const settle = async () => {
      fixture.detectChanges();
      await fixture.whenStable();
      fixture.detectChanges();
    };
    await settle();
    expect(root.querySelector('.move-model')).not.toBeNull();
    expect(root.querySelector('app-listing-controls')).toBeNull();
    expect(root.textContent).not.toContain('Share in feed');
    expect(getOwnerState).not.toHaveBeenCalled();
    active.set(true);
    await settle();
    const share = [...root.querySelectorAll('button')].find((button) =>
      button.textContent?.includes('Share in feed'),
    )!;
    expect(share).toBeTruthy();
    await vi.waitFor(() => {
      fixture.detectChanges();
      expect(getOwnerState).toHaveBeenCalledExactlyOnceWith('copy');
      expect(root.textContent).toContain('Offer for exchange');
    });
    active.set(false);
    share.click();
    await settle();
    expect(start).not.toHaveBeenCalled();
    expect(navigate).not.toHaveBeenCalled();
    expect(root.querySelector('app-listing-controls')).toBeNull();
    expect(root.textContent).not.toContain('Share in feed');
  });
});
