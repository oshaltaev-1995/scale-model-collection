import { Component, signal } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { provideRouter, Router, RouterLink } from '@angular/router';
import { RouterTestingHarness } from '@angular/router/testing';

import {
  catalogueEditorPendingChangesGuard,
  catalogueEditorReturnTree,
  EditorLeaveState,
  EditorUnsavedChangesDialog,
  safeCatalogueEditorReturn,
} from './editor-unsaved-changes';

@Component({
  imports: [RouterLink, EditorUnsavedChangesDialog],
  template: `<a [routerLink]="back">Back to list</a>
    <app-editor-unsaved-changes [state]="leave" [busy]="busy()" />`,
})
class GuardedEditor {
  readonly back = catalogueEditorReturnTree(
    '/catalogue/manufacturers/maker-a?page=2&brand=brand-a',
  );
  readonly leave = new EditorLeaveState();
  readonly busy = signal(false);
  dirty = false;
  canDeactivate() {
    return this.leave.request(this.dirty || this.busy());
  }
}
@Component({ template: '<p>Catalogue list</p>' })
class CatalogueList {}

describe('Catalogue editor navigation', () => {
  afterEach(() => TestBed.resetTestingModule());

  async function editor() {
    await TestBed.configureTestingModule({
      providers: [
        provideRouter([
          {
            path: 'editor',
            component: GuardedEditor,
            canDeactivate: [catalogueEditorPendingChangesGuard],
          },
          { path: 'catalogue/manufacturers/:id', component: CatalogueList },
        ]),
      ],
    }).compileComponents();
    const harness = await RouterTestingHarness.create('/editor');
    return {
      harness,
      component: harness.routeDebugElement!.componentInstance as GuardedEditor,
      router: TestBed.inject(Router),
    };
  }

  it('returns to the exact list page and filters through a real RouterLink', async () => {
    const { harness, router } = await editor();
    harness.routeNativeElement!.querySelector<HTMLAnchorElement>('a')!.click();
    await vi.waitFor(() =>
      expect(router.url).toBe('/catalogue/manufacturers/maker-a?page=2&brand=brand-a'),
    );
    expect(harness.routeNativeElement?.textContent).toContain('Catalogue list');
  });

  it('keeps a dirty draft on Escape and returns keyboard focus to the initiating link', async () => {
    const { harness, component, router } = await editor();
    component.dirty = true;
    const back = harness.routeNativeElement!.querySelector<HTMLAnchorElement>('a')!;
    back.focus();
    back.click();
    await vi.waitFor(() => {
      harness.detectChanges();
      expect(harness.routeNativeElement!.querySelector('[role=alertdialog]')).not.toBeNull();
    });
    const dialog = harness.routeNativeElement!.querySelector<HTMLElement>('[role=alertdialog]')!;
    const stay = dialog.querySelector<HTMLButtonElement>('button')!;
    expect(document.activeElement).toBe(stay);
    stay.dispatchEvent(
      new KeyboardEvent('keydown', { key: 'Tab', shiftKey: true, bubbles: true, cancelable: true }),
    );
    expect(document.activeElement).toBe(
      dialog.querySelector<HTMLButtonElement>('button:last-child'),
    );
    dialog.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape', bubbles: true }));
    await vi.waitFor(() => {
      harness.detectChanges();
      expect(harness.routeNativeElement!.querySelector('[role=alertdialog]')).toBeNull();
    });
    expect(router.url).toBe('/editor');
    expect(component.dirty).toBe(true);
    expect(document.activeElement).toBe(back);
  });

  it('requires an explicit leave decision and prevents leaving during a mutation', async () => {
    const { harness, component, router } = await editor();
    component.busy.set(true);
    const navigation = router.navigateByUrl('/catalogue/manufacturers/maker-a?page=2');
    await vi.waitFor(() => {
      harness.detectChanges();
      expect(harness.routeNativeElement!.querySelector('[role=alertdialog]')).not.toBeNull();
    });
    const leave = harness.routeNativeElement!.querySelector<HTMLButtonElement>('.danger-outline')!;
    expect(leave.disabled).toBe(true);
    leave.click();
    expect(router.url).toBe('/editor');
    component.busy.set(false);
    component.dirty = true;
    harness.detectChanges();
    leave.click();
    expect(await navigation).toBe(true);
    expect(router.url).toBe('/catalogue/manufacturers/maker-a?page=2');
  });

  it.each([
    ['/catalogue?page=2&brand=a', '/catalogue?page=2&brand=a'],
    [
      '/admin/catalogue-archive?kind=series&q=bus&page=3',
      '/admin/catalogue-archive?kind=series&q=bus&page=3',
    ],
    ['https://outside.test/catalogue', '/catalogue'],
    ['//outside.test/catalogue', '/catalogue'],
    ['/catalogueevil', '/catalogue'],
    ['/admin', '/admin'],
    ['/admin/users', '/catalogue'],
    ['/admin?other=true', '/catalogue'],
    ['/admin/catalogue-archive-other', '/catalogue'],
    ['/catalogue\\outside', '/catalogue'],
    ['/catalogue\n', '/catalogue'],
  ])('sanitizes the return destination %s', (value, expected) => {
    expect(safeCatalogueEditorReturn(value)).toBe(expected);
  });
});
