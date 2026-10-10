import { Component, computed, ElementRef, inject, signal, ViewChild } from '@angular/core';
import { Router, RouterLink } from '@angular/router';

import { AuthService } from '../core/auth.service';
import { OnboardingService } from '../core/onboarding.service';
import { RuntimeCapabilityService } from '../core/runtime-capability.service';
import { ThemeService } from '../core/theme.service';

type OnboardingStep = 'welcome' | 'collection' | 'catalogue' | 'community' | 'exchange' | 'start';

@Component({
  imports: [RouterLink],
  selector: 'app-onboarding-page',
  styleUrl: './onboarding-page.scss',
  templateUrl: './onboarding-page.html',
})
export class OnboardingPage {
  @ViewChild('stepHeading') private stepHeading?: ElementRef<HTMLElement>;

  protected readonly auth = inject(AuthService);
  protected readonly capabilities = inject(RuntimeCapabilityService);
  protected readonly theme = inject(ThemeService);
  private readonly onboarding = inject(OnboardingService);
  private readonly router = inject(Router);
  protected readonly stepIndex = signal(0);
  protected readonly choosingPath = signal(false);
  protected readonly steps = computed<OnboardingStep[]>(() => [
    'welcome',
    'collection',
    'catalogue',
    ...(this.capabilities.communityNetworkEnabled() ? (['community'] as const) : []),
    ...(this.capabilities.messagingExchangeEnabled() ? (['exchange'] as const) : []),
    'start',
  ]);
  protected readonly currentStep = computed(() => this.steps()[this.stepIndex()] ?? 'welcome');

  constructor() {
    this.capabilities.load().subscribe();
  }

  protected next(): void {
    if (this.stepIndex() >= this.steps().length - 1) return;
    this.stepIndex.update((value) => value + 1);
    this.announceStep();
  }

  protected previous(): void {
    if (this.choosingPath()) {
      this.choosingPath.set(false);
      this.announceStep();
      return;
    }
    if (this.stepIndex() === 0) return;
    this.stepIndex.update((value) => value - 1);
    this.announceStep();
  }

  protected showPaths(): void {
    this.choosingPath.set(true);
    this.announceStep();
  }

  protected skip(): void {
    const userId = this.auth.user()?.id;
    if (userId) this.onboarding.dismiss(userId);
    void this.router.navigate(['/home']);
  }

  protected stepLabel(): string {
    return $localize`:@@onboardingStepLabel:Step ${this.stepIndex() + 1}:STEP: of ${this.steps().length}:TOTAL:`;
  }

  protected progressLabel(): string {
    return $localize`:@@onboardingProgressLabel:Onboarding progress: ${this.stepIndex() + 1}:STEP: of ${this.steps().length}:TOTAL:`;
  }

  protected stepTitle(step: OnboardingStep): string {
    const labels: Record<OnboardingStep, string> = {
      welcome: $localize`:@@onboardingProgressWelcome:Welcome`,
      collection: $localize`:@@onboardingProgressCollection:Collection`,
      catalogue: $localize`:@@onboardingProgressCatalogue:Catalogue`,
      community: $localize`:@@onboardingProgressCommunity:Community`,
      exchange: $localize`:@@onboardingProgressExchange:Exchange`,
      start: $localize`:@@onboardingProgressStart:Get started`,
    };
    return labels[step];
  }

  private announceStep(): void {
    setTimeout(() => this.stepHeading?.nativeElement.focus());
  }
}
