import { DatePipe } from '@angular/common';
import { Component, inject, OnInit, signal } from '@angular/core';
import { ActivatedRoute, RouterLink } from '@angular/router';
import { finalize } from 'rxjs';

import { PublicProfile, PublicProfileService } from '../core/public-profile.service';

@Component({
  imports: [DatePipe, RouterLink],
  selector: 'app-public-profile-page',
  styleUrl: './public-profile-page.scss',
  templateUrl: './public-profile-page.html',
})
export class PublicProfilePage implements OnInit {
  private readonly profiles = inject(PublicProfileService);
  private readonly route = inject(ActivatedRoute);

  protected readonly profile = signal<PublicProfile | null>(null);
  protected readonly loading = signal(true);
  protected readonly notFound = signal(false);
  protected readonly error = signal('');

  ngOnInit(): void {
    const handle = this.route.snapshot.paramMap.get('handle') ?? '';
    this.profiles
      .getPublic(handle)
      .pipe(finalize(() => this.loading.set(false)))
      .subscribe({
        next: (profile) => this.profile.set(profile),
        error: (error) => {
          if (this.profiles.isNotFound(error)) this.notFound.set(true);
          else this.error.set(this.profiles.errorMessage(error));
        },
      });
  }

  protected initial(): string {
    return this.profile()?.display_name.trim().charAt(0).toLocaleUpperCase() || '•';
  }
}
