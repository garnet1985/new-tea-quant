import React from 'react';
import { applyReportT } from './reportLocale';

export function stockNameColumn(t) {
  return {
    field: 'stockName',
    headerName: applyReportT(t, 'ui.strategy.report.col.name', '名称'),
    flex: 1,
    minWidth: 120,
  };
}

export function stockCodeColumn({ onStockSelect, stockLinkEnabled, t } = {}) {
  return {
    field: 'stockCode',
    headerName: applyReportT(t, 'ui.strategy.report.col.code', '代码'),
    flex: 1,
    minWidth: 120,
    renderCell: (params) => {
      const code = params.value;
      if (!stockLinkEnabled || typeof onStockSelect !== 'function') {
        return code;
      }
      return (
        <button
          type="button"
          className="ntq-link"
          onClick={(event) => {
            event.stopPropagation();
            onStockSelect(params.row);
          }}
        >
          {code}
        </button>
      );
    },
  };
}
