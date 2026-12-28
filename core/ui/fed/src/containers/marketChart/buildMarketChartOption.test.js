import {
  buildMarketChartOption,
  resolveZoomFocusIndex,
  zoomRangeAroundIndex,
} from './buildMarketChartOption';
import {
  buildMarketChartOptionFromStockPayload,
  stockKlinePayloadToMarketChartModel,
} from './adapters/stockKlinePayload';

describe('buildMarketChartOption', () => {
  it('builds price + volume + oscillator panes', () => {
    const option = buildMarketChartOption({
      categories: ['20240103', '20240104', '20240105'],
      panes: [
        { id: 'price', heightRatio: 0.5, yAxis: { scale: true } },
        { id: 'volume', heightRatio: 0.15, yAxis: { scale: true } },
        { id: 'oscillator', heightRatio: 0.2, yAxis: { min: 0, max: 100 } },
      ],
      series: [
        {
          type: 'candlestick',
          paneId: 'price',
          key: 'kline',
          label: 'K线',
          data: [
            [10, 11, 9.5, 11.2],
            [11, 10.5, 10.2, 11.4],
            [10.5, 12, 10.4, 12.1],
          ],
        },
        {
          type: 'bar',
          paneId: 'volume',
          key: 'volume',
          label: '成交量',
          color: 'candle',
          data: [100, 120, 90],
        },
        {
          type: 'line',
          paneId: 'oscillator',
          key: 'rsi14',
          label: 'RSI(14)',
          data: [40, 55, 70],
        },
      ],
    });

    expect(option.grid).toHaveLength(3);
    expect(option.xAxis).toHaveLength(3);
    expect(option.yAxis[2].min).toBeLessThan(0);
    expect(option.yAxis[2].max).toBeGreaterThan(100);
    expect(option.series.find((s) => s.type === 'candlestick')).toBeTruthy();
    expect(option.series.find((s) => s.name === '成交量').type).toBe('bar');
    expect(option.series.find((s) => s.name === 'RSI(14)').yAxisIndex).toBe(2);
    expect(option.dataZoom[0].xAxisIndex).toEqual([0, 1, 2]);
  });

  it('keeps price y-axis above zero when PSAR overlay injects zeros', () => {
    const option = buildMarketChartOption({
      categories: ['20240103', '20240104', '20240105'],
      panes: [{ id: 'price', heightRatio: 1, yAxis: { scale: true } }],
      series: [
        {
          type: 'candlestick',
          paneId: 'price',
          key: 'kline',
          label: 'K线',
          data: [
            [18, 18.5, 17.5, 18.8],
            [18.5, 19, 18, 19.2],
            [19, 18.2, 17.8, 19.1],
          ],
        },
        {
          type: 'line',
          paneId: 'price',
          key: 'psars',
          label: 'PSAR 空',
          data: [0, 0, 17.2],
        },
      ],
      hoverGoalLevels: [
        { kind: 'take_profit', price: 22, label: 'win20%' },
        { kind: 'stop_loss', price: 15, label: 'loss20%' },
      ],
    });
    const psar = option.series.find((s) => s.name === 'PSAR 空');
    expect(psar.data).toEqual([null, null, 17.2]);
    const y = option.yAxis[0];
    const min = y.min({ min: 0, max: 22 });
    const max = y.max({ min: 0, max: 22 });
    expect(min).toBeGreaterThan(10);
    expect(max).toBeGreaterThan(20);
    expect(min).toBeLessThan(16);
  });

  it('renders macd histogram as signed bars on a macd pane', () => {
    const option = buildMarketChartOption({
      categories: ['20240103', '20240104'],
      panes: [
        { id: 'price', heightRatio: 0.55 },
        { id: 'macd', heightRatio: 0.25, yAxis: { scale: true } },
      ],
      series: [
        {
          type: 'candlestick',
          paneId: 'price',
          label: 'K线',
          data: [[10, 11, 9, 12], [11, 10, 9.5, 11.5]],
        },
        {
          type: 'line',
          paneId: 'macd',
          key: 'dif',
          label: 'DIF',
          data: [0.1, -0.2],
        },
        {
          type: 'bar',
          paneId: 'macd',
          key: 'hist',
          label: 'MACDh',
          color: 'signed',
          data: [0.05, -0.08],
        },
      ],
    });
    const hist = option.series.find((s) => s.name === 'MACDh');
    expect(hist.type).toBe('bar');
    expect(hist.data[0].itemStyle.color).toBeTruthy();
    expect(hist.data[1].value).toBe(-0.08);
  });
});

describe('stockKlinePayload adapter', () => {
  function payload(overrides = {}) {
    return {
      candles: [
        { date: '20240103', open: 10, close: 11, low: 9.5, high: 11.2, volume: 1000 },
        { date: '20240104', open: 11, close: 10.5, low: 10.2, high: 11.4, volume: 1100 },
        { date: '20240105', open: 10.5, close: 12, low: 10.4, high: 12.1, volume: 900 },
      ],
      markers: [
        { type: 'buy', date: '20240103', label: '买入', detail: { entry_price: 10.1 } },
        {
          type: 'exit_end',
          date: '20240105',
          label: '交易完成·盈利',
          detail: { roi: 0.1, is_profit: true, is_final: true },
        },
      ],
      ...overrides,
    };
  }

  it('maps volume and oscillator into MarketChartModel panes', () => {
    const model = stockKlinePayloadToMarketChartModel(
      payload({
        indicator_series: [
          {
            key: 'sma20',
            label: 'SMA(20)',
            panel: 'overlay',
            data: [10, 10.5, 11],
          },
          {
            key: 'rsi14',
            label: 'RSI(14)',
            panel: 'oscillator',
            data: [40, 50, 60],
          },
          {
            key: 'macdh',
            label: 'MACDh',
            panel: 'macd',
            kind: 'bar',
            pane_group: 'macd:12_26_9',
            color: 'signed',
            data: [0.1, -0.2, 0.05],
          },
        ],
      }),
    );
    expect(model.panes.map((p) => p.id)).toEqual([
      'price',
      'volume',
      'oscillator',
      'macd:12_26_9',
    ]);
    const subHeights = model.panes.filter((p) => p.id !== 'price').map((p) => p.heightRatio);
    expect(subHeights.every((h) => h === subHeights[0])).toBe(true);
    const priceH = model.panes.find((p) => p.id === 'price').heightRatio;
    expect(priceH / subHeights[0]).toBeGreaterThanOrEqual(5);
    expect(model.panes.find((p) => p.id === 'volume').title).toBe('成交量');
    expect(model.panes.find((p) => p.id === 'macd:12_26_9').title).toBe('MACD');
    expect(model.panes.find((p) => p.id === 'oscillator').title).toMatch(/RSI/);
    expect(model.series.some((s) => s.type === 'candlestick')).toBe(true);
    expect(model.series.some((s) => s.key === 'volume')).toBe(true);
    expect(model.series.find((s) => s.key === 'macdh').type).toBe('bar');
  });

  it('applies linked_ohlcv and macro_step chart layers', () => {
    const model = stockKlinePayloadToMarketChartModel(
      payload({
        indicator_series: [],
        chart_layers: [
          {
            role: 'linked_ohlcv',
            data_key: 'stock.kline.weekly',
            label: '周收',
            points: [
              { date: '20240103', close: 10.2 },
              { date: '20240105', close: 11.5 },
            ],
          },
          {
            role: 'macro_step',
            data_key: 'macro.gdp',
            label: 'GDP YoY',
            points: [{ date: '20240101', value: 5.2 }],
          },
          {
            role: 'event_pins',
            data_key: 'stock.finance.quarterly',
            label: '财报',
            events: [
              {
                date: '20240105',
                label: '财报',
                quarter: '2023Q4',
                snapshot: { roe: 12.3 },
              },
            ],
          },
        ],
      }),
    );
    expect(model.series.some((s) => s.key === 'layer:stock.kline.weekly')).toBe(true);
    expect(model.panes.some((p) => String(p.id).startsWith('macro:'))).toBe(true);
    expect(model.markers.some((m) => m.key === 'finance')).toBe(false);
    expect(model.financeEvents).toHaveLength(1);
    expect(model.financeDates).toEqual(['20240105']);
    const option = buildMarketChartOption(model);
    const kline = option.series.find((s) => s.type === 'candlestick');
    expect(kline.markLine.data.some((row) => row.xAxis === '20240105' && row.label?.formatter === '财报')).toBe(true);
  });

  it('draws take-profit / stop-loss markLines from hoverGoalLevels', () => {
    const option = buildMarketChartOptionFromStockPayload(
      payload({
        hoverGoalLevels: [
          { kind: 'take_profit', price: 12, label: '止盈' },
          { kind: 'stop_loss', price: 8, label: '止损' },
        ],
      }),
    );
    const candle = option.series.find((s) => s.type === 'candlestick');
    const ys = (candle?.markLine?.data || []).map((row) => row.yAxis);
    expect(ys).toEqual(expect.arrayContaining([12, 8]));
    const goalLabels = candle.markLine.data
      .filter((row) => row.yAxis != null)
      .map((row) => row.label?.formatter);
    expect(goalLabels).toEqual(expect.arrayContaining(['止盈', '止损']));
    expect(goalLabels.every((text) => !/\d+\.\d{2}/.test(String(text)))).toBe(true);
  });

  it('drops SuperTrend/PSAR auxiliary columns before painting', () => {
    const model = stockKlinePayloadToMarketChartModel(
      payload({
        indicator_series: [
          {
            key: 'supert_10_3.0',
            label: 'SUPERTREND 主轨',
            panel: 'overlay',
            data: [9, 9.5, 10],
          },
          {
            key: 'supertd_10_3.0',
            label: 'SUPERTREND',
            panel: 'overlay',
            data: [1, -1, 1],
          },
          {
            key: 'psarl_0.02_0.2',
            label: 'PSAR 多',
            panel: 'overlay',
            data: [9.2, 9.3, 9.4],
          },
          {
            key: 'psaraf_0.02_0.2',
            label: 'PSARAF',
            panel: 'overlay',
            data: [0.02, 0.04, 0.06],
          },
          {
            key: 'psarr_0.02_0.2',
            label: 'PSARR',
            panel: 'overlay',
            data: [0, 1, 0],
          },
        ],
      }),
    );
    const keys = model.series.map((s) => s.key);
    expect(keys).toContain('supert_10_3.0');
    expect(keys).toContain('psarl_0.02_0.2');
    expect(keys).not.toContain('supertd_10_3.0');
    expect(keys).not.toContain('psaraf_0.02_0.2');
    expect(keys).not.toContain('psarr_0.02_0.2');
  });

  it('draws outer top/bottom borders and one line between panes', () => {
    const option = buildMarketChartOptionFromStockPayload(
      payload({
        indicator_series: [
          {
            key: 'rsi14',
            label: 'RSI(14)',
            panel: 'oscillator',
            data: [40, 50, 60],
          },
        ],
      }),
    );
    const hLines = (option.graphic || []).filter(
      (g) => g.type === 'rect' && g.shape?.height === 1,
    );
    // price 顶 + price底/volume顶 + volume底/osc顶 + osc底 → 4
    expect(hLines.length).toBe(4);
  });

  it('does not cap candlestick width with barMaxWidth', () => {
    const option = buildMarketChartOptionFromStockPayload(payload());
    const kline = option.series.find((s) => s.type === 'candlestick');
    expect(kline.barMaxWidth).toBeUndefined();
    expect(kline.barWidth).toBe('78%');
  });

  it('preserves business marker scatter semantics via option builder', () => {
    const option = buildMarketChartOptionFromStockPayload(payload());
    const buy = option.series.find((s) => s.name === '买入');
    const end = option.series.find((s) => s.name === '交易完成·盈利');
    expect(buy.type).toBe('scatter');
    expect(buy.data[0].value).toEqual(['20240103', 9.5]);
    expect(end.data[0].value).toEqual(['20240105', 12.1]);
    expect(option.dataZoom[0].filterMode).toBe('filter');

    const html = option.tooltip.formatter([
      {
        seriesType: 'candlestick',
        axisValue: '20240103',
        dataIndex: 0,
      },
      {
        seriesType: 'scatter',
        seriesName: '买入',
        axisValue: '20240103',
        data: {
          value: ['20240103', 9.5],
          _markerMeta: buy.data[0]._markerMeta,
        },
      },
    ]);
    expect(html).toContain('买入');
    expect(html).toContain('入场价');
    expect(html).toContain('开盘');
    expect(html).toContain('涨跌');
  });

  it('shows close-to-close change from pre_close, else the previous bar', () => {
    const option = buildMarketChartOptionFromStockPayload(
      payload({
        candles: [
          { date: '20240103', open: 10, close: 11, low: 9.5, high: 11.2, volume: 1000, pre_close: 10 },
          { date: '20240104', open: 11, close: 10.5, low: 10.2, high: 11.4, volume: 1100 },
        ],
      }),
    );
    const first = option.tooltip.formatter([
      { seriesType: 'candlestick', axisValue: '20240103', dataIndex: 0 },
    ]);
    const second = option.tooltip.formatter([
      { seriesType: 'candlestick', axisValue: '20240104', dataIndex: 1 },
    ]);
    expect(first).toContain('+10.00%');
    expect(second).toContain('-4.55%');
  });

  it('computes change from unadjusted close and pre_close on qfq bars', () => {
    const option = buildMarketChartOptionFromStockPayload(
      payload({
        candles: [
          {
            date: '20230217',
            open: 21.58,
            close: 23.8,
            low: 21.21,
            high: 23.8,
            volume: 456789,
            pre_close: 20.66,
            raw: { close: 34.89, pre_close: 31.72 },
          },
        ],
      }),
    );
    const html = option.tooltip.formatter([
      { seriesType: 'candlestick', axisValue: '20230217', dataIndex: 0 },
    ]);
    expect(html).toContain('收盘 23.80');
    expect(html).toContain('+9.99%');
    expect(html).not.toContain('+15.20%');
  });

  it('keeps a scatter point for each staged exit', () => {
    const option = buildMarketChartOptionFromStockPayload(
      payload({
        markers: [
          { type: 'buy', date: '20240103', label: '买入', detail: { entry_price: 10.1 } },
          {
            type: 'take_profit',
            date: '20240104',
            label: '止盈',
            detail: { goal_name: 'win20%', exit_ratio: 0.5, roi: 0.05, is_final: false },
          },
          {
            type: 'exit_end',
            date: '20240105',
            label: '交易完成·盈利',
            detail: {
              goal_name: 'win30%',
              exit_ratio: 0.5,
              roi: 0.1,
              is_profit: true,
              is_final: true,
            },
          },
        ],
      }),
    );
    const mid = option.series.find((s) => s.name === '止盈');
    const end = option.series.find((s) => s.name === '交易完成·盈利');
    expect(mid.data.map((d) => d.value[0])).toEqual(['20240104']);
    expect(end.data.map((d) => d.value[0])).toEqual(['20240105']);
    const html = option.tooltip.formatter([
      {
        seriesType: 'scatter',
        seriesName: '止盈',
        axisValue: '20240104',
        data: {
          value: ['20240104', 11.4],
          _markerMeta: mid.data[0]._markerMeta,
        },
      },
    ]);
    expect(html).toContain('win20%');
    expect(html).toContain('50%');
  });

  it('collapses same-day staged exits into one pin', () => {
    const option = buildMarketChartOptionFromStockPayload(
      payload({
        markers: [
          { type: 'buy', date: '20240103', label: '买入', detail: { entry_price: 10.1 } },
          {
            type: 'take_profit',
            date: '20240105',
            label: '止盈',
            detail: { goal_name: 'win20%', exit_ratio: 0.5, roi: 0.05 },
          },
          {
            type: 'take_profit',
            date: '20240105',
            label: '止盈',
            detail: { goal_name: 'win30%', exit_ratio: 0.5, roi: 0.1 },
          },
        ],
      }),
    );
    const mid = option.series.find((s) => s.name === '止盈');
    expect(mid.data).toHaveLength(1);
    expect(mid.data[0].value).toEqual(['20240105', 12.1]);
    expect(mid.data[0]._markerMeta.tooltipHtml).toContain('win20%、win30%');
    expect(mid.data[0]._markerMeta.tooltipHtml).toContain('100%');
  });

  it('scales all pins in the hovered investment group', () => {
    const option = buildMarketChartOptionFromStockPayload(
      payload({
        markers: [
          {
            type: 'buy',
            date: '20240103',
            label: '买入',
            detail: { opportunity_id: 'inv-a', entry_price: 10.1 },
          },
          {
            type: 'take_profit',
            date: '20240104',
            label: '止盈',
            detail: { opportunity_id: 'inv-a', goal_name: 'win20%', exit_ratio: 0.5 },
          },
          {
            type: 'exit_end',
            date: '20240105',
            label: '交易完成·盈利',
            detail: { opportunity_id: 'inv-a', is_profit: true, is_final: true },
          },
          {
            type: 'buy',
            date: '20240105',
            label: '买入',
            detail: { opportunity_id: 'inv-b', entry_price: 11 },
          },
        ],
        highlightGroupId: 'inv-a',
      }),
    );
    const buy = option.series.find((s) => s.name === '买入');
    const mid = option.series.find((s) => s.name === '止盈');
    const end = option.series.find((s) => s.name === '交易完成·盈利');
    expect(typeof buy.symbolSize).toBe('function');
    expect(buy.symbolSize(buy.data[0])).toBeGreaterThan(buy.symbolSize(buy.data[1]));
    expect(mid.symbolSize(mid.data[0])).toBe(buy.symbolSize(buy.data[0]));
    expect(end.symbolSize(end.data[0])).toBe(buy.symbolSize(buy.data[0]));
  });

  it('zooms around zoomFocusDate instead of the default end window', () => {
    const cats = Array.from({ length: 400 }, (_, i) => String(20240101 + i));
    const focusDate = cats[200];
    const option = buildMarketChartOption({
      categories: cats,
      zoomFocusDate: focusDate,
      panes: [{ id: 'price', heightRatio: 1, yAxis: { scale: true } }],
      series: [{
        type: 'candlestick',
        paneId: 'price',
        key: 'kline',
        label: 'K线',
        data: cats.map(() => [10, 11, 9, 12]),
      }],
    });
    const zoom = option.dataZoom[0];
    const expected = zoomRangeAroundIndex(cats.length, resolveZoomFocusIndex(cats, focusDate));
    const defaultEnd = zoomRangeAroundIndex(cats.length, -1);
    expect(zoom.start).toBeCloseTo(expected.start, 5);
    expect(zoom.end).toBeCloseTo(expected.end, 5);
    expect(zoom.start).toBeGreaterThan(0);
    expect(zoom.end).toBeLessThan(100);
    // 默认是末段窗口；focus 在中段时应明显不同
    expect(zoom.start).not.toBeCloseTo(defaultEnd.start, 5);
  });
});
