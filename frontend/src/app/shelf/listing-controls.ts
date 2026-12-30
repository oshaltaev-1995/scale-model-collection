import { Component, DestroyRef, inject, input, output, signal, OnInit } from '@angular/core';
import { RouterLink } from '@angular/router';
import { FormsModule } from '@angular/forms';
import { firstValueFrom } from 'rxjs';
import {
  CollectionItem,
  CollectionService,
  ItemMedia,
  VisibilityState,
} from '../core/collection.service';
import { ExchangeService, OwnerExchangeOfferState } from '../core/exchange.service';
import { PublicProfileService } from '../core/public-profile.service';
import { InfoDisclosure } from '../ui/info-disclosure';

@Component({
  selector: 'app-listing-controls',
  imports: [FormsModule, RouterLink, InfoDisclosure],
  templateUrl: './listing-controls.html',
  styleUrl: './listing-controls.scss',
})
export class ListingControls implements OnInit {
  readonly item = input.required<CollectionItem>();
  readonly changed = output<CollectionItem>();
  readonly duplicate = input.required<boolean>();
  readonly exchangeEnabled = input.required<boolean>();
  private readonly api = inject(CollectionService);
  private readonly profile = inject(PublicProfileService);
  private readonly exchange = inject(ExchangeService);
  private readonly destroy = inject(DestroyRef);
  protected readonly offer = signal<OwnerExchangeOfferState | null>(null);
  protected readonly mode = signal<'offer' | 'visibility' | 'withdraw'>('visibility');
  protected readonly loading = signal(false);
  protected readonly working = signal(false);
  protected readonly failed = signal(false);
  protected readonly noProfile = signal(false);
  protected readonly visibility = signal<VisibilityState | null>(null);
  protected readonly media = signal<ItemMedia[]>([]);
  protected readonly selected = signal<string[]>([]);
  protected visibilityLabel() {
    return this.item().visibility === 'public'
      ? $localize`:@@circleHide:Hide from profile`
      : $localize`:@@circleShow:Show on profile`;
  }
  protected confirmed = false;
  protected description = '';
  protected readonly eligible = () =>
    this.exchangeEnabled() &&
    this.duplicate() &&
    this.item().catalogue_item_id &&
    !this.item().catalogue_link_state;
  ngOnInit() {
    void this.loadOffer();
  }
  private async loadOffer() {
    if (!this.exchangeEnabled() || !this.duplicate()) return;
    this.loading.set(true);
    try {
      this.offer.set(await firstValueFrom(this.exchange.getOwnerState(this.item().id)));
    } catch {
      this.failed.set(true);
    } finally {
      this.loading.set(false);
    }
  }
  protected source(m: ItemMedia) {
    return m.derivatives.find((d) => d.kind === 'detail')?.url;
  }
  protected pick(id: string) {
    this.selected.update((ids) => (ids.includes(id) ? ids.filter((i) => i !== id) : [...ids, id]));
  }
  protected async open(dialog: HTMLDialogElement, mode: 'offer' | 'visibility' | 'withdraw') {
    this.confirmed = false;
    this.description = '';
    this.selected.set([]);
    this.media.set([]);
    this.visibility.set(null);
    this.noProfile.set(false);
    this.failed.set(false);
    this.mode.set(mode);
    this.loading.set(true);
    dialog.showModal();
    const id = this.item().id;
    try {
      const visibility = await firstValueFrom(this.api.getItemVisibility(id));
      if (this.destroy.destroyed) return;
      if (visibility.updated_at !== this.item().updated_at) throw new Error('STALE_ITEM');
      if (mode === 'offer' || (mode === 'visibility' && visibility.visibility === 'private')) {
        const profile = await firstValueFrom(this.profile.getOwn());
        if (profile.status !== 'active') {
          this.noProfile.set(true);
          return;
        }
      }
      if (mode === 'offer') {
        const photos = await firstValueFrom(this.api.listMedia(id));
        this.media.set(
          photos.filter(
            (m) =>
              m.collection_item_id === id && m.processing_status === 'ready' && !!this.source(m),
          ),
        );
      }
      this.visibility.set(visibility);
    } catch (error) {
      if (this.profile.isNotFound(error) && mode !== 'withdraw') this.noProfile.set(true);
      else this.failed.set(true);
    } finally {
      this.loading.set(false);
    }
  }
  protected async apply(dialog: HTMLDialogElement) {
    const row = this.item(),
      visibility = this.visibility();
    if (this.working() || !visibility || this.loading() || this.failed()) return;
    const mode = this.mode();
    if (
      (mode === 'offer' || (mode === 'visibility' && visibility.visibility === 'private')) &&
      !this.confirmed
    )
      return;
    this.working.set(true);
    try {
      if (mode === 'offer') {
        this.offer.set(
          await firstValueFrom(
            this.exchange.publish(row.id, {
              description: this.description.trim(),
              photo_ids: this.selected(),
              publish_item: true,
              expected_updated_at: visibility.updated_at,
            }),
          ),
        );
      } else if (mode === 'withdraw') {
        this.offer.set(await firstValueFrom(this.exchange.withdraw(row.id)));
      } else {
        await firstValueFrom(
          this.api.setItemVisibility(
            row.id,
            visibility.visibility === 'public' ? 'private' : 'public',
            visibility.updated_at,
          ),
        );
        await this.loadOffer();
      }
      const fresh = await firstValueFrom(this.api.getItem(row.id));
      if (!this.destroy.destroyed) {
        dialog.close();
        this.changed.emit(fresh);
      }
    } catch {
      this.failed.set(true);
    } finally {
      this.working.set(false);
    }
  }
}
