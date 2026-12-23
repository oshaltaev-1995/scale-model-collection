import { staffPagesAvailable } from '../staff.routes';
import type { AuthUser } from './auth.service';

export function canAdministerSite(user: AuthUser | null | undefined): boolean {
  return staffPagesAvailable && Boolean(user?.is_owner_admin || user?.is_site_admin);
}
