import {
  clampDockLayout,
  dockLayoutBounds,
  normalizeDockLayout,
  DOCK_LAYOUT_MIN_WIDTH,
  DOCK_LAYOUT_MIN_HEIGHT,
} from './dockLayout';

describe('dockLayout', () => {
  const viewport = { innerWidth: 1280, innerHeight: 800 };

  it('clamps width/height to min and max', () => {
    const out = clampDockLayout(
      { left: 100, top: 100, width: 100, height: 100 },
      viewport,
    );
    expect(out.width).toBe(DOCK_LAYOUT_MIN_WIDTH);
    expect(out.height).toBe(DOCK_LAYOUT_MIN_HEIGHT);
  });

  it('keeps panel inside the viewport', () => {
    const { maxWidth } = dockLayoutBounds(viewport);
    const out = clampDockLayout(
      { left: 5000, top: 5000, width: maxWidth, height: 400 },
      viewport,
    );
    expect(out.left + out.width).toBeLessThanOrEqual(viewport.innerWidth);
    expect(out.top + out.height).toBeLessThanOrEqual(viewport.innerHeight);
  });

  it('normalizeDockLayout rejects garbage', () => {
    expect(normalizeDockLayout(null)).toBeNull();
    expect(normalizeDockLayout({ left: 'x' })).toBeNull();
  });

  it('normalizeDockLayout accepts saved numbers', () => {
    const out = normalizeDockLayout(
      { left: 40, top: 60, width: 480, height: 500 },
      viewport,
    );
    expect(out).toEqual({ left: 40, top: 60, width: 480, height: 500 });
  });
});
