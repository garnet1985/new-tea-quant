import request from 'service/request';
import {
  fetchModuleDisablePreview,
  fetchModulesCatalog,
  navItemsFromSlot,
  setModuleEnabled,
} from './modulesApi';

jest.mock('service/request', () => ({
  __esModule: true,
  default: {
    getJson: jest.fn(),
    putJson: jest.fn(),
  },
  API_VERSION_PREFIX: '/api/v1',
}));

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

describe('modules catalog / enabled API helpers', () => {
  beforeEach(() => {
    request.getJson.mockReset();
    request.putJson.mockReset();
  });

  it('fetchModulesCatalog unwraps message.modules', async () => {
    request.getJson.mockResolvedValue({
      status: 'ok',
      message: { modules: [{ name: 'demo_ext', can_disable: true }] },
    });
    const list = await fetchModulesCatalog();
    expect(list).toEqual([{ name: 'demo_ext', can_disable: true }]);
    expect(request.getJson).toHaveBeenCalledWith('/api/v1/modules/catalog', { silent: true });
  });

  it('fetchModuleDisablePreview maps cascade fields', async () => {
    request.getJson.mockResolvedValue({
      status: 'ok',
      message: {
        module: 'base',
        will_disable: ['top', 'mid', 'base'],
        cascade: ['top', 'mid'],
        requires_confirm: true,
      },
    });
    const preview = await fetchModuleDisablePreview('base');
    expect(preview.cascade).toEqual(['top', 'mid']);
    expect(preview.requires_confirm).toBe(true);
  });

  it('setModuleEnabled sends cascade flag', async () => {
    request.putJson.mockResolvedValue({
      status: 'ok',
      message: {
        module: { name: 'base', enabled: false },
        disabled: ['top', 'mid', 'base'],
      },
    });
    const result = await setModuleEnabled('base', false, { cascade: true });
    expect(result.disabled).toEqual(['top', 'mid', 'base']);
    expect(request.putJson).toHaveBeenCalledWith(
      '/api/v1/modules/base/enabled',
      { body: { enabled: false, cascade: true } },
    );
  });
});
