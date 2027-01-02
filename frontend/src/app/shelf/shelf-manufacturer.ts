import {
  afterRenderEffect,
  Component,
  computed,
  ElementRef,
  inject,
  input,
  LOCALE_ID,
  output,
  signal,
  viewChild,
} from '@angular/core';
import { vehicleSearch } from '../core/marque-search';
import { SearchablePickerOption } from '../ui/searchable-picker';

@Component({
  selector: 'app-shelf-manufacturer',
  templateUrl: './shelf-manufacturer.html',
  styleUrl: './shelf-manufacturer.scss',
})
export class ShelfManufacturer {
  readonly options = input.required<SearchablePickerOption[]>();
  readonly counts = input<Record<string, number>>();
  readonly value = input.required<string>();
  readonly valueChange = output<string>();
  private readonly host = inject<ElementRef<HTMLElement>>(ElementRef);
  private readonly trigger = viewChild.required<ElementRef<HTMLButtonElement>>('trigger');
  private readonly field = viewChild<ElementRef<HTMLInputElement>>('field');
  private readonly format = new Intl.NumberFormat(inject(LOCALE_ID)).format;
  private readonly allLabel = $localize`:@@catalogueAllManufacturers:All manufacturers`;
  protected readonly chooseLabel = $localize`:@@shelfChooseMaker:Choose a manufacturer`;
  protected readonly prompt = $localize`:@@shelfFindMaker:Find a manufacturer`;
  protected readonly caption = computed(
    () => this.options().find((row) => row.value === this.value())?.label ?? this.allLabel,
  );
  protected readonly open = signal(false);
  protected readonly above = signal(false);
  protected readonly height = signal(440);
  protected readonly inset = signal<number | null>(null);
  protected readonly term = signal('');
  private readonly choices = computed(() => {
    const counts = this.counts();
    const total = counts && Object.values(counts).reduce((sum, count) => sum + count, 0);
    return [
      { label: this.allLabel, value: '', count: total === undefined ? '' : this.format(total) },
      ...this.options().map(({ label, value }) => {
        const key = value === 'missing' ? '' : label;
        const count = counts && (Object.hasOwn(counts, key) ? counts[key] : 0);
        return { label, value, count: count === undefined ? '' : this.format(count) };
      }),
    ];
  });
  protected readonly results = computed(() => {
    const query = this.term().trim().toLocaleLowerCase();
    if (!query) return this.choices();
    const matches = vehicleSearch(query);
    return this.choices().filter((option) => {
      const label = option.label.toLocaleLowerCase();
      // Known words like «Саратов» must still find «Саратовская линия» by prefix.
      return label.includes(query) || matches(label);
    });
  });

  constructor() {
    afterRenderEffect((onCleanup) => {
      const field = this.field()?.nativeElement;
      if (!field) return;
      const outside = (event: Event) => {
        const target = event.target as Node;
        const host = this.host.nativeElement;
        // WebKit can focus the enclosing <main tabindex="-1"> between a button's
        // pointerdown and click. Removing the option then would swallow that click.
        if (event.type === 'focusin' && target.contains(host)) return;
        if (!host.contains(target)) this.open.set(false);
      };
      const escape = (event: KeyboardEvent) => {
        if (event.key === 'Escape') {
          event.preventDefault();
          this.close();
        }
      };
      const header = document.querySelector('.phone-bar');
      const tabs = document.querySelector('.phone-tabs');
      const align = () => {
        const rect = this.trigger().nativeElement.getBoundingClientRect();
        // Native chrome remains fixed around the page. The keyboard can hide the tabs.
        const viewport = window.visualViewport;
        const screenTop = viewport?.offsetTop ?? 0;
        const screenBottom = screenTop + (viewport?.height ?? window.innerHeight);
        const tabRect = tabs?.getBoundingClientRect();
        const top = Math.max(screenTop, header?.getBoundingClientRect().bottom ?? 0);
        const bottom = Math.min(screenBottom, tabRect?.height ? tabRect.top : screenBottom);
        const offscreen = rect.bottom < top || rect.top > bottom;
        const typing =
          document.activeElement === field && viewport && viewport.height < window.innerHeight - 80;
        if (offscreen && !typing) {
          this.open.set(false);
          return;
        }
        const before = rect.top - top;
        const after = bottom - rect.bottom;
        const above = after < 360 && before > after;
        const space = above ? before : after;
        // On a very short screen a centred trigger leaves no room on either side
        // for the search field and a complete option. Use the visible strip instead.
        const overlay = offscreen || space < 156;
        this.inset.set(overlay ? top + 6 - rect.top : null);
        this.above.set(!overlay && above);
        this.height.set(Math.max(0, Math.min(440, overlay ? bottom - top - 12 : space - 18)));
      };
      align();
      if (!window.matchMedia?.('(pointer:coarse)').matches) field.focus({ preventScroll: true });
      const controller = new AbortController();
      const options = { signal: controller.signal };
      document.addEventListener('pointerdown', outside, options);
      document.addEventListener('focusin', outside, options);
      document.addEventListener('keydown', escape, options);
      window.addEventListener('scroll', align, options);
      window.addEventListener('resize', align, options);
      window.visualViewport?.addEventListener('resize', align, options);
      window.visualViewport?.addEventListener('scroll', align, options);
      onCleanup(() => controller.abort());
    });
  }

  protected toggle() {
    this.term.set('');
    this.open.update((open) => !open);
  }

  private close() {
    this.open.set(false);
    this.trigger().nativeElement.focus({ preventScroll: true });
  }

  protected pick(value: string) {
    this.close();
    if (this.value() !== value) this.valueChange.emit(value);
  }

  protected navigate(event: KeyboardEvent) {
    if (event.isComposing || !this.open()) return;
    if (event.key === 'Enter' && event.target instanceof HTMLInputElement) {
      event.preventDefault();
      const first = this.results()[0];
      if (first) this.pick(first.value);
      return;
    }
    if (!['ArrowDown', 'ArrowUp'].includes(event.key)) return;
    event.preventDefault();
    const rows = Array.from(
      this.host.nativeElement.querySelectorAll<HTMLButtonElement>('.choices button'),
    );
    const index = rows.indexOf(event.target as HTMLButtonElement);
    const up = event.key === 'ArrowUp';
    if ((up && index === 0) || (!up && index === rows.length - 1))
      this.field()?.nativeElement.focus();
    else rows[up ? (index < 0 ? rows.length - 1 : index - 1) : index + 1]?.focus();
  }
}
