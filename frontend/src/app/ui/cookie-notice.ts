import { Component, inject } from '@angular/core';
import { RouterLink } from '@angular/router';

import { SiteAnalyticsService } from '../core/site-analytics.service';

@Component({
  selector: 'app-cookie-notice',
  imports: [RouterLink],
  templateUrl: './cookie-notice.html',
  styleUrl: './cookie-notice.scss',
})
export class CookieNotice {
  protected readonly analytics = inject(SiteAnalyticsService);
}
