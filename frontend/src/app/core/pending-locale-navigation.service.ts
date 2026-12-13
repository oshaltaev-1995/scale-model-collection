import { Injectable, signal } from '@angular/core';
import { Subject } from 'rxjs';

interface RegisteredGuard {
  requestLeave: () => boolean | Promise<boolean>;
  active: () => boolean;
}

export interface PendingLocaleGuard {
  destroy(): void;
  consumeApprovedUnload(): boolean;
}

/** A document language change must consult the mounted draft owner before any locale writes. */
@Injectable({ providedIn: 'root' })
export class PendingLocaleNavigationService {
  readonly leaving = signal(false);
  private readonly cancelled = new Subject<void>();
  readonly cancelled$ = this.cancelled.asObservable();
  private readonly guards: RegisteredGuard[] = [];
  private generation = 0;
  private owner: RegisteredGuard | null | undefined;
  private approvedUnload: RegisteredGuard | null | undefined;

  register(
    requestLeave: () => boolean | Promise<boolean>,
    active: () => boolean = () => true,
  ): PendingLocaleGuard {
    const guard = { requestLeave, active };
    this.guards.push(guard);
    // The new component may still be initializing its remaining fields.
    if (this.owner !== undefined) this.cancel();
    return {
      destroy: () => {
        const index = this.guards.indexOf(guard);
        if (index >= 0) this.guards.splice(index, 1);
        if (this.owner === guard) this.cancel();
      },
      consumeApprovedUnload: () => {
        if (this.approvedUnload !== guard) return false;
        this.approvedUnload = undefined;
        return true;
      },
    };
  }

  request(): boolean | Promise<boolean> {
    if (this.owner !== undefined) return false;
    const owner = this.currentGuard();
    const generation = ++this.generation;
    this.owner = owner;
    const finish = (allowed: boolean): boolean => {
      if (generation !== this.generation || this.owner !== owner) return false;
      if (this.currentGuard() !== owner) {
        this.cancel();
        return false;
      }
      if (!allowed) {
        this.cancel();
        return false;
      }
      this.leaving.set(true);
      return true;
    };
    try {
      const decision = owner?.requestLeave() ?? true;
      return typeof decision === 'boolean'
        ? finish(decision)
        : decision.then(finish, () => {
            if (generation === this.generation) this.cancel();
            return false;
          });
    } catch {
      this.cancel();
      return false;
    }
  }

  isCurrent(): boolean {
    return this.owner !== undefined && this.leaving() && this.currentGuard() === this.owner;
  }

  /** Arm immediately before assign, so an unrelated reload during the PATCH still asks. */
  armUnload(): boolean {
    if (!this.isCurrent()) {
      this.cancel();
      return false;
    }
    this.approvedUnload = this.owner;
    return true;
  }

  cancel(): void {
    const active = this.owner !== undefined || this.leaving();
    this.generation += 1;
    this.owner = undefined;
    this.approvedUnload = undefined;
    this.leaving.set(false);
    if (active) this.cancelled.next();
  }

  private currentGuard(): RegisteredGuard | null {
    return (
      this.guards
        .slice()
        .reverse()
        .find((guard) => guard.active()) ?? null
    );
  }
}
