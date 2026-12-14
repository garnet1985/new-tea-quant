import React from 'react';
import PropTypes from 'prop-types';
import { sectionTone, sectionToneStyle } from './sectionTones';

export default function AssistantSection({ title, children }) {
  const tone = sectionTone(title);
  return (
    <section
      className={['ntq-assistant-md__section', tone ? 'is-toned' : ''].filter(Boolean).join(' ')}
      style={sectionToneStyle(tone)}
    >
      {children}
    </section>
  );
}

AssistantSection.propTypes = {
  title: PropTypes.string,
  children: PropTypes.node,
};
