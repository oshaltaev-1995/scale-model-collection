import { Component, signal } from '@angular/core';
import { ComponentFixture, TestBed } from '@angular/core/testing';
import { By } from '@angular/platform-browser';

import { LoopingCarousel } from './looping-carousel';

interface Card {
  id: number;
  label: string;
}

@Component({
  imports: [LoopingCarousel],
  template: `
    <ul [appLoopingCarousel]="source()" #carousel="loopingCarousel">
      @for (card of carousel.items(); track card.id) {
        <li [attr.data-id]="card.id"><input [attr.aria-label]="card.label" /></li>
      }
    </ul>
  `,
})
class CarouselHost {
  readonly source = signal<Card[]>(
    Array.from({ length: 8 }, (_, id) => ({ id, label: `Card ${id}` })),
  );
}

describe('LoopingCarousel', () => {
  let fixture: ComponentFixture<CarouselHost>;
  let carousel: LoopingCarousel<Card>;
  let track: HTMLElement;
  let pitch: number;
  let width: number;
  let resize: () => void;
  let disconnect: ReturnType<typeof vi.fn>;
  let scroll: ReturnType<typeof vi.fn>;

  beforeEach(async () => {
    disconnect = vi.fn();
    vi.stubGlobal(
      'ResizeObserver',
      class {
        constructor(callback: () => void) {
          resize = callback;
        }
        observe() {
          /* Geometry is deliberately delivered by each test. */
        }
        disconnect = disconnect;
      },
    );
    vi.stubGlobal('matchMedia', () => ({ matches: false }));
    await TestBed.configureTestingModule({ imports: [CarouselHost] }).compileComponents();
    fixture = TestBed.createComponent(CarouselHost);
    fixture.detectChanges();
    track = fixture.nativeElement.querySelector('ul');
    carousel = fixture.debugElement
      .query(By.directive(LoopingCarousel))
      .injector.get(LoopingCarousel);
    pitch = 116.25;
    width = pitch * 4 - 16;
    track.style.columnGap = '16px';
    Object.defineProperty(track, 'clientWidth', { configurable: true, get: () => width });
    Object.defineProperty(track, 'scrollWidth', {
      configurable: true,
      get: () => track.children.length * pitch - 16,
    });
    scroll = vi.fn((options: ScrollToOptions) => {
      track.scrollLeft = options.left ?? 0;
    });
    Object.defineProperty(track, 'scrollTo', { configurable: true, value: scroll });
    const original = HTMLElement.prototype.getBoundingClientRect;
    vi.spyOn(HTMLElement.prototype, 'getBoundingClientRect').mockImplementation(function (
      this: HTMLElement,
    ) {
      if (this.parentElement !== track) return original.call(this);
      const index = [...track.children].indexOf(this);
      const left = index * pitch - track.scrollLeft;
      return {
        left,
        right: left + pitch - 16,
        top: 0,
        bottom: 100,
        width: pitch - 16,
        height: 100,
        x: left,
        y: 0,
        toJSON: () => ({}),
      };
    });
    resize();
    await render();
  });

  afterEach(() => {
    fixture.destroy();
    vi.restoreAllMocks();
    vi.unstubAllGlobals();
    vi.useRealTimers();
  });

  async function render(): Promise<void> {
    fixture.detectChanges();
    await fixture.whenStable();
  }

  function ids(): number[] {
    return [...track.children].map((element) => Number((element as HTMLElement).dataset['id']));
  }

  function firstId(): number {
    return ids()[Math.round(track.scrollLeft / pitch)];
  }

  async function settle(): Promise<void> {
    track.dispatchEvent(new Event('scroll'));
    track.dispatchEvent(new Event('scrollend'));
    await render();
  }

  async function move(direction: -1 | 1): Promise<void> {
    carousel.move(direction);
    await render();
    await settle();
  }

  it('starts on the logical first card in the middle with exactly one keyed view per source item', () => {
    expect(firstId()).toBe(0);
    expect(track.scrollLeft).toBeCloseTo(pitch * 2);
    expect(ids()).toEqual([6, 7, 0, 1, 2, 3, 4, 5]);
    expect(new Set(ids()).size).toBe(8);
    expect(track.style.scrollSnapType).toBe('');
    expect(track.style.scrollBehavior).toBe('');
  });

  it('moves one measured fractional pitch each way and loops without scrolling across the full list', async () => {
    const inputs = new Map(
      [...track.querySelectorAll('li')].map((li) => [li.dataset['id'], li.querySelector('input')]),
    );
    const edited = inputs.get('0')!;
    edited.value = 'local card state';
    for (let step = 1; step <= 10; step++) {
      const before = track.scrollLeft;
      await move(-1);
      expect(scroll.mock.calls.at(-1)?.[0].left).toBeCloseTo(before - pitch);
      expect(firstId()).toBe((8 - (step % 8)) % 8);
      expect(new Set(ids()).size).toBe(8);
    }
    await move(1);
    expect(firstId()).toBe(7);
    expect(track.querySelector('[data-id="0"] input')).toBe(edited);
    expect(edited.value).toBe('local card state');
  });

  it('moves a full 2 × 3 phone grid each way, wrapping a partial final group without duplicate views', async () => {
    track.style.setProperty('--carousel-stack-size', '6');
    fixture.componentInstance.source.set(
      Array.from({ length: 14 }, (_, id) => ({ id, label: `Card ${id}` })),
    );
    await render();
    expect(ids().slice(0, 6)).toEqual([0, 1, 2, 3, 4, 5]);
    await move(1);
    expect(ids().slice(0, 6)).toEqual([6, 7, 8, 9, 10, 11]);
    await move(1);
    expect(ids().slice(0, 6)).toEqual([12, 13, 0, 1, 2, 3]);
    expect(new Set(ids()).size).toBe(14);
    await move(-1);
    expect(ids().slice(0, 6)).toEqual([6, 7, 8, 9, 10, 11]);
    expect(scroll).not.toHaveBeenCalled();
  });

  it('retains the first visible card on entering, rotating and leaving phone layout', async () => {
    await move(1);
    track.style.setProperty('--carousel-stack-size', '6');
    resize();
    await render();
    expect(ids()[0]).toBe(1);
    await move(1);
    expect(ids()[0]).toBe(7);
    width = 820;
    resize();
    await render();
    expect(ids()[0]).toBe(7);
    track.style.removeProperty('--carousel-stack-size');
    width = pitch * 4 - 16;
    resize();
    await render();
    expect(firstId()).toBe(7);
  });

  it('ignores phone arrows when all items fit in one group', async () => {
    track.style.setProperty('--carousel-stack-size', '6');
    fixture.componentInstance.source.update((items) => items.slice(0, 6));
    await render();
    await move(-1);
    expect(ids()).toEqual([0, 1, 2, 3, 4, 5]);
    expect(scroll).not.toHaveBeenCalled();
  });

  it('queues rapid arrows until each smooth movement settles, without reversing its targets', async () => {
    carousel.move(1);
    carousel.move(1);
    carousel.move(1);
    await render();
    expect(scroll).toHaveBeenCalledTimes(1);
    for (let step = 0; step < 3; step++) await settle();
    expect(scroll).toHaveBeenCalledTimes(3);
    expect(firstId()).toBe(3);
    for (const [options] of scroll.mock.calls) {
      expect(options.left).toBeCloseTo(pitch * 3);
      expect(options.behavior).toBe('smooth');
    }
  });

  it('ignores a delayed rebase scrollend while the next queued smooth movement has not reached its destination', async () => {
    // Unlike the default geometry stub, this emulates asynchronous native smooth scrolling.
    scroll.mockImplementation(() => undefined);
    for (let count = 0; count < 4; count++) carousel.move(-1);
    await render();
    for (let step = 0; step < 4; step++) {
      const target = scroll.mock.calls.at(-1)![0].left;
      const calls = scroll.mock.calls.length;
      track.dispatchEvent(new Event('scrollend'));
      await render();
      expect(scroll).toHaveBeenCalledTimes(calls);
      track.scrollLeft = target;
      await settle();
    }
    expect(scroll).toHaveBeenCalledTimes(4);
    expect(firstId()).toBe(4);
  });

  it('rebases before an arrow when only one offscreen card is available', async () => {
    fixture.componentInstance.source.update((items) => items.slice(0, 5));
    await render();
    for (let step = 1; step <= 6; step++) {
      await move(-1);
      expect(firstId()).toBe((5 - (step % 5)) % 5);
      expect(new Set(ids()).size).toBe(5);
    }
  });

  it('does not rebase indefinitely when a partial viewport cannot provide one full scroll pitch', async () => {
    let nativeLeft = track.scrollLeft;
    Object.defineProperty(track, 'scrollLeft', {
      configurable: true,
      get: () => nativeLeft,
      set: (left: number) => {
        nativeLeft = Math.max(0, Math.min(track.scrollWidth - track.clientWidth, left));
      },
    });
    width = pitch * 4.5 - 16;
    fixture.componentInstance.source.update((items) => items.slice(0, 5));
    await render();
    carousel.move(-1);
    await render();
    carousel.move(1);
    await render();
    expect(ids()).toEqual([0, 1, 2, 3, 4]);
    expect(track.scrollLeft).toBe(0);
    expect(scroll).not.toHaveBeenCalled();
  });

  it('uses the settle fallback to continue queued arrows when scrollend is absent', async () => {
    carousel.move(1);
    carousel.move(1);
    await render();
    expect(scroll).toHaveBeenCalledTimes(1);
    await vi.waitFor(() => expect(scroll).toHaveBeenCalledTimes(2));
    await render();
    await settle();
    expect(firstId()).toBe(2);
  });

  it('normalises native touch scrolling after the gesture and preserves the visible logical card', async () => {
    track.dispatchEvent(new Event('pointerdown'));
    track.scrollLeft = 0;
    track.dispatchEvent(new Event('scroll'));
    track.dispatchEvent(new Event('scrollend'));
    await render();
    expect(track.scrollLeft).toBe(0);
    expect(ids()[0]).toBe(6);
    window.dispatchEvent(new Event('pointerup'));
    await settle();
    expect(firstId()).toBe(6);
    expect(track.scrollLeft).toBeCloseTo(pitch * 2);
  });

  it('preserves the visible card, focus and keyed input state across a responsive resize', async () => {
    await move(1);
    const active = track.querySelector('[data-id="1"] input') as HTMLInputElement;
    active.value = 'state survives resize';
    active.focus();
    pitch = 200.5;
    width = pitch * 2 - 16;
    resize();
    await render();
    expect(firstId()).toBe(1);
    expect(track.scrollLeft).toBeCloseTo(pitch * 3);
    expect(track.querySelector('[data-id="1"] input')).toBe(active);
    expect(document.activeElement).toBe(active);
    expect(active.value).toBe('state survives resize');
  });

  it('applies a resize deferred during a touch gesture instead of retaining the old arrow pitch', async () => {
    track.dispatchEvent(new Event('pointerdown'));
    pitch = 200.5;
    width = pitch * 2 - 16;
    resize();
    await render();
    window.dispatchEvent(new Event('pointerup'));
    await render();
    expect(firstId()).toBe(0);
    expect(track.scrollLeft).toBeCloseTo(pitch * 3);
    const before = track.scrollLeft;
    await move(1);
    expect(scroll.mock.calls.at(-1)![0].left).toBeCloseTo(before + pitch);
    expect(firstId()).toBe(1);
  });

  it('preserves the visible key when native snap rescales scrollLeft and fires scroll before ResizeObserver', async () => {
    await move(-1);
    expect(firstId()).toBe(7);
    for (const newPitch of [90.5, 70.25]) {
      const previousIndex = Math.round(track.scrollLeft / pitch);
      pitch = newPitch;
      width = pitch - 16;
      track.scrollLeft = previousIndex * pitch;
      track.dispatchEvent(new Event('scroll'));
      await render();
      resize();
      await render();
      expect(ids()[Math.floor((track.scrollLeft + 0.001) / pitch)]).toBe(7);
      expect(track.scrollLeft).toBeCloseTo(pitch * 3);
    }
  });

  it('keeps the current viewport when same-length records are refreshed, but resets changed list lengths', async () => {
    await move(1);
    const previousIds = ids();
    const previousLeft = track.scrollLeft;
    fixture.componentInstance.source.update((items) =>
      items.map((item) => ({ ...item, label: item.label + ' fresh' })),
    );
    await render();
    expect(ids()).toEqual(previousIds);
    expect(track.scrollLeft).toBe(previousLeft);
    fixture.componentInstance.source.update((items) => items.slice(0, 6));
    await render();
    expect(firstId()).toBe(0);
    expect(ids().length).toBe(6);
    expect(track.scrollLeft).toBeCloseTo(pitch);
  });

  it('leaves a hidden or fully fitting list in logical order and initializes when layout becomes available', async () => {
    width = 0;
    fixture.componentInstance.source.update((items) => items.slice(0, 7));
    await render();
    expect(ids()).toEqual([0, 1, 2, 3, 4, 5, 6]);
    width = pitch * 4 - 16;
    resize();
    await render();
    expect(firstId()).toBe(0);
    width = pitch * 8 - 16;
    resize();
    await render();
    expect(ids()).toEqual([0, 1, 2, 3, 4, 5, 6]);
    expect(track.scrollLeft).toBe(0);
    scroll.mockClear();
    carousel.move(-1);
    expect(scroll).not.toHaveBeenCalled();
  });

  it('honours reduced motion and disconnects observers, pending work and listeners on destruction', async () => {
    vi.stubGlobal('matchMedia', () => ({ matches: true }));
    carousel.move(1);
    expect(scroll.mock.calls[0][0].behavior).toBe('auto');
    vi.useFakeTimers();
    carousel.move(1);
    fixture.destroy();
    vi.advanceTimersByTime(500);
    track.dispatchEvent(new Event('scrollend'));
    carousel.move(1);
    expect(scroll).toHaveBeenCalledTimes(1);
    expect(disconnect).toHaveBeenCalledOnce();
    expect(track.style.overflowAnchor).toBe('');
  });
});
