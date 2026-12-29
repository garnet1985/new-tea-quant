import {
  buildChartOption,
  formatChartNumber,
  localizedText,
  normalizeSettings,
} from './seriesRelationConstants';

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

describe('chart tooltip', () => {
  it('keeps a fixed number of decimals', () => {
    expect(formatChartNumber(-0.8283704492425807)).toBe('-0.83');
    expect(formatChartNumber(null)).toBe('—');
  });

  it('formats axis tooltip values instead of dumping raw floats', () => {
    const option = buildChartOption({
      calendar: ['20231207'],
      series: [{ id: 's0', label: 'LPR 1Y', points: [{ date: '20231207', norm: 0.5815085535420114 }] }],
    });
    const html = option.tooltip.formatter([
      {
        axisValue: '20231207',
        marker: '',
        seriesName: 'LPR 1Y',
        value: 0.5815085535420114,
      },
    ]);
    expect(html).toContain('0.58');
    expect(html).not.toContain('0.5815085535420114');
  });
});
