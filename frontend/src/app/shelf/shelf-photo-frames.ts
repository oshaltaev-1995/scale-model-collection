import { inject, Injectable, signal } from '@angular/core';
import { firstValueFrom } from 'rxjs';
import { CollectionService, type ItemMedia } from '../core/collection.service';
import { legacyPhotoPosition, type PhotoFramePosition } from '../core/photo-position';
import { PhotoPositions } from '../ui/photo-frame';

// Serialize gestures per photo. A slow response must never replace a more recent crop.
@Injectable()
export class ShelfPhotoFrames {
  private readonly api = inject(CollectionService);
  private readonly positions = inject(PhotoPositions);
  private readonly writes = new Map<string, Promise<void>>();
  private readonly failed = new Map<string, PhotoFramePosition>();
  readonly hasError = signal(false);

  restore(rows: ItemMedia[]) {
    for (const row of rows) {
      if (this.writes.has(row.id) || this.failed.has(row.id)) continue;
      if (row.frame) {
        this.positions.restore(row.id, row.frame);
      } else if (row.frame === null && row.processing_status === 'ready') {
        // Only migrate a pre-sync web preference while the server has no position.
        const old = legacyPhotoPosition(row.id);
        if (old) void this.save(row.id, old);
      }
    }
  }

  save(id: string, value: PhotoFramePosition) {
    const previous = this.writes.get(id);
    const write = async () => {
      if (previous) await previous;
      try {
        await firstValueFrom(this.api.setMediaFrame(id, value));
        this.failed.delete(id);
      } catch {
        this.failed.set(id, value);
      } finally {
        this.hasError.set(this.failed.size > 0);
      }
    };
    const pending = write();
    this.writes.set(id, pending);
    void pending.then(() => {
      if (this.writes.get(id) === pending) this.writes.delete(id);
    });
    return pending;
  }

  retry() {
    for (const [id, value] of this.failed) {
      if (!this.writes.has(id)) void this.save(id, value);
    }
  }

  forget(id: string) {
    this.failed.delete(id);
    this.hasError.set(this.failed.size > 0);
  }
}
