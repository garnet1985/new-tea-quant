import { interpolateNodes } from './useLocaleMessages';

describe('interpolateNodes', () => {
  it('keeps template order around placeholders', () => {
    const nodes = interpolateNodes('You have {total} left', { total: 12 });
    expect(nodes).toEqual(['You have ', 12, ' left']);
  });

  it('leaves unknown placeholders intact', () => {
    expect(interpolateNodes('Hi {name}', {})).toEqual(['Hi ', '{name}']);
  });
});
