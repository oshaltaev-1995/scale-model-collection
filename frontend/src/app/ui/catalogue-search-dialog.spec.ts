import { Component, signal } from '@angular/core';
import { ComponentFixture, TestBed } from '@angular/core/testing';
import { By } from '@angular/platform-browser';
import { DefaultUrlSerializer, Router } from '@angular/router';

import { CatalogueSearchDialog } from './catalogue-search-dialog';

@Component({
  imports: [CatalogueSearchDialog],
  template: `
    <button id="search-trigger" type="button" (click)="open.set(true)">Open search</button>
    @if (open()) {
      <app-catalogue-search-dialog
        [panelTop]="panelTop()"
        [collectorsEnabled]="collectorsEnabled()"
        [initialScope]="initialScope()"
        (dismissed)="open.set(false)"
      />
    }
  `,
})
class SearchDialogHost {
  readonly open = signal(false);
  readonly panelTop = signal(105);
  readonly collectorsEnabled = signal(false);
  readonly initialScope = signal<'models' | 'collectors'>('models');
}

describe('CatalogueSearchDialog', () => {
  let fixture: ComponentFixture<SearchDialogHost>;
  let router: {
    url: string;
    parseUrl: Router['parseUrl'];
    navigate: ReturnType<typeof vi.fn>;
  };
  let previousOverflow: string;

  beforeEach(async () => {
    const serializer = new DefaultUrlSerializer();
    router = {
      url: '/catalogue',
      parseUrl: (url) => serializer.parse(url),
      navigate: vi.fn().mockResolvedValue(true),
    };
    previousOverflow = document.body.style.overflow;
    await TestBed.configureTestingModule({
      imports: [SearchDialogHost],
      providers: [{ provide: Router, useValue: router }],
    }).compileComponents();
    fixture = TestBed.createComponent(SearchDialogHost);
    fixture.detectChanges();
  });

  afterEach(() => {
    fixture.destroy();
    document.body.style.overflow = previousOverflow;
  });

  async function open(): Promise<{
    trigger: HTMLButtonElement;
    input: HTMLInputElement;
    form: HTMLFormElement;
    dialog: CatalogueSearchDialog;
  }> {
    const trigger = fixture.nativeElement.querySelector('#search-trigger') as HTMLButtonElement;
    trigger.focus();
    trigger.click();
    fixture.detectChanges();
    await fixture.whenStable();
    return {
      trigger,
      input: fixture.nativeElement.querySelector('#catalogue-header-query'),
      form: fixture.nativeElement.querySelector('form'),
      dialog: fixture.debugElement.query(By.directive(CatalogueSearchDialog)).componentInstance,
    };
  }

  async function enterQuery(input: HTMLInputElement, query: string): Promise<void> {
    input.value = query;
    input.dispatchEvent(new Event('input'));
    fixture.detectChanges();
    await fixture.whenStable();
  }

  async function submit(form: HTMLFormElement): Promise<void> {
    form.dispatchEvent(new Event('submit', { bubbles: true, cancelable: true }));
    await fixture.whenStable();
    fixture.detectChanges();
  }

  it('focuses the labelled search input and prefills the current decoded query', async () => {
    router.url = '/catalogue/search?q=%D0%93%D0%90%D0%97%2024&page=2';
    const { input } = await open();
    const section = fixture.nativeElement.querySelector('#catalogue-header-search') as HTMLElement;
    expect(section.getAttribute('role')).toBe('dialog');
    expect(section.getAttribute('aria-modal')).toBe('true');
    expect(document.getElementById(section.getAttribute('aria-labelledby')!)).not.toBeNull();
    expect(
      fixture.nativeElement.querySelector('label[for="catalogue-header-query"]'),
    ).not.toBeNull();
    expect(document.activeElement).toBe(input);
    expect(input.value).toBe('ГАЗ 24');
    expect(input.maxLength).toBe(200);
    expect(document.body.style.overflow).toBe('hidden');
    expect(router.navigate).not.toHaveBeenCalled();
  });

  it('keeps the catalogue-only search when the header has not enabled people', async () => {
    fixture.componentInstance.initialScope.set('collectors');
    router.url = '/collectors?q=irina';
    const { input, form } = await open();
    expect(fixture.nativeElement.querySelector('.search-scopes')).toBeNull();
    expect(input.value).toBe('');
    expect(input.maxLength).toBe(200);
    await enterQuery(input, 'A2');
    await submit(form);
    expect(router.navigate).toHaveBeenCalledExactlyOnceWith(['/catalogue/search'], {
      queryParams: { q: 'A2' },
    });
  });

  it('switches with independent drafts, refocuses and opens the normalized directory URL', async () => {
    fixture.componentInstance.collectorsEnabled.set(true);
    const { input, form } = await open();
    const [models, people] = fixture.nativeElement.querySelectorAll(
      '.search-scopes button',
    ) as NodeListOf<HTMLButtonElement>;
    expect(models.getAttribute('aria-pressed')).toBe('true');
    await enterQuery(input, 'A2');
    people.focus();
    people.click();
    fixture.detectChanges();
    await fixture.whenStable();
    expect(document.activeElement).toBe(input);
    expect(people.getAttribute('aria-pressed')).toBe('true');
    expect(input.placeholder).toBe('Name or @handle');
    expect(input.maxLength).toBe(80);
    expect(input.value).toBe('');
    await enterQuery(input, '  ИРИНА   М  ');
    models.click();
    fixture.detectChanges();
    await fixture.whenStable();
    expect(input.value).toBe('A2');
    people.click();
    fixture.detectChanges();
    await fixture.whenStable();
    expect(input.value).toBe('  ИРИНА   М  ');
    expect(router.navigate).not.toHaveBeenCalled();
    await submit(form);
    expect(router.navigate).toHaveBeenCalledExactlyOnceWith(['/collectors'], {
      queryParams: { q: 'ирина м' },
    });
  });

  it('prefills only the directory query and starts a fresh search without a cursor or return key', async () => {
    fixture.componentInstance.collectorsEnabled.set(true);
    fixture.componentInstance.initialScope.set('collectors');
    router.url = '/ru/collectors?q=%40irina&cursor=two&directoryReturn=private';
    const { input, form } = await open();
    expect(input.value).toBe('@irina');
    await submit(form);
    expect(router.navigate).toHaveBeenCalledExactlyOnceWith(['/collectors'], {
      queryParams: { q: '@irina' },
    });
  });

  it('keeps empty or invalid people searches local and does not send names to the catalogue on sign-out', async () => {
    fixture.componentInstance.collectorsEnabled.set(true);
    fixture.componentInstance.initialScope.set('collectors');
    const { input, form } = await open();
    for (const invalid of ['', 'a', 'x'.repeat(81)]) {
      await enterQuery(input, invalid);
      await submit(form);
      expect(input.getAttribute('aria-invalid')).toBe('true');
      expect(document.activeElement).toBe(input);
      expect(router.navigate).not.toHaveBeenCalled();
    }
    await enterQuery(input, 'Irina');
    expect(input.getAttribute('aria-invalid')).toBe('false');
    fixture.componentInstance.collectorsEnabled.set(false);
    fixture.detectChanges();
    await fixture.whenStable();
    expect(fixture.nativeElement.querySelector('.search-scopes')).toBeNull();
    expect(input.value).toBe('');
    await submit(form);
    expect(router.navigate).toHaveBeenCalledExactlyOnceWith(['/catalogue/search'], {
      queryParams: { q: null },
    });
  });

  it('positions the full-width panel below the measured header and clamps scrolled headers to zero', async () => {
    await open();
    const backdrop = fixture.nativeElement.querySelector(
      '.catalogue-search-backdrop',
    ) as HTMLElement;
    expect(backdrop.style.getPropertyValue('--catalogue-panel-top')).toBe('105px');
    fixture.componentInstance.panelTop.set(90);
    fixture.detectChanges();
    expect(backdrop.style.getPropertyValue('--catalogue-panel-top')).toBe('90px');
    fixture.componentInstance.panelTop.set(-20);
    fixture.detectChanges();
    expect(backdrop.style.getPropertyValue('--catalogue-panel-top')).toBe('0px');
  });

  it('clears the query without navigating and keeps keyboard focus in the search field', async () => {
    router.url = '/catalogue/search?q=Niva';
    const { input } = await open();
    const clear = fixture.nativeElement.querySelector('.clear-query') as HTMLButtonElement;
    expect(clear.getAttribute('aria-label')).toBe('Clear search');
    clear.focus();
    clear.click();
    fixture.detectChanges();
    await fixture.whenStable();
    expect(input.value).toBe('');
    expect(document.activeElement).toBe(input);
    expect(fixture.nativeElement.querySelector('.clear-query')).toBeNull();
    expect(router.navigate).not.toHaveBeenCalled();
  });

  it('keeps panel interactions open and dismisses from the scrim below the panel', async () => {
    const { trigger, input, dialog } = await open();
    const dismissed = vi.fn();
    dialog.dismissed.subscribe(dismissed);
    input.dispatchEvent(new MouseEvent('mousedown', { bubbles: true }));
    fixture.detectChanges();
    expect(dismissed).not.toHaveBeenCalled();
    fixture.nativeElement
      .querySelector('.catalogue-search-backdrop')
      .dispatchEvent(new MouseEvent('mousedown', { bubbles: true }));
    fixture.detectChanges();
    await fixture.whenStable();
    expect(dismissed).toHaveBeenCalledOnce();
    expect(document.activeElement).toBe(trigger);
    expect(router.navigate).not.toHaveBeenCalled();
  });

  it('traps focus, emits Escape dismissal once, and restores the trigger on removal', async () => {
    const { trigger, dialog } = await open();
    const dismissed = vi.fn();
    dialog.dismissed.subscribe(dismissed);
    const first = fixture.nativeElement.querySelector('.close-search') as HTMLButtonElement;
    const last = fixture.nativeElement.querySelector('[type="submit"]') as HTMLButtonElement;
    last.focus();
    last.dispatchEvent(new KeyboardEvent('keydown', { key: 'Tab', bubbles: true }));
    expect(document.activeElement).toBe(first);
    first.dispatchEvent(
      new KeyboardEvent('keydown', { key: 'Tab', shiftKey: true, bubbles: true }),
    );
    expect(document.activeElement).toBe(last);

    document.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape', bubbles: true }));
    fixture.detectChanges();
    await fixture.whenStable();
    expect(dismissed).toHaveBeenCalledOnce();
    expect(fixture.nativeElement.querySelector('[role="dialog"]')).toBeNull();
    expect(document.activeElement).toBe(trigger);
    expect(document.body.style.overflow).toBe(previousOverflow);
    expect(router.navigate).not.toHaveBeenCalled();
  });

  it('submits the trimmed query through the form and dismisses after navigation', async () => {
    const { input, form, dialog } = await open();
    const dismissed = vi.fn();
    dialog.dismissed.subscribe(dismissed);
    await enterQuery(input, '  ГАЗ-24  ');
    await submit(form);
    expect(router.navigate).toHaveBeenCalledExactlyOnceWith(['/catalogue/search'], {
      queryParams: { q: 'ГАЗ-24' },
    });
    expect(dismissed).toHaveBeenCalledOnce();
    expect(fixture.nativeElement.querySelector('[role="dialog"]')).toBeNull();
  });

  it('dismisses when repeating the same search and the router resolves false', async () => {
    router.url = '/catalogue/search?q=GAZ';
    router.navigate.mockResolvedValue(false);
    const { form, dialog } = await open();
    const dismissed = vi.fn();
    dialog.dismissed.subscribe(dismissed);
    await submit(form);
    expect(router.navigate).toHaveBeenCalledExactlyOnceWith(['/catalogue/search'], {
      queryParams: { q: 'GAZ' },
    });
    expect(dismissed).toHaveBeenCalledOnce();
  });

  it('uses a null query for blank input rather than preserving the old query', async () => {
    router.url = '/catalogue/search?q=GAZ';
    const { input, form } = await open();
    await enterQuery(input, '   ');
    await submit(form);
    expect(router.navigate).toHaveBeenCalledExactlyOnceWith(['/catalogue/search'], {
      queryParams: { q: null },
    });
  });

  it('retains the query after a navigation error and allows another submission', async () => {
    router.navigate.mockRejectedValueOnce(new Error('Navigation interrupted'));
    const { input, form, dialog } = await open();
    const dismissed = vi.fn();
    dialog.dismissed.subscribe(dismissed);
    await enterQuery(input, 'Niva');
    await submit(form);
    expect(dismissed).not.toHaveBeenCalled();
    expect(input.value).toBe('Niva');
    expect(fixture.nativeElement.querySelector('[role="dialog"]')).not.toBeNull();
    expect(
      (fixture.nativeElement.querySelector('[type="submit"]') as HTMLButtonElement).disabled,
    ).toBe(false);
    await submit(form);
    expect(router.navigate).toHaveBeenCalledTimes(2);
    expect(dismissed).toHaveBeenCalledOnce();
  });

  it('closes with the labelled close button without searching', async () => {
    const { trigger, dialog } = await open();
    const dismissed = vi.fn();
    dialog.dismissed.subscribe(dismissed);
    const button = fixture.nativeElement.querySelector('[aria-label="Close"]') as HTMLButtonElement;
    button.click();
    fixture.detectChanges();
    await fixture.whenStable();
    expect(dismissed).toHaveBeenCalledOnce();
    expect(document.activeElement).toBe(trigger);
    expect(router.navigate).not.toHaveBeenCalled();
  });
});
