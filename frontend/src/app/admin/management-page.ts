import { Component, inject } from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';
import { RouterLink } from '@angular/router';

import { AdminService } from '../core/admin.service';
import { ModerationService } from '../core/moderation.service';
import { ReleaseFeatures } from '../core/release-features';

@Component({
  selector: 'app-management-page',
  imports: [RouterLink],
  templateUrl: './management-page.html',
  styleUrl: './management-page.scss',
})
export class ManagementPage {
  protected readonly registration = toSignal(inject(AdminService).registrationControls());
  protected readonly release = inject(ReleaseFeatures);
  protected readonly moderation = inject(ModerationService);
}
