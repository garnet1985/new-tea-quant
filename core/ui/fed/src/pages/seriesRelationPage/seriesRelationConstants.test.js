import { localizedText, normalizeSettings } from './seriesRelationConstants';

describe('localizedText', () => {
  it('reads loc() JSON payloads instead of [object Object]', () => {
    expect(localizedText({
      default: 'zh_hans',
      texts: [['en', 'Demo'], ['zh_hans', '演示']],
    })).toBe('演示');
  });

  it('drops the persisted [object Object] string', () => {
    expect(localizedText('[object Object]', 'banks_vs_baijiu')).toBe('banks_vs_baijiu');
  });
});

describe('normalizeSettings', () => {
  it('keeps a readable display_name from loc() objects', () => {
    const next = normalizeSettings({
      meta: {
        key: 'banks_vs_baijiu',
        display_name: {
          default: 'zh_hans',
          texts: [['en', 'Banks'], ['zh_hans', '银行对比']],
        },
      },
      series: [{ data_key: 'macro.lpr', field: 'lpr_1_y', label: 'LPR' }],
    });
    expect(next.meta.display_name).toBe('银行对比');
  });
});
