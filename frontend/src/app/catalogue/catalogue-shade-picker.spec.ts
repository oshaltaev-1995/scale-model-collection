import { TestBed } from '@angular/core/testing';
import { colourFamilies } from './catalogue-colour-families';
import { CatalogueShadePicker } from './catalogue-shade-picker';

describe('CatalogueShadePicker', () => {
  it('groups the Moskvich shades without merging their separate colour choices', () => {
    const sets = [
      ['brick-red', 'coral-red'],
      ['sand', 'light-beige', 'white'],
      ['blue-violet', 'violet'],
      ['light-gray', 'silver'],
      ['mint', 'light-green', 'emerald'],
    ];
    const samples = sets.flat().map((key) => ({
      id: key,
      name: key,
      colour_key: key,
      colour_hex: null,
    }));
    expect(colourFamilies(samples).map((group) => group.shades.map((s) => s.id))).toEqual(sets);
  });

  it('keeps the cab and canopy together as one selectable colour scheme', () => {
    const fixture = TestBed.createComponent(CatalogueShadePicker);
    const colours = ['green', 'blue'].map((canopy) => ({
      id: canopy,
      name: 'Red cab, ' + canopy + ' canopy',
      colour_key: 'red-tilt-' + canopy,
      colour_hex: '#ab3b38',
    }));
    fixture.componentRef.setInput('colours', colours);
    fixture.componentRef.setInput('selected', 'green');
    fixture.detectChanges();

    const buttons = fixture.nativeElement.querySelectorAll(
      '.tone',
    ) as NodeListOf<HTMLButtonElement>;
    expect(buttons.length).toBe(2);
    expect(buttons[0].getAttribute('aria-pressed')).toBe('true');
    const accents = Array.from(
      buttons,
      (button) => button.querySelector<HTMLElement>('.sample span')?.style.backgroundColor,
    );
    expect(accents).toEqual(['rgb(82, 127, 88)', 'rgb(48, 81, 149)']);

    const choices: string[] = [];
    fixture.componentInstance.changed.subscribe((id) => choices.push(id));
    buttons[1].click();
    expect(choices).toEqual(['blue']);
    expect(fixture.nativeElement.querySelector('dialog').open).toBe(false);
  });
});
