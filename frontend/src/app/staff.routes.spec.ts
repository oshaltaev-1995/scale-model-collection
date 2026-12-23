import { routes } from './app.routes';
import { staffPagesAvailable, staffRoutes } from './staff.routes.native';

describe('Desktop release boundary', () => {
  it('does not register the administrative screens used on the website', () => {
    expect(staffPagesAvailable).toBe(false);
    expect(staffRoutes()).toEqual([]);
    const web = routes.map((route) => route.path);
    expect(web).toEqual(
      expect.arrayContaining([
        'admin',
        'catalogue/manage',
        'catalogue/review',
        'catalogue/duplicates',
        'moderation',
      ]),
    );
  });
});
