import {
  interpolateNodes,
  missingMessageKey,
  resolveTemplate,
} from './useLocaleMessages';

describe('interpolateNodes', () => {
  it('keeps template order around placeholders', () => {
    const nodes = interpolateNodes('You have {total} left', { total: 12 });
    expect(nodes).toEqual(['You have ', 12, ' left']);
  });

  it('leaves unknown placeholders intact', () => {
    expect(interpolateNodes('Hi {name}', {})).toEqual(['Hi ', '{name}']);
  });
});

describe('resolveTemplate', () => {
  const bag = { 'ui.demo.title': 'Hello' };

  it('uses bag hit', () => {
    expect(resolveTemplate(bag, 'ui.demo.title', '你好', 'en')).toBe('Hello');
  });

  it('zh_hans may use Chinese code fallback', () => {
    expect(resolveTemplate({}, 'ui.demo.missing', '你好', 'zh_hans')).toBe('你好');
  });

  it('en missing shows marker instead of Chinese fallback', () => {
    expect(resolveTemplate({}, 'ui.demo.missing', '你好', 'en')).toBe(
      missingMessageKey('ui.demo.missing'),
    );
  });

  it('empty lang does not use Chinese fallback (FOUC guard)', () => {
    expect(resolveTemplate({}, 'ui.demo.missing', '你好', '')).toBe('');
  });

  it('loading opts return empty instead of Chinese fallback', () => {
    expect(
      resolveTemplate({}, 'ui.demo.missing', '你好', 'en', { loading: true }),
    ).toBe('');
  });
});
