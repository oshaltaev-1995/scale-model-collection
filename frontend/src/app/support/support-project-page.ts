import { Component, inject } from '@angular/core';
import { RouterLink } from '@angular/router';

import { SUPPORT_PROJECT_CHANNEL } from '../core/support-project-channel';

@Component({
  imports: [RouterLink],
  selector: 'app-support-project-page',
  styleUrl: './support-project-page.scss',
  templateUrl: './support-project-page.html',
})
export class SupportProjectPage {
  protected readonly channel = inject(SUPPORT_PROJECT_CHANNEL);
}
