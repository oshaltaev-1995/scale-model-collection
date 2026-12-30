import {
  Directive,
  ElementRef,
  Injectable,
  OnDestroy,
  inject,
  input,
  output,
  signal,
} from '@angular/core';

import {
  legacyPhotoPosition,
  validPhotoPosition,
  type PhotoFramePosition as Position,
} from '../core/photo-position';

const center = { x: 50, y: 50 };
const clamp = (n: number) => Math.round(Math.max(0, Math.min(100, n)));
const preferenceKey = (id: string) => 'oma.photoFrame.' + id;
const persisted = (id: string) => /^[\da-f]{8}-(?:[\da-f]{4}-){3}[\da-f]{12}$/iu.test(id);

/** Editor framing only. Never persist URLs, file data or temporary draft IDs. */
@Injectable()
export class PhotoPositions {
  private readonly positions = new Map<string, Position>();
  private readonly revision = signal(0);

  get(id: string) {
    this.revision();
    if (!this.positions.has(id) && persisted(id))
      this.positions.set(id, legacyPhotoPosition(id) ?? center);
    return this.positions.get(id) ?? center;
  }
  restore(id: string, value: Position) {
    if (validPhotoPosition(value)) this.set(id, value, false);
  }
  css(id: string, stored?: Position | null) {
    const { x, y } = validPhotoPosition(stored) ? stored : this.get(id);
    return `${x}% ${y}%`;
  }
  set(id: string, value: Position, commit = true) {
    this.positions.set(id, value);
    this.revision.update((n) => n + 1);
    if (!commit || !persisted(id)) return;
    try {
      if (value.x === 50 && value.y === 50) localStorage.removeItem(preferenceKey(id));
      else localStorage.setItem(preferenceKey(id), JSON.stringify(value));
    } catch {
      /* A private browsing session may have no persistent storage. */
    }
  }
  saved(draft: string, id: string) {
    const value = this.positions.get(draft);
    this.positions.delete(draft);
    if (value) this.set(id, value);
    return value;
  }
}

@Directive({
  selector: '[appPhotoFrame]',
  host: {
    '[style.--frame-position]': 'positions.css(appPhotoFrame())',
    '[style.--frame-cursor]':
      "frameEditable() && appPhotoFrame() && movable() ? (moving() ? 'grabbing' : 'grab') : null",
    '[style.touch-action]': 'frameEditable() && appPhotoFrame() && movable() ? touch() : null',
    '(pointerdown)': 'down($event)',
    '(pointermove)': 'move($event)',
    '(pointerup)': 'finish($event)',
    '(pointercancel)': 'finish($event)',
    '(keydown)': 'key($event)',
  },
})
export class PhotoFrame implements OnDestroy {
  readonly appPhotoFrame = input.required<string>();
  readonly frameEditable = input(true);
  readonly frameChange = output<{ id: string; value: Position }>();
  protected readonly positions = inject(PhotoPositions);
  private readonly host = inject(ElementRef<HTMLElement>).nativeElement;
  protected readonly touch = signal('pan-y pinch-zoom');
  protected readonly moving = signal(false);
  protected readonly movable = signal(false);
  private drag?: {
    pointer: number;
    id: string;
    start: Position;
    fromX: number;
    fromY: number;
    dx: number;
    dy: number;
  };
  private skipClick = false;
  private readonly observer =
    typeof ResizeObserver === 'function' ? new ResizeObserver(() => this.bounds()) : null;
  private readonly onLoad = () => this.bounds();
  private readonly onClick = (event: MouseEvent) => {
    if (event.detail && this.skipClick) {
      event.preventDefault();
      event.stopImmediatePropagation();
    }
    this.skipClick = false;
  };

  constructor() {
    this.host.addEventListener('load', this.onLoad, true);
    this.host.addEventListener('click', this.onClick, true);
    this.observer?.observe(this.host);
  }
  ngOnDestroy() {
    this.observer?.disconnect();
    this.host.removeEventListener('load', this.onLoad, true);
    this.host.removeEventListener('click', this.onClick, true);
  }
  private bounds() {
    const img = this.host.querySelector('img');
    if (!img?.naturalWidth || !img.naturalHeight || !img.clientWidth || !img.clientHeight) return;
    const scale = Math.max(
      img.clientWidth / img.naturalWidth,
      img.clientHeight / img.naturalHeight,
    );
    const dx = Math.max(0, img.naturalWidth * scale - img.clientWidth);
    const dy = Math.max(0, img.naturalHeight * scale - img.clientHeight);
    this.movable.set(dx > 1 || dy > 1);
    this.touch.set(dy > 1 ? 'pan-x pinch-zoom' : 'pan-y pinch-zoom');
    return { dx, dy };
  }
  protected down(e: PointerEvent) {
    this.skipClick = false;
    if (
      !e.isPrimary ||
      e.button !== 0 ||
      !this.frameEditable() ||
      !this.appPhotoFrame() ||
      !(e.target instanceof HTMLElement) ||
      e.target.closest('.change')
    )
      return;
    const range = this.bounds();
    if (!range || (range.dx <= 1 && range.dy <= 1)) return;
    e.target.setPointerCapture(e.pointerId);
    this.drag = {
      pointer: e.pointerId,
      id: this.appPhotoFrame(),
      fromX: e.clientX,
      fromY: e.clientY,
      start: this.positions.get(this.appPhotoFrame()),
      ...range,
    };
  }
  protected move(e: PointerEvent) {
    const d = this.drag;
    if (!d || e.pointerId !== d.pointer || d.id !== this.appPhotoFrame()) return;
    const x = e.clientX - d.fromX,
      y = e.clientY - d.fromY;
    if (!this.moving() && Math.abs(d.dx > 1 ? x : y) < 5) return;
    this.moving.set(true);
    this.positions.set(
      d.id,
      {
        x: d.dx > 1 ? clamp(d.start.x - (100 * x) / d.dx) : d.start.x,
        y: d.dy > 1 ? clamp(d.start.y - (100 * y) / d.dy) : d.start.y,
      },
      false,
    );
  }
  protected finish(e: PointerEvent) {
    if (this.drag?.pointer !== e.pointerId) return;
    if (this.moving()) {
      this.skipClick = true;
      if (e.type === 'pointercancel' || this.drag.id !== this.appPhotoFrame()) {
        this.positions.set(this.drag.id, this.drag.start, false);
      } else {
        this.commit(this.drag.id, this.positions.get(this.drag.id));
      }
    }
    this.drag = undefined;
    this.moving.set(false);
  }
  private commit(id: string, value: Position) {
    this.positions.set(id, value);
    this.frameChange.emit({ id, value });
  }
  protected key(e: KeyboardEvent) {
    if (
      !this.frameEditable() ||
      !this.appPhotoFrame() ||
      !(e.target instanceof HTMLElement) ||
      e.target.closest('.change')
    )
      return;
    const range = this.bounds();
    if (!range) return;
    const { x, y } = this.positions.get(this.appPhotoFrame());
    const dx = range.dx > 1 ? (e.key === 'ArrowRight' ? -5 : e.key === 'ArrowLeft' ? 5 : 0) : 0;
    const dy = range.dy > 1 ? (e.key === 'ArrowDown' ? -5 : e.key === 'ArrowUp' ? 5 : 0) : 0;
    if (!dx && !dy && e.key !== 'Home') return;
    e.preventDefault();
    this.commit(
      this.appPhotoFrame(),
      e.key === 'Home' ? center : { x: clamp(x + dx), y: clamp(y + dy) },
    );
  }
}
