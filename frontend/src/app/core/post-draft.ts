import { Injectable } from '@angular/core';

// No owner fields, URLs or photos in the router, local storage or navigation history.
@Injectable({ providedIn: 'root' })
export class PostDraft {
  private pending?: { owner: string; item: string; expires: number };
  start(owner: string, item: string) {
    this.pending = { owner, item, expires: Date.now() + 5 * 60_000 };
  }
  take(owner: string) {
    const value = this.pending;
    this.pending = undefined;
    return value?.owner === owner && Date.now() < value.expires ? value.item : undefined;
  }
}
