import React, { useState } from 'react';
import './style.scss';

/**
 * 列表截断：默认露出 previewCount 条，多余用 show more / less。
 * 通用原语（非产品壳）；文案由调用方传入。
 *
 * @example
 * <ShowMoreList
 *   items={deps}
 *   previewCount={2}
 *   moreLabel={(n) => `Show ${n} more`}
 *   lessLabel="Show less"
 * />
 */
function ShowMoreList({
  items = [],
  previewCount = 2,
  moreLabel = 'Show more',
  lessLabel = 'Show less',
  empty = null,
  className = '',
  listClassName = '',
  bullet = true,
  getItemKey,
  renderItem,
  expanded: expandedProp,
  defaultExpanded = false,
  onExpandedChange,
}) {
  const list = Array.isArray(items) ? items : [];
  const controlled = expandedProp !== undefined;
  const [innerExpanded, setInnerExpanded] = useState(Boolean(defaultExpanded));
  const expanded = controlled ? Boolean(expandedProp) : innerExpanded;

  const setExpanded = (next) => {
    if (!controlled) setInnerExpanded(next);
    if (typeof onExpandedChange === 'function') onExpandedChange(next);
  };

  if (list.length === 0) {
    return empty == null ? null : empty;
  }

  const limit = Math.max(0, Number(previewCount) || 0);
  const needsToggle = list.length > limit;
  const visible = expanded || !needsToggle ? list : list.slice(0, limit);
  const hiddenCount = Math.max(0, list.length - limit);
  const moreText = typeof moreLabel === 'function' ? moreLabel(hiddenCount) : moreLabel;

  const rootClass = [
    'ntq-show-more-list',
    className,
  ].filter(Boolean).join(' ');
  const ulClass = [
    'ntq-show-more-list__items',
    bullet ? 'ntq-show-more-list__items--bullet' : '',
    listClassName,
  ].filter(Boolean).join(' ');

  return (
    <div className={rootClass}>
      <ul className={ulClass}>
        {visible.map((item, index) => {
          const key = typeof getItemKey === 'function'
            ? getItemKey(item, index)
            : (typeof item === 'string' || typeof item === 'number' ? item : index);
          const content = typeof renderItem === 'function'
            ? renderItem(item, index)
            : item;
          return <li key={key}>{content}</li>;
        })}
      </ul>
      {needsToggle ? (
        <button
          type="button"
          className="ntq-link ntq-show-more-list__toggle"
          onClick={(e) => {
            e.stopPropagation();
            setExpanded(!expanded);
          }}
        >
          {expanded ? lessLabel : moreText}
        </button>
      ) : null}
    </div>
  );
}

export default ShowMoreList;
