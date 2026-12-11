import { Component } from '@angular/core';

/** Presentation shell; projected forms retain their existing parent state and handlers. */
@Component({
  selector: 'app-wishlist-dialog',
  template: '<div class="modal-backdrop" role="presentation"><ng-content /></div>',
  styleUrl: './wishlist-dialog.scss',
})
export class WishlistDialog {}
