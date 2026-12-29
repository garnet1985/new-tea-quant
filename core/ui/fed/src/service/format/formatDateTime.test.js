import {
  calendarDayKey,
  formatCalendarDate,
  formatDateTime,
  formatVersionPickTime,
  parseDateTime,
  toDateInputValue,
  toYyyymmdd,
} from './formatDateTime';

describe('parseDateTime', () => {
  it('parses ISO with T, space separator, and microseconds', () => {
    const a = parseDateTime('2024-01-02T15:30:45.123456');
    const b = parseDateTime('2024-01-02 15:30:45.123456');
    expect(a).toBeInstanceOf(Date);
    expect(b).toBeInstanceOf(Date);
    expect(a.getFullYear()).toBe(2024);
    expect(a.getMonth()).toBe(0);
    expect(a.getDate()).toBe(2);
    expect(a.getHours()).toBe(15);
    expect(a.getMinutes()).toBe(30);
    expect(b.getTime()).toBe(a.getTime());
  });

  it('parses YYYYMMDD as local calendar date', () => {
    const d = parseDateTime('20240902');
    expect(d.getFullYear()).toBe(2024);
    expect(d.getMonth()).toBe(8);
    expect(d.getDate()).toBe(2);
  });

  it('parses YYYYMMDDHHMM as local datetime', () => {
    const d = parseDateTime('202501021500');
    expect(d.getFullYear()).toBe(2025);
    expect(d.getMonth()).toBe(0);
    expect(d.getDate()).toBe(2);
    expect(d.getHours()).toBe(15);
    expect(d.getMinutes()).toBe(0);
  });

  it('parses date-only ISO as local calendar date', () => {
    const d = parseDateTime('2024-09-02');
    expect(d.getFullYear()).toBe(2024);
    expect(d.getMonth()).toBe(8);
    expect(d.getDate()).toBe(2);
    expect(d.getHours()).toBe(0);
  });

  it('returns null for empty or invalid values', () => {
    expect(parseDateTime('')).toBeNull();
    expect(parseDateTime(null)).toBeNull();
    expect(parseDateTime('not-a-date')).toBeNull();
  });
});

describe('formatCalendarDate', () => {
  it('formats YYYYMMDD and passes through YYYY-MM-DD', () => {
    expect(formatCalendarDate('20261119')).toBe('2026-11-19');
    expect(formatCalendarDate('2025-12-31')).toBe('2025-12-31');
    expect(formatCalendarDate('')).toBe('');
    expect(formatCalendarDate('', { empty: '—' })).toBe('—');
    expect(formatCalendarDate('T0')).toBe('T0');
  });

  it('formats YYYYMMDDHHMM with clock time', () => {
    expect(formatCalendarDate('202501021500')).toBe('2025-01-02 15:00');
    expect(formatCalendarDate('2025-01-02 09:30')).toBe('2025-01-02 09:30');
  });
});

describe('toYyyymmdd', () => {
  it('turns a date-input value into the settings YYYYMMDD form', () => {
    expect(toYyyymmdd('2026-12-08')).toBe('20261208');
    expect(toYyyymmdd('20261208')).toBe('20261208');
    expect(toYyyymmdd('')).toBe('');
    expect(toYyyymmdd('not-a-date')).toBe('not-a-date');
  });
});

describe('toDateInputValue', () => {
  it('shows stored YYYYMMDD in the native date input', () => {
    expect(toDateInputValue('20261208')).toBe('2026-12-08');
    expect(toDateInputValue('2026-12-08')).toBe('2026-12-08');
    expect(toDateInputValue('')).toBe('');
    expect(toDateInputValue('T0')).toBe('');
  });
});

describe('calendarDayKey', () => {
  it('floors event stamps to YYYY-MM-DD', () => {
    expect(calendarDayKey('202501021500')).toBe('2025-01-02');
    expect(calendarDayKey('2025-01-02 15:00')).toBe('2025-01-02');
    expect(calendarDayKey('20250102')).toBe('2025-01-02');
    expect(calendarDayKey('')).toBe('');
  });
});

describe('formatDateTime', () => {
  const now = new Date(2026, 8, 2, 22, 0, 0);

  it('uses 今天 / 昨天 / same-year / other-year for list style', () => {
    expect(formatDateTime(new Date(2026, 8, 2, 9, 5), { style: 'list', now }))
      .toBe('今天 09:05');
    expect(formatDateTime(new Date(2026, 8, 1, 18, 0), { style: 'list', now }))
      .toBe('昨天 18:00');
    expect(formatDateTime(new Date(2026, 0, 15, 8, 0), { style: 'list', now }))
      .toBe('1月15日 08:00');
    expect(formatDateTime(new Date(2024, 11, 31, 23, 59), { style: 'list', now }))
      .toBe('2024年12月31日 23:59');
  });

  it('formats absolute timestamps with seconds', () => {
    expect(formatDateTime(new Date(2024, 0, 2, 15, 30, 45), { style: 'absolute' }))
      .toBe('2024-01-02 15:30:45');
  });

  it('falls back to the original string when unparseable', () => {
    expect(formatDateTime('weird')).toBe('weird');
  });
});

describe('formatVersionPickTime', () => {
  it('labels created vs updated', () => {
    expect(formatVersionPickTime({
      createdAt: '2026-09-02T09:05:00',
      updatedAt: '2026-09-02T09:05:00',
    })).toMatch(/^创建于 /);
    expect(formatVersionPickTime({
      createdAt: '2026-09-01T09:05:00',
      updatedAt: '2026-09-02T09:05:00',
    })).toMatch(/^更新于 /);
  });
});
