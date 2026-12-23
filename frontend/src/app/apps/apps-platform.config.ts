export type AppPlatformStatus = 'testing' | 'available';

export interface AppPlatformRelease {
  status: AppPlatformStatus;
  publicUrl: string | null;
}

/**
 * Public distribution contract. A download action may only be rendered when
 * the platform is available and a stable, verified public URL is present.
 */
export const APP_PLATFORM_RELEASES = {
  macos: { status: 'testing', publicUrl: null },
  windows: { status: 'testing', publicUrl: null },
  ios: { status: 'testing', publicUrl: null },
  web: { status: 'available', publicUrl: '/login' },
} as const satisfies Record<'macos' | 'windows' | 'ios' | 'web', AppPlatformRelease>;
