import { ComponentFixture, TestBed } from '@angular/core/testing';
import { provideRouter, Router } from '@angular/router';
import { Signal, signal, WritableSignal } from '@angular/core';
import { of } from 'rxjs';
import { vi } from 'vitest';

import { AuthService } from '../core/auth.service';
import { OnboardingService } from '../core/onboarding.service';
import { RuntimeCapabilityService } from '../core/runtime-capability.service';
import { ThemeService } from '../core/theme.service';
import { OnboardingPage } from './onboarding-page';

interface OnboardingHarness {
  stepIndex: WritableSignal<number>;
  choosingPath: Signal<boolean>;
  steps: Signal<string[]>;
  currentStep: Signal<string>;
  next(): void;
  previous(): void;
  showPaths(): void;
  skip(): void;
}

describe('OnboardingPage', () => {
  let fixture: ComponentFixture<OnboardingPage>;
  let page: OnboardingHarness;
  let communityEnabled: ReturnType<typeof signal<boolean>>;
  let exchangeEnabled: ReturnType<typeof signal<boolean>>;
  let onboarding: { dismiss: ReturnType<typeof vi.fn> };

  beforeEach(async () => {
    communityEnabled = signal(false);
    exchangeEnabled = signal(false);
    onboarding = { dismiss: vi.fn() };
    await TestBed.configureTestingModule({
      imports: [OnboardingPage],
      providers: [
        provideRouter([]),
        { provide: AuthService, useValue: { user: () => ({ id: 'collector-a' }) } },
        { provide: OnboardingService, useValue: onboarding },
        {
          provide: RuntimeCapabilityService,
          useValue: {
            communityNetworkEnabled: communityEnabled,
            messagingExchangeEnabled: exchangeEnabled,
            load: () => of(false),
          },
        },
        { provide: ThemeService, useValue: { effective: signal('light') } },
      ],
    }).compileComponents();
    fixture = TestBed.createComponent(OnboardingPage);
    page = fixture.componentInstance as unknown as OnboardingHarness;
    fixture.detectChanges();
  });

  it('omits unavailable capabilities from one adaptable sequence', () => {
    expect(page.steps()).toEqual(['welcome', 'collection', 'catalogue', 'start']);
    expect(fixture.nativeElement.textContent).toContain('Your collection, understood.');

    communityEnabled.set(true);
    exchangeEnabled.set(true);
    fixture.detectChanges();
    expect(page.steps()).toEqual([
      'welcome',
      'collection',
      'catalogue',
      'community',
      'exchange',
      'start',
    ]);
  });

  it('uses semantic step context and reveals real import/manual destinations only after the CTA', () => {
    page.stepIndex.set(page.steps().length - 1);
    fixture.detectChanges();
    expect(fixture.nativeElement.textContent).toContain('Start your collection');
    expect(fixture.nativeElement.querySelectorAll('.path-card')).toHaveLength(0);

    page.showPaths();
    fixture.detectChanges();
    const links = [...fixture.nativeElement.querySelectorAll('.path-card')].map(
      (link: HTMLAnchorElement) => link.getAttribute('href'),
    );
    expect(links).toContain('/transfers?gettingStarted=1');
    expect(links).toContain('/collections?quickAdd=1&gettingStarted=1');
    expect(fixture.nativeElement.textContent).toContain('review every result');
  });

  it('renders the prepared transparent scenes for steps two through five', () => {
    communityEnabled.set(true);
    exchangeEnabled.set(true);

    page.stepIndex.set(1);
    fixture.detectChanges();
    expect(fixture.nativeElement.textContent).toContain('Your whole collection, close at hand.');
    expect(fixture.nativeElement.querySelector('.onboarding-scene img')?.getAttribute('src')).toBe(
      'onboarding/collection-scene.webp',
    );
    expect(fixture.nativeElement.querySelector('.editorial-diagram')).toBeNull();

    page.stepIndex.set(2);
    fixture.detectChanges();
    expect(fixture.nativeElement.textContent).toContain('More behind every model.');
    expect(fixture.nativeElement.querySelector('.onboarding-scene img')?.getAttribute('src')).toBe(
      'onboarding/catalogue-scene.webp',
    );

    page.stepIndex.set(3);
    fixture.detectChanges();
    expect(fixture.nativeElement.textContent).toContain('Share and connect.');
    expect(fixture.nativeElement.querySelector('.onboarding-scene img')?.getAttribute('src')).toBe(
      'onboarding/community-scene.webp',
    );

    page.stepIndex.set(4);
    fixture.detectChanges();
    expect(fixture.nativeElement.textContent).toContain('Find models ready to exchange.');
    expect(fixture.nativeElement.querySelector('.onboarding-scene img')?.getAttribute('src')).toBe(
      'onboarding/exchange-scene.webp',
    );

    page.stepIndex.set(5);
    fixture.detectChanges();
    const title = fixture.nativeElement.querySelector('.ready-title') as HTMLElement;
    expect(title.textContent?.replace(/\s+/gu, ' ').trim()).toBe('Add to it your first item.');
    expect(title.querySelector('.keep-together')?.textContent?.trim()).toBe('your first item.');
    expect(fixture.nativeElement.querySelector('a[routerlink="/apps"]')?.textContent).toContain(
      'OMA on your devices',
    );
  });

  it('marks only an explicit skip and returns home', async () => {
    const router = TestBed.inject(Router);
    const navigate = vi.spyOn(router, 'navigate').mockResolvedValue(true);
    page.skip();
    expect(onboarding.dismiss).toHaveBeenCalledWith('collector-a');
    expect(navigate).toHaveBeenCalledWith(['/home']);
  });

  it('keeps Russian-width actions as text buttons rather than icon-only controls', () => {
    const buttons = [...fixture.nativeElement.querySelectorAll('button')] as HTMLButtonElement[];
    expect(buttons.every((button) => Boolean(button.textContent?.trim()))).toBe(true);
    expect(fixture.nativeElement.querySelector('h1[tabindex="-1"]')).not.toBeNull();
  });
});
