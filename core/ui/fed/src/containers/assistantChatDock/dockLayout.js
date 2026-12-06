/**
 * Assistant dock panel layout: clamp + localStorage helpers.
 * Desktop only; mobile keeps CSS default near-full panel.
 */

export const DOCK_LAYOUT_MIN_WIDTH = 320;
export const DOCK_LAYOUT_MIN_HEIGHT = 360;
export const DOCK_LAYOUT_MAX_WIDTH = 920;
export const DOCK_LAYOUT_EDGE = 8;

/**
 * @param {{ innerWidth?: number, innerHeight?: number }} [viewport]
 * @returns {{ maxWidth: number, maxHeight: number, edge: number }}
 */
export function dockLayoutBounds(viewport = typeof window !== 'undefined' ? window : {}) {
  const vw = Math.max(320, Number(viewport.innerWidth) || 1280);
  const vh = Math.max(480, Number(viewport.innerHeight) || 800);
  const edge = DOCK_LAYOUT_EDGE;
  return {
    maxWidth: Math.min(DOCK_LAYOUT_MAX_WIDTH, Math.max(DOCK_LAYOUT_MIN_WIDTH, vw - edge * 2)),
    maxHeight: Math.max(DOCK_LAYOUT_MIN_HEIGHT, vh - edge * 2),
    edge,
    vw,
    vh,
  };
}

/**
 * @param {unknown} raw
 * @param {{ innerWidth?: number, innerHeight?: number }} [viewport]
 * @returns {{ left: number, top: number, width: number, height: number } | null}
 */
export function normalizeDockLayout(raw, viewport) {
  if (!raw || typeof raw !== 'object') return null;
  const left = Number(raw.left);
  const top = Number(raw.top);
  const width = Number(raw.width);
  const height = Number(raw.height);
  if (![left, top, width, height].every((n) => Number.isFinite(n))) return null;
  return clampDockLayout({ left, top, width, height }, viewport);
}

/**
 * @param {{ left: number, top: number, width: number, height: number }} layout
 * @param {{ innerWidth?: number, innerHeight?: number }} [viewport]
 */
export function clampDockLayout(layout, viewport) {
  const { maxWidth, maxHeight, edge, vw, vh } = dockLayoutBounds(viewport);
  let width = Math.min(maxWidth, Math.max(DOCK_LAYOUT_MIN_WIDTH, layout.width));
  let height = Math.min(maxHeight, Math.max(DOCK_LAYOUT_MIN_HEIGHT, layout.height));
  let left = layout.left;
  let top = layout.top;
  left = Math.min(Math.max(edge, left), Math.max(edge, vw - width - edge));
  top = Math.min(Math.max(edge, top), Math.max(edge, vh - height - edge));
  return {
    left: Math.round(left),
    top: Math.round(top),
    width: Math.round(width),
    height: Math.round(height),
  };
}

/**
 * @returns {boolean}
 */
export function isDockLayoutDesktop() {
  if (typeof window === 'undefined' || !window.matchMedia) return false;
  return window.matchMedia('(min-width: 768px)').matches;
}
