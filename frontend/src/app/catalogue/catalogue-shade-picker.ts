import {
  Component,
  computed,
  effect,
  ElementRef,
  input,
  output,
  signal,
  viewChild,
} from '@angular/core';
import { colourFamilies, ColourFamily, ColourSample } from './catalogue-colour-families';

@Component({
  selector: 'app-catalogue-shade-picker',
  templateUrl: './catalogue-shade-picker.html',
  styleUrl: './catalogue-shade-picker.scss',
})
export class CatalogueShadePicker {
  readonly colours = input.required<ColourSample[]>();
  readonly labelId = input('catalogue-colour-label');
  readonly selected = input('');
  readonly changed = output<string>();
  protected readonly families = computed(() => colourFamilies(this.colours()));
  protected readonly opened = signal<ColourFamily | null>(null);
  protected readonly active = computed(() =>
    this.families().find((family) => family.shades.some((colour) => colour.id === this.selected())),
  );
  protected readonly activeShade = computed(() =>
    this.colours().find((colour) => colour.id === this.selected()),
  );

  private readonly dialog = viewChild.required<ElementRef<HTMLDialogElement>>('dialog');

  constructor() {
    // A history navigation can change the available shades while the picker is open.
    effect(() => {
      const family = this.opened();
      if (family && !this.families().includes(family)) this.dialog().nativeElement.close();
    });
  }

  // The two paints form a single choice, including when that choice is selected.
  protected accent(key: string): string | null {
    if (key.endsWith('-tilt-green')) return '#527f58';
    if (key.endsWith('-tilt-blue') || key === 'black-blue') return '#305195';
    if (key === 'black-white' || key === 'red-white') return '#fff';
    if (key === 'red-yellow') return '#e5c554';
    if (key === 'white-red') return '#ab3b38';
    return null;
  }

  protected choose(family: ColourFamily, dialog: HTMLDialogElement): void {
    if (family.shades.length === 1) {
      this.changed.emit(family.shades[0].id);
      return;
    }
    this.opened.set(family);
    dialog.showModal();
  }

  protected selectShade(colour: ColourSample, dialog: HTMLDialogElement): void {
    dialog.close();
    if (this.colours().includes(colour)) this.changed.emit(colour.id);
  }
}
