import { ComponentFixture, TestBed } from '@angular/core/testing';

import { InfoDisclosure } from './info-disclosure';

describe('InfoDisclosure', () => {
  let fixture: ComponentFixture<InfoDisclosure>;

  beforeEach(async () => {
    await TestBed.configureTestingModule({ imports: [InfoDisclosure] }).compileComponents();
    fixture = TestBed.createComponent(InfoDisclosure);
    fixture.componentRef.setInput('label', 'About this section');
    fixture.detectChanges();
  });

  it('opens from a real button and exposes the popover relationship', () => {
    const button = fixture.nativeElement.querySelector('button') as HTMLButtonElement;
    button.click();
    fixture.detectChanges();

    expect(button.type).toBe('button');
    expect(button.getAttribute('aria-expanded')).toBe('true');
    expect(button.getAttribute('aria-label')).toBe('About this section');
    expect(fixture.nativeElement.querySelector('[role="note"]')?.id).toBe(
      button.getAttribute('aria-controls'),
    );
  });

  it('closes on Escape and returns focus to the trigger', async () => {
    const button = fixture.nativeElement.querySelector('button') as HTMLButtonElement;
    button.click();
    fixture.detectChanges();
    document.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape', bubbles: true }));
    fixture.detectChanges();
    await Promise.resolve();

    expect(button.getAttribute('aria-expanded')).toBe('false');
    expect(document.activeElement).toBe(button);
  });
});
