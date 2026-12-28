import React from 'react';
import PropTypes from 'prop-types';

export default function AssistantBars({ rowKey, rows }) {
  return (
    <div className="ntq-assistant-md__bars" aria-hidden="false">
      {rows.map((row, idx) => (
        <div key={`${rowKey}-bar${idx}`} className="ntq-assistant-md__bar">
          <div className="ntq-assistant-md__bar-label">{row.label}</div>
          <div className="ntq-assistant-md__bar-track">
            <div className="ntq-assistant-md__bar-fill" style={{ width: `${row.width}%` }} />
          </div>
        </div>
      ))}
    </div>
  );
}

AssistantBars.propTypes = {
  rowKey: PropTypes.string.isRequired,
  rows: PropTypes.arrayOf(PropTypes.shape({
    label: PropTypes.string,
    width: PropTypes.number,
  })).isRequired,
};
