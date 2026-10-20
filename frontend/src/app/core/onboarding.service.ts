import { HttpClient } from '@angular/common/http';
import { inject, Injectable } from '@angular/core';
import { catchError, map, Observable, of, tap } from 'rxjs';

import { API_BASE_URL } from './api-base-url';

export type OnboardingOutcome = 'skipped' | 'manual' | 'import';

interface OnboardingState {
  version: 1;
  outcome: OnboardingOutcome;
  updated_at: string;
}

interface AccountOnboardingState {
  version: 1;
  outcome: 'completed' | 'skipped' | null;
  completed_at: string | null;
}

const STORAGE_PREFIX = 'oma-verstas.onboarding.v1';

@Injectable({ providedIn: 'root' })
export class OnboardingService {
  private readonly apiBase = inject(API_BASE_URL);
  private readonly http = inject(HttpClient);

  shouldStartAutomatically(userId: string, itemCount: number): boolean {
    return itemCount === 0 && this.read(userId) === null;
  }

  dismiss(userId: string): void {
    this.write(userId, 'skipped');
    this.persist('skipped').subscribe();
  }

  complete(userId: string, outcome: Exclude<OnboardingOutcome, 'skipped'>): void {
    this.write(userId, outcome);
    this.persist('completed').subscribe();
  }

  loadState(userId: string): Observable<OnboardingState | null> {
    return this.http.get<AccountOnboardingState>(`${this.apiBase}/account/onboarding`).pipe(
      map((remote): OnboardingState | null => {
        if (!remote.outcome) return null;
        return {
          version: 1,
          outcome: remote.outcome === 'skipped' ? 'skipped' : 'manual',
          updated_at: remote.completed_at ?? new Date().toISOString(),
        };
      }),
      tap((state) => {
        if (state) this.write(userId, state.outcome);
      }),
      catchError(() => of(this.read(userId))),
    );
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

  private persist(outcome: AccountOnboardingState['outcome']): Observable<unknown> {
    return this.http
      .put<AccountOnboardingState>(`${this.apiBase}/account/onboarding`, {
        version: 1,
        outcome,
      })
      .pipe(catchError(() => of(null)));
  }
}
