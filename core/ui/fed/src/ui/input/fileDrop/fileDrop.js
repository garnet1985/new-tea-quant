import React, {
  useCallback,
  useEffect,
  useMemo,
  useRef,
  useState,
} from 'react';
import Field from 'ui/input/field';
import useControlId from 'ui/input/useControlId';
import Icon from 'ui/icon/icon';
import Tag from 'ui/tag/tag';
import { FIELD_LABEL_PLACEMENTS, pickToken } from 'ui/tokens';
import { inputChromeClass } from 'ui/input/controlChrome';
import '../_control.scss';
import './style.scss';

/** @typedef {'type' | 'file_too_large' | 'total_too_large' | 'too_many'} FileDropRejectReason */

/**
 * @typedef {object} FileDropRejection
 * @property {File} file
 * @property {FileDropRejectReason} reason
 */

/**
 * 归一 accept：字符串或数组 → token 列表（扩展名 / MIME / image/*）。
 * @param {string|string[]|null|undefined} accept
 * @returns {string[]}
 */
export function normalizeAccept(accept) {
  if (accept == null || accept === '') return [];
  const raw = Array.isArray(accept) ? accept : String(accept).split(',');
  return raw.map((item) => String(item).trim()).filter(Boolean);
}

/**
 * @param {File} file
 * @param {string[]} acceptTokens
 */
export function fileMatchesAccept(file, acceptTokens) {
  if (!acceptTokens.length) return true;
  const name = String(file?.name || '');
  const dot = name.lastIndexOf('.');
  const ext = dot >= 0 ? name.slice(dot).toLowerCase() : '';
  const type = String(file?.type || '').toLowerCase();

  return acceptTokens.some((token) => {
    const t = String(token).trim().toLowerCase();
    if (!t) return false;
    if (t.startsWith('.')) return ext === t;
    if (t.endsWith('/*')) {
      const prefix = t.slice(0, -1);
      return type.startsWith(prefix);
    }
    return type === t;
  });
}

/**
 * 校验候选文件（相对已有列表）。
 * @param {File[]} candidates
 * @param {object} opts
 * @param {File[]} [opts.current]
 * @param {boolean} [opts.multiple]
 * @param {string|string[]} [opts.accept]
 * @param {number|null} [opts.maxFileSize] 单文件字节上限；null/≤0 不限
 * @param {number|null} [opts.maxTotalSize] 总字节上限；null/≤0 不限
 * @param {number|null} [opts.maxFiles] 多选时文件数上限；null/≤0 不限
 * @returns {{ accepted: File[], rejected: FileDropRejection[] }}
 */
export function validateFiles(candidates, opts = {}) {
  const current = Array.isArray(opts.current) ? opts.current : [];
  const multiple = Boolean(opts.multiple);
  const acceptTokens = normalizeAccept(opts.accept);
  const maxFileSize = Number(opts.maxFileSize) > 0 ? Number(opts.maxFileSize) : null;
  const maxTotalSize = Number(opts.maxTotalSize) > 0 ? Number(opts.maxTotalSize) : null;
  const maxFiles = Number(opts.maxFiles) > 0 ? Number(opts.maxFiles) : null;

  const accepted = [];
  const rejected = [];
  let runningTotal = current.reduce((sum, f) => sum + (Number(f?.size) || 0), 0);
  let runningCount = multiple ? current.length : 0;

  const list = Array.from(candidates || []).filter(Boolean);
  for (const file of list) {
    if (!fileMatchesAccept(file, acceptTokens)) {
      rejected.push({ file, reason: 'type' });
      continue;
    }
    const size = Number(file.size) || 0;
    if (maxFileSize != null && size > maxFileSize) {
      rejected.push({ file, reason: 'file_too_large' });
      continue;
    }
    if (!multiple) {
      if (maxTotalSize != null && size > maxTotalSize) {
        rejected.push({ file, reason: 'total_too_large' });
        continue;
      }
      accepted.length = 0;
      accepted.push(file);
      runningTotal = size;
      runningCount = 1;
      continue;
    }
    if (maxFiles != null && runningCount >= maxFiles) {
      rejected.push({ file, reason: 'too_many' });
      continue;
    }
    if (maxTotalSize != null && runningTotal + size > maxTotalSize) {
      rejected.push({ file, reason: 'total_too_large' });
      continue;
    }
    accepted.push(file);
    runningTotal += size;
    runningCount += 1;
  }

  return { accepted, rejected };
}

function formatBytes(bytes) {
  const n = Number(bytes) || 0;
  if (n < 1024) return `${n} B`;
  if (n < 1024 * 1024) return `${(n / 1024).toFixed(n < 10 * 1024 ? 1 : 0)} KB`;
  return `${(n / (1024 * 1024)).toFixed(n < 10 * 1024 * 1024 ? 1 : 0)} MB`;
}

function sameFile(a, b) {
  return a === b
    || (
      a
      && b
      && a.name === b.name
      && a.size === b.size
      && a.lastModified === b.lastModified
    );
}

function rejectLabel(reason) {
  if (reason === 'type') return '类型不符';
  if (reason === 'file_too_large') return '单文件过大';
  if (reason === 'total_too_large') return '总大小超限';
  if (reason === 'too_many') return '数量超限';
  return '无法添加';
}

/**
 * 拖放 / 点选文件输入。
 * 只做前端筛选与选择态；上传由调用方完成。
 *
 * @example
 * <FileDrop
 *   label="策略包"
 *   accept={['.zip', 'application/zip']}
 *   maxFileSize={20 * 1024 * 1024}
 *   value={files}
 *   onChange={setFiles}
 * />
 */
function FileDrop({
  label = '',
  labelPlacement = 'above',
  tip = '',
  hint = '',
  error = '',
  required = false,
  value,
  defaultValue,
  onChange,
  onReject,
  multiple = false,
  accept = '',
  maxFileSize = null,
  maxTotalSize = null,
  maxFiles = null,
  disabled = false,
  name = '',
  id = '',
  className = '',
  placeholder = '',
  surface = 'solid',
  radius = 'sm',
  /** 默认限制约 32rem；传 false 随父级拉满 */
  maxWidth = true,
}) {
  const controlId = useControlId(id);
  const inputRef = useRef(null);
  const dragDepthRef = useRef(0);
  const isControlled = value !== undefined;
  const [internal, setInternal] = useState(() => (
    Array.isArray(defaultValue) ? defaultValue : []
  ));
  const [dragging, setDragging] = useState(false);
  const [rejectFlash, setRejectFlash] = useState('');

  const files = useMemo(
    () => (isControlled ? (Array.isArray(value) ? value : []) : internal),
    [internal, isControlled, value],
  );

  const placement = pickToken(labelPlacement, FIELD_LABEL_PLACEMENTS, 'above');
  const hasFieldChrome = placement !== 'none' || tip || hint || error || label;
  const widthClass = maxWidth ? 'ntq-input--capped-area' : 'ntq-input--fluid';
  const chromeClass = inputChromeClass({ surface, radius });
  const acceptAttr = useMemo(() => normalizeAccept(accept).join(','), [accept]);
  const acceptTokens = useMemo(() => normalizeAccept(accept), [accept]);

  useEffect(() => {
    if (!rejectFlash) return undefined;
    const timer = window.setTimeout(() => setRejectFlash(''), 3200);
    return () => window.clearTimeout(timer);
  }, [rejectFlash]);

  const commitFiles = useCallback((next) => {
    if (!isControlled) setInternal(next);
    onChange?.(next);
  }, [isControlled, onChange]);

  const applyCandidates = useCallback((candidateList) => {
    if (disabled) return;
    const incoming = Array.from(candidateList || []).filter(Boolean);
    if (!incoming.length) return;

    const base = multiple ? files : [];
    const unique = incoming.filter(
      (file) => !base.some((existing) => sameFile(existing, file)),
    );
    const { accepted, rejected } = validateFiles(unique, {
      current: base,
      multiple,
      accept: acceptTokens,
      maxFileSize,
      maxTotalSize,
      maxFiles,
    });

    if (rejected.length) {
      onReject?.(rejected);
      const first = rejected[0];
      setRejectFlash(
        `${first.file?.name || '文件'}：${rejectLabel(first.reason)}`
          + (rejected.length > 1 ? `（另有 ${rejected.length - 1} 个未加入）` : ''),
      );
    } else {
      setRejectFlash('');
    }

    if (!accepted.length) return;
    commitFiles(multiple ? [...base, ...accepted] : accepted.slice(0, 1));
  }, [
    acceptTokens,
    commitFiles,
    disabled,
    files,
    maxFileSize,
    maxFiles,
    maxTotalSize,
    multiple,
    onReject,
  ]);

  const openPicker = () => {
    if (disabled) return;
    inputRef.current?.click();
  };

  const onInputChange = (event) => {
    const list = event.target.files;
    applyCandidates(list);
    // 允许再次选择同一文件
    event.target.value = '';
  };

  const onDragEnter = (event) => {
    event.preventDefault();
    event.stopPropagation();
    if (disabled) return;
    dragDepthRef.current += 1;
    setDragging(true);
  };

  const onDragOver = (event) => {
    event.preventDefault();
    event.stopPropagation();
    if (disabled) return;
    if (event.dataTransfer) event.dataTransfer.dropEffect = 'copy';
  };

  const onDragLeave = (event) => {
    event.preventDefault();
    event.stopPropagation();
    if (disabled) return;
    dragDepthRef.current = Math.max(0, dragDepthRef.current - 1);
    if (dragDepthRef.current === 0) setDragging(false);
  };

  const onDrop = (event) => {
    event.preventDefault();
    event.stopPropagation();
    dragDepthRef.current = 0;
    setDragging(false);
    if (disabled) return;
    applyCandidates(event.dataTransfer?.files);
  };

  const removeAt = (index) => {
    if (disabled) return;
    commitFiles(files.filter((_, i) => i !== index));
  };

  const clearAll = () => {
    if (disabled) return;
    commitFiles([]);
    setRejectFlash('');
  };

  const dropHint = placeholder || (
    multiple
      ? '拖入文件到此处，或点击选择（可多选）'
      : '拖入文件到此处，或点击选择'
  );

  const limitsHint = [
    acceptTokens.length ? `类型：${acceptTokens.join('、')}` : '',
    maxFileSize ? `单文件 ≤ ${formatBytes(maxFileSize)}` : '',
    maxTotalSize ? `合计 ≤ ${formatBytes(maxTotalSize)}` : '',
    multiple && maxFiles ? `最多 ${maxFiles} 个` : '',
  ].filter(Boolean).join(' · ');

  const zoneClass = [
    'ntq-file-drop',
    widthClass,
    chromeClass,
    dragging ? 'is-dragging' : '',
    disabled ? 'is-disabled' : '',
    error ? 'is-error' : '',
    files.length ? 'has-files' : '',
    !hasFieldChrome ? className : '',
  ].filter(Boolean).join(' ');

  const control = (
    <div className={zoneClass}>
      <input
        ref={inputRef}
        id={controlId}
        name={name || undefined}
        type="file"
        className="ntq-file-drop__input"
        accept={acceptAttr || undefined}
        multiple={multiple}
        disabled={disabled}
        onChange={onInputChange}
        tabIndex={-1}
        aria-hidden="true"
      />
      <div
        className="ntq-file-drop__zone"
        role="button"
        tabIndex={disabled ? -1 : 0}
        aria-disabled={disabled || undefined}
        aria-label={label || dropHint}
        onClick={openPicker}
        onKeyDown={(event) => {
          if (event.key === 'Enter' || event.key === ' ') {
            event.preventDefault();
            openPicker();
          }
        }}
        onDragEnter={onDragEnter}
        onDragOver={onDragOver}
        onDragLeave={onDragLeave}
        onDrop={onDrop}
      >
        <span className="ntq-file-drop__icon" aria-hidden="true">
          <Icon name="uploadFile" size="lg" tone={dragging ? 'cyan' : 'muted'} />
        </span>
        <span className="ntq-file-drop__copy">
          <span className="ntq-file-drop__title">
            {dragging ? '松开以添加文件' : dropHint}
          </span>
          {limitsHint ? (
            <span className="ntq-file-drop__limits ntq-muted">{limitsHint}</span>
          ) : null}
        </span>
      </div>

      {files.length ? (
        <ul className="ntq-file-drop__list" aria-label="已选文件">
          {files.map((file, index) => (
            <li key={`${file.name}-${file.size}-${file.lastModified}-${index}`} className="ntq-file-drop__item">
              <Tag
                status="neutral"
                variant="outline"
                onDelete={disabled ? undefined : () => removeAt(index)}
              >
                {`${file.name}（${formatBytes(file.size)}）`}
              </Tag>
            </li>
          ))}
        </ul>
      ) : null}

      {(files.length > 1 || (files.length === 1 && multiple)) && !disabled ? (
        <button
          type="button"
          className="ntq-file-drop__clear ntq-link"
          onClick={clearAll}
        >
          清空已选
        </button>
      ) : null}

      {rejectFlash ? (
        <p className="ntq-file-drop__reject" role="status">{rejectFlash}</p>
      ) : null}
    </div>
  );

  if (!hasFieldChrome) {
    return control;
  }

  return (
    <Field
      label={label}
      labelPlacement={placement}
      tip={tip}
      hint={hint}
      error={error}
      htmlFor={controlId}
      required={required}
      bindControlId={false}
      className={[widthClass, className].filter(Boolean).join(' ')}
    >
      {control}
    </Field>
  );
}

export default FileDrop;
