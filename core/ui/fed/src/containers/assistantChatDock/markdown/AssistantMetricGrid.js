import React from 'react';
import PropTypes from 'prop-types';

export default function AssistantMetricGrid({ rowKey, cards, renderValue }) {
  return (
    <div className="ntq-assistant-md__metrics">
      {cards.map((card, idx) => (
        <div key={`${rowKey}-m${idx}`} className="ntq-assistant-md__metric">
          <div className="ntq-assistant-md__metric-title">{card.title}</div>
          <div
            className={[
              'ntq-assistant-md__metric-value',
              card.value ? '' : 'is-empty',
            ].filter(Boolean).join(' ')}
          >
            {card.value ? renderValue(card.value, `${rowKey}-m${idx}-v`) : '\u00a0'}
          </div>
          {card.hint ? (
            <div className="ntq-assistant-md__metric-hint">{card.hint}</div>
          ) : null}
        </div>
      ))}
    </div>
  );
}

AssistantMetricGrid.propTypes = {
  rowKey: PropTypes.string.isRequired,
  cards: PropTypes.arrayOf(PropTypes.shape({
    title: PropTypes.string,
    value: PropTypes.string,
    hint: PropTypes.string,
  })).isRequired,
  renderValue: PropTypes.func.isRequired,
};
