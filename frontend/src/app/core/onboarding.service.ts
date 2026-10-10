import { Injectable } from '@angular/core';

export type OnboardingOutcome = 'skipped' | 'manual' | 'import';

interface OnboardingState {
  version: 1;
  outcome: OnboardingOutcome;
  updated_at: string;
}

const STORAGE_PREFIX = 'oma-verstas.onboarding.v1';

@Injectable({ providedIn: 'root' })
export class OnboardingService {
  shouldStartAutomatically(userId: string, itemCount: number): boolean {
    return itemCount === 0 && this.read(userId) === null;
  }

  dismiss(userId: string): void {
    this.write(userId, 'skipped');
  }

  complete(userId: string, outcome: Exclude<OnboardingOutcome, 'skipped'>): void {
    this.write(userId, outcome);
  }

  state(userId: string): OnboardingState | null {
    return this.read(userId);
  }

  private key(userId: string): string {
    return `${STORAGE_PREFIX}.${userId}`;
  }

  private read(userId: string): OnboardingState | null {
    try {
      const value = globalThis.localStorage?.getItem(this.key(userId));
      if (!value) return null;
      const parsed = JSON.parse(value) as Partial<OnboardingState>;
      if (
        parsed.version !== 1 ||
        !['skipped', 'manual', 'import'].includes(parsed.outcome ?? '') ||
        typeof parsed.updated_at !== 'string'
      ) {
        return null;
      }
      return parsed as OnboardingState;
    } catch {
      return null;
    }
  }

  private write(userId: string, outcome: OnboardingOutcome): void {
    try {
      globalThis.localStorage?.setItem(
        this.key(userId),
        JSON.stringify({ version: 1, outcome, updated_at: new Date().toISOString() }),
      );
    } catch {
      // Storage restrictions must not block the collector from using the application.
    }
  }
}
