import { Component, computed, input, signal } from '@angular/core';
import { BoxEdition, Packaging } from './catalogue-packaging-data';

@Component({
  selector: 'app-catalogue-packaging',
  host: {
    '(keydown.arrowleft)': 'turnEnlarged()',
    '(keydown.arrowright)': 'turnEnlarged()',
  },
  templateUrl: './catalogue-packaging.html',
  styleUrl: './catalogue-packaging.scss',
})
export class CataloguePackaging {
  readonly guide = input.required<Packaging>();
  private readonly choices = signal<ReadonlyMap<BoxEdition, number>>(new Map());
  protected readonly sides = signal<ReadonlySet<BoxEdition>>(new Set());
  protected readonly enlarged = signal<BoxEdition | null>(null);
  protected readonly zoomed = signal(false);
  protected readonly current = computed(() => {
    const box = this.enlarged();
    return box ? this.views(box)[this.sides().has(box) ? 1 : 0] : null;
  });
  private start?: { x: number; y: number };
  private sourcePair?: HTMLElement;

  protected choice(box: BoxEdition) {
    return this.choices().get(box) ?? 0;
  }

  protected choose(box: BoxEdition, index: number) {
    this.choices.update((previous) => new Map(previous).set(box, index));
    // Keep the window in view when comparing two colours on a phone.
    if (this.views(box).length < 2) this.showSide(box, false);
  }

  protected views(box: BoxEdition) {
    const pair = box.variants[this.choice(box)] ?? box.variants[0];
    if (!pair) return [];
    const label = box.title + (pair.label ? ' · ' + pair.label : '');
    const faces = [
      {
        src: pair.art,
        caption: pair.artCaption ?? box.artCaption ?? this.guide().artCaption,
        label,
      },
      { src: pair.window, caption: box.windowCaption, label },
    ].filter((face) => !!face.src);
    return box.windowFirst ? faces.reverse() : faces;
  }

  protected showSide(box: BoxEdition, windowSide: boolean) {
    if (windowSide && this.views(box).length < 2) return;
    const next = new Set(this.sides());
    if (windowSide) next.add(box);
    else next.delete(box);
    this.sides.set(next);
  }

  protected open(
    dialog: HTMLDialogElement,
    pair: HTMLElement,
    box: BoxEdition,
    windowSide: boolean,
  ) {
    this.sourcePair = pair;
    this.zoomed.set(false);
    this.showSide(box, windowSide);
    this.enlarged.set(box);
    dialog.showModal();
  }

  protected restoreFocus() {
    this.enlarged.set(null);
    // On a narrow screen the button that opened the dialog may now be hidden.
    this.sourcePair
      ?.querySelector<HTMLButtonElement>('.view.active')
      ?.focus({ preventScroll: true });
    this.sourcePair = undefined;
  }

  protected turn(box: BoxEdition) {
    if (this.views(box).length < 2) return;
    this.zoomed.set(false);
    this.showSide(box, !this.sides().has(box));
  }

  protected turnEnlarged() {
    const box = this.enlarged();
    if (box && !this.zoomed()) this.turn(box);
  }

  protected zoom(panel: HTMLElement, event: MouseEvent) {
    const rect = panel.getBoundingClientRect();
    const x = event.detail ? (event.clientX - rect.left) / rect.width : 0.5;
    const y = event.detail ? (event.clientY - rect.top) / rect.height : 0.5;
    this.zoomed.update((value) => !value);
    if (this.zoomed())
      requestAnimationFrame(() => {
        panel.scrollLeft = panel.scrollWidth * x - panel.clientWidth / 2;
        panel.scrollTop = panel.scrollHeight * y - panel.clientHeight / 2;
      });
  }

  protected begin(event: TouchEvent) {
    const touch = event.touches[0];
    this.start = event.touches.length === 1 ? { x: touch.clientX, y: touch.clientY } : undefined;
  }

  protected swipe(event: TouchEvent, box: BoxEdition) {
    const start = this.start;
    this.start = undefined;
    if (!start || event.touches.length) return;
    const touch = event.changedTouches[0];
    const dx = touch.clientX - start.x;
    if (Math.abs(dx) > 48 && Math.abs(dx) > Math.abs(touch.clientY - start.y) * 1.5) {
      this.turn(box);
    }
  }
}
