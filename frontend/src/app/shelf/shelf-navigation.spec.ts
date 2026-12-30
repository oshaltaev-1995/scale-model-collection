import { Location } from '@angular/common';
import { provideLocationMocks } from '@angular/common/testing';
import { Component } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { Router } from '@angular/router';
import { RouterTestingHarness } from '@angular/router/testing';
import { appConfig } from '../app.config';
import { pendingChangesGuard } from '../app.routes';
import { AuthService } from '../core/auth.service';
import { CollectionService } from '../core/collection.service';
import { ShelfModelPage } from './shelf-model-page';

@Component({ template: '' })
class SectionPage {}

it('returns to Duplicates after cancelling Back once and confirming the next Back', async () => {
  TestBed.configureTestingModule({
    providers: [
      ...appConfig.providers,
      provideLocationMocks(),
      { provide: AuthService, useValue: { user: () => ({ default_collection_id: 'main' }) } },
      { provide: CollectionService, useValue: {} },
    ],
  });
  const router = TestBed.inject(Router);
  const location = TestBed.inject(Location);
  router.resetConfig([
    { path: 'collections', component: SectionPage },
    { path: 'collections/new', component: ShelfModelPage, canDeactivate: [pendingChangesGuard] },
  ]);
  router.setUpLocationChangeListener();
  const harness = await RouterTestingHarness.create('/collections');
  const source = '/collections?section=duplicates&view=list';
  const editor = '/collections/new?section=duplicates&view=list';
  await harness.navigateByUrl(source);
  await harness.navigateByUrl(editor);
  const root = harness.routeNativeElement!;
  const name = root.querySelector<HTMLInputElement>('#shelf-name')!;
  name.value = 'Draft';
  name.dispatchEvent(new Event('input'));
  harness.detectChanges();

  const back = async (choice: string) => {
    location.back();
    await vi.waitFor(() => {
      harness.detectChanges();
      expect(root.querySelector('.editor-leave-dialog')).toBeTruthy();
    });
    root.querySelector<HTMLButtonElement>('.editor-leave-actions ' + choice)!.click();
    harness.detectChanges();
  };
  await back('.primary');
  await vi.waitFor(() => expect(location.path()).toBe(editor));
  expect(harness.routeNativeElement!.querySelector<HTMLInputElement>('#shelf-name')!.value).toBe(
    'Draft',
  );
  await back('.danger-outline');
  await vi.waitFor(() => expect(router.url).toBe(source));
  expect(location.path()).toBe(source);
});
