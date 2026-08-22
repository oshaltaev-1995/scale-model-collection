import { Component, inject } from '@angular/core';
import { Router, RouterLink } from '@angular/router';

import { AuthService } from '../core/auth.service';

@Component({
  imports: [RouterLink],
  selector: 'app-account-page',
  styleUrl: './account-page.scss',
  templateUrl: './account-page.html',
})
export class AccountPage {
  protected readonly auth = inject(AuthService);
  private readonly router = inject(Router);

  constructor() {
    if (this.auth.initialized() && !this.auth.user()) {
      void this.router.navigate(['/login']);
    }
  }

  protected collectionName(): string {
    return this.auth.user()?.default_collection_name === 'My Collection'
      ? $localize`:@@defaultCollectionName:My Collection`
      : (this.auth.user()?.default_collection_name ?? '');
  }
}
