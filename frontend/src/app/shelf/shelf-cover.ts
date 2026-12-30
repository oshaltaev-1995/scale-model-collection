import { Directive, computed, inject, input } from '@angular/core';
import type { OwnerDisplayImage } from '../core/collection.service';
import { PhotoPositions } from '../ui/photo-frame';

/** Read the editor's framing without capturing gestures on links or changing catalogue art. */
@Directive({
  selector: 'img[appShelfCover]',
  providers: [PhotoPositions],
  host: {
    '[style.object-fit]': "position() ? 'cover' : null",
    '[style.object-position]': 'position()',
  },
})
export class ShelfCover {
  readonly appShelfCover = input.required<OwnerDisplayImage | null>();
  private readonly frames = inject(PhotoPositions);
  protected readonly position = computed(() => {
    const photo = this.appShelfCover();
    return photo?.source === 'personal' ? this.frames.css(photo.media_id, photo.frame) : null;
  });
}
