/** 同日优先：买入 / 机会触发，其它类型靠后 */
const TYPE_PRIORITY = {
  buy: 0,
  opportunity: 1,
};

function markerGroupId(marker) {
  return String(
    marker?.detail?.opportunity_id
    || marker?.detail?.investment_id
    || marker?.opportunity_id
    || marker?.investment_id
    || '',
  ).trim();
}

/**
 * 单股图打开时的「第一个 event」：最早日期；同日优先 buy → opportunity。
 * @returns {{ date: string, groupId: string, marker: object }|null}
 */
export function pickFirstEventMarker(markers) {
  const list = (Array.isArray(markers) ? markers : [])
    .map((marker) => ({
      marker,
      date: String(marker?.date || '').trim(),
      type: String(marker?.type || '').trim(),
    }))
    .filter((row) => row.date);
  if (!list.length) return null;

  list.sort((a, b) => {
    if (a.date !== b.date) return a.date < b.date ? -1 : 1;
    const pa = Object.prototype.hasOwnProperty.call(TYPE_PRIORITY, a.type)
      ? TYPE_PRIORITY[a.type]
      : 50;
    const pb = Object.prototype.hasOwnProperty.call(TYPE_PRIORITY, b.type)
      ? TYPE_PRIORITY[b.type]
      : 50;
    return pa - pb;
  });

  const first = list[0];
  return {
    date: first.date,
    groupId: markerGroupId(first.marker),
    marker: first.marker,
  };
}
