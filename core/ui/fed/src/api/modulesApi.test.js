import { navItemsFromSlot } from './modulesApi';

describe('navItemsFromSlot', () => {
  it('maps nav_item contributions to SideNav shape', () => {
    const items = navItemsFromSlot([
      {
        id: 'nav.b',
        module: 'b',
        order: 20,
        ui: { type: 'nav_item', label: 'B', section: 'b' },
      },
      {
        id: 'nav.a',
        module: 'a',
        order: 10,
        ui: { type: 'nav_item', label: 'A', section: 'a' },
      },
      {
        id: 'skip',
        module: 'x',
        order: 1,
        ui: { type: 'message', body: 'no' },
      },
    ]);
    expect(items.map((i) => i.id)).toEqual(['a', 'b']);
    expect(items[0]).toMatchObject({ label: 'A', to: '/settings/a', module: 'a' });
  });
});
