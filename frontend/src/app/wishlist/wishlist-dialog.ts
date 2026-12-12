import { Component } from '@angular/core';

/** Presentation shell for the Favourites removal confirmation. */
@Component({
  selector: 'app-wishlist-dialog',
  template: '<div class="modal-backdrop" role="presentation"><ng-content /></div>',
  styleUrl: './wishlist-dialog.scss',
})
export class WishlistDialog {}
