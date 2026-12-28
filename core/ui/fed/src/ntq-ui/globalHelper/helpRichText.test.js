import { renderHelpRichText } from './helpRichText';

describe('renderHelpRichText', () => {
  it('returns plain string unchanged when there are no terms', () => {
    expect(renderHelpRichText('普通说明。')).toBe('普通说明。');
  });

  it('wraps 「term」 segments in highlight spans', () => {
    const view = renderHelpRichText('先看「严格模式」，再看「演示模式」。');
    expect(Array.isArray(view)).toBe(true);
    expect(view[0]).toBe('先看');
    expect(view[1].props.className).toBe('ntq-global-helper__term');
    expect(view[1].props.children).toBe('「严格模式」');
    expect(view[2]).toBe('，再看');
    expect(view[3].props.children).toBe('「演示模式」');
    expect(view[4]).toBe('。');
  });
});
