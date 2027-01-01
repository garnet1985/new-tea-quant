/** 当前表格顺序里的股票；同一代码只保留第一次出现的行。 */
export function uniqueStockNavRows(rows, idOf = (row) => row?.stockCode) {
  const seen = new Set();
  const out = [];
  (Array.isArray(rows) ? rows : []).forEach((row) => {
    const id = String(idOf(row) || '').trim();
    if (!id || seen.has(id)) return;
    seen.add(id);
    out.push(row);
  });
  return out;
}

export function readSortedGridRows(apiRef, fallbackRows) {
  const sorted = apiRef?.current?.getSortedRows?.();
  if (Array.isArray(sorted)) return sorted;
  return Array.isArray(fallbackRows) ? fallbackRows : [];
}

export function stockNavRowsFromGrid(apiRef, fallbackRows, idOf) {
  return uniqueStockNavRows(readSortedGridRows(apiRef, fallbackRows), idOf);
}

export function stockNavIndex(rows, stockId, idOf = (row) => row?.stockCode) {
  const id = String(stockId || '');
  if (!id) return -1;
  return (Array.isArray(rows) ? rows : []).findIndex((row) => String(idOf(row) || '') === id);
}
