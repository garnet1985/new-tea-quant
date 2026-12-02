import React from 'react';
import './style.scss';

/**
 * 顶栏版本号展示（纯展示；版本 / 更新提示由 container 传入）。
 */
function AppVersion({
  label,
  updateHint = '',
  onUpdateClick,
  className = '',
  ...rest
}) {
  if (!label) return null;
  const rootClass = ['ntq-app-version', className].filter(Boolean).join(' ');
  const clickable = typeof onUpdateClick === 'function' && updateHint;

  return (
    <span className={rootClass} {...rest}>
      <span className="ntq-app-version__label">{label}</span>
      {updateHint ? (
        clickable ? (
          <button
            type="button"
            className="ntq-app-version__hint ntq-app-version__hint--button"
            onClick={onUpdateClick}
          >
            {updateHint}
          </button>
        ) : (
          <span className="ntq-app-version__hint">{updateHint}</span>
        )
      ) : null}
    </span>
  );
}

export default AppVersion;
