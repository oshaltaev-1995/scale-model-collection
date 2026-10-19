import type { AuthUser } from './auth.service';

export function canManageCatalogue(user: AuthUser | null | undefined): boolean {
  return Boolean(user?.is_owner_admin || user?.is_catalogue_reviewer);
}
