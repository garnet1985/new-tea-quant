import React, { useMemo } from 'react';
import { DataGrid as MuiDataGrid, GridRow, useGridApiRef } from '@mui/x-data-grid';
import { enUS, zhCN } from '@mui/x-data-grid/locales';
import {
  DATA_GRID_CELL_LAYOUT_TOKENS,
  DATA_GRID_DENSITY_TOKENS,
  pickToken,
} from 'ui/tokens';
import { useLocaleContext } from 'service/locale/LocaleBootstrap';
import {
  DataGridLoadingOverlay,
  NTQ_DATA_GRID_LOADING_SLOTS,
} from './dataGridLoadingOverlay';
import './style.scss';

const LOCALE_TEXT_ZH = zhCN.components.MuiDataGrid.defaultProps.localeText;
const LOCALE_TEXT_EN = enUS.components.MuiDataGrid.defaultProps.localeText;

const DENSITY_TO_MUI = {
  sm: 'compact',
  md: 'standard',
};

/** 默认行高：为 40px 按钮等控件留出上下呼吸空间（auto 行高时由 getRowHeight 覆盖）。 */
const DENSITY_ROW_HEIGHT = {
  sm: 44,
  md: 56,
};

/** 表头高度：与 density 配套，避免各页自行覆盖导致不齐。 */
const DENSITY_HEADER_HEIGHT = {
  sm: 36,
  md: 40,
};

function resolveGridLocaleText(lang) {
  const code = String(lang || '').trim().toLowerCase();
  if (code === 'en') return LOCALE_TEXT_EN;
  return LOCALE_TEXT_ZH;
}

/**
 * NTQ 表格（MUI DataGrid 封装）。
 * - 按当前语言切换 MUI locale（分页等）；Loading 覆盖层、描边边框、禁用点击选行
 * - density：sm（紧凑）/ md（标准）
 * - cellLayout：center（单行垂直居中）/ wrap（多行换行顶齐）
 * - bordered：默认 true；嵌在已有描边容器内时可传 false
 * - 其余 props 透传给 MUI DataGrid（业务应优先用 density / cellLayout，少用 sx）
 *
 * @example
 * <DataGrid rows={rows} columns={columns} loading={loading} autoHeight />
 * <DataGrid density="sm" bordered={false} rows={…} columns={…} />
 * <DataGrid cellLayout="wrap" getRowHeight={() => 'auto'} rows={…} columns={…} />
 */
function DataGrid({
  density = 'md',
  cellLayout = 'center',
  bordered = true,
  className = '',
  slots,
  slotProps,
  localeText,
  disableRowSelectionOnClick = true,
  sx,
  ...rest
}) {
  const { lang } = useLocaleContext();
  const densityToken = pickToken(density, DATA_GRID_DENSITY_TOKENS, 'md');
  const cellLayoutToken = pickToken(cellLayout, DATA_GRID_CELL_LAYOUT_TOKENS, 'center');

  const mergedSlots = useMemo(() => ({
    ...NTQ_DATA_GRID_LOADING_SLOTS,
    ...slots,
  }), [slots]);

  const rootClass = [
    'ntq-data-grid',
    `ntq-data-grid--${densityToken}`,
    `ntq-data-grid--cell-${cellLayoutToken}`,
    bordered ? 'ntq-data-grid--bordered' : 'ntq-data-grid--borderless',
    className,
  ].filter(Boolean).join(' ');

  return (
    <MuiDataGrid
      rowHeight={DENSITY_ROW_HEIGHT[densityToken]}
      columnHeaderHeight={DENSITY_HEADER_HEIGHT[densityToken]}
      {...rest}
      className={rootClass}
      density={DENSITY_TO_MUI[densityToken]}
      disableRowSelectionOnClick={disableRowSelectionOnClick}
      localeText={localeText || resolveGridLocaleText(lang)}
      slots={mergedSlots}
      slotProps={slotProps}
      sx={sx}
    />
  );
}

export default DataGrid;
export {
  DataGridLoadingOverlay,
  NTQ_DATA_GRID_LOADING_SLOTS,
  LOCALE_TEXT_ZH as LOCALE_TEXT,
  /** 自定义行渲染时用（如行内进度条），避免业务直连 @mui/x-data-grid */
  GridRow,
  /** 读当前排序后的全部行，避免业务直连 @mui/x-data-grid */
  useGridApiRef,
};
