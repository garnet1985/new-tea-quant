import React from 'react';
import PropTypes from 'prop-types';

export default function AssistantTable({ rowKey, header, body, renderCell }) {
  return (
    <div className="ntq-assistant-md__table-wrap">
      <table className="ntq-assistant-md__table">
        <thead>
          <tr>
            {header.map((cell, idx) => (
              <th key={`${rowKey}-h${idx}`}>{renderCell(cell, `${rowKey}-h${idx}`)}</th>
            ))}
          </tr>
        </thead>
        {body.length ? (
          <tbody>
            {body.map((row, rIdx) => (
              <tr key={`${rowKey}-r${rIdx}`}>
                {row.map((cell, cIdx) => (
                  <td key={`${rowKey}-r${rIdx}c${cIdx}`}>
                    {renderCell(cell, `${rowKey}-r${rIdx}c${cIdx}`)}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        ) : null}
      </table>
    </div>
  );
}

AssistantTable.propTypes = {
  rowKey: PropTypes.string.isRequired,
  header: PropTypes.arrayOf(PropTypes.string).isRequired,
  body: PropTypes.arrayOf(PropTypes.arrayOf(PropTypes.string)).isRequired,
  renderCell: PropTypes.func.isRequired,
};
