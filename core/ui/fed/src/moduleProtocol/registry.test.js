import { isKnownUiType, MODULE_UI_TYPES } from './registry';

describe('moduleProtocol registry', () => {
  it('lists v1 seed types', () => {
    expect(MODULE_UI_TYPES).toEqual(
      expect.arrayContaining([
        'nav_item',
        'section',
        'message',
        'text',
        'text_input',
        'button',
        'number',
      ]),
    );
  });

  it('accepts known types only', () => {
    expect(isKnownUiType('number')).toBe(true);
    expect(isKnownUiType('custom_widget')).toBe(false);
  });
});
