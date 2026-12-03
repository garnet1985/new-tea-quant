import React, { useCallback, useMemo, useState } from 'react';
import {
  Button,
  Heading,
  Message,
  NumberField,
  Section,
  Select,
  Switch,
  Text,
  TextField,
} from 'ui';
import { isKnownUiType } from './registry';

/**
 * 将协议 `ui` 节点树渲成官方组件。
 *
 * @param {object} props
 * @param {object|null} props.node  协议 ui 节点（type + 展示字段）
 * @param {object} [props.values]  字段值覆盖（key → value）；缺省用节点自带 value
 * @param {(key: string, next: *) => void} [props.onFieldChange]
 * @param {(meta: { action_id?: string, node: object }) => void} [props.onAction]
 * @param {object} [props.itemMeta]  条目 meta（如 action_id）
 */
function UiTree({
  node,
  values,
  onFieldChange,
  onAction,
  itemMeta = null,
}) {
  if (!node || typeof node !== 'object') return null;
  const type = node.type;
  if (!isKnownUiType(type)) return null;

  if (type === 'section') {
    const kids = Array.isArray(node.children) ? node.children : [];
    return (
      <Section className="ntq-module-ui-section" gap="md">
        {node.title ? <Heading level="h3">{node.title}</Heading> : null}
        {kids.map((child, index) => (
          <UiTree
            key={child.key || child.id || `${type}-${index}`}
            node={child}
            values={values}
            onFieldChange={onFieldChange}
            onAction={onAction}
            itemMeta={itemMeta}
          />
        ))}
      </Section>
    );
  }

  if (type === 'message') {
    const status = node.status || 'info';
    const body = node.body || node.title || '';
    return (
      <Message status={status} className="ntq-module-ui-message">
        {node.title && node.body ? (
          <>
            <strong>{node.title}</strong>
            {' '}
            {node.body}
          </>
        ) : body}
      </Message>
    );
  }

  if (type === 'button') {
    const actionId = itemMeta?.action_id || node.action_id;
    return (
      <Button
        disabled={Boolean(node.disabled)}
        onClick={() => {
          if (node.confirm && typeof window !== 'undefined') {
            if (!window.confirm(String(node.confirm))) return;
          }
          if (onAction) onAction({ action_id: actionId, node });
        }}
      >
        {node.label || '操作'}
      </Button>
    );
  }

  if (type === 'text') {
    return <Text className="ntq-module-ui-text">{node.body || ''}</Text>;
  }

  // nav_item 由设置页 SideNav 消费，不在内容树里画
  if (type === 'nav_item') return null;

  return (
    <FieldNode
      node={node}
      values={values}
      onFieldChange={onFieldChange}
    />
  );
}

function resolveValue(node, values) {
  const key = node.key;
  if (key && values && Object.prototype.hasOwnProperty.call(values, key)) {
    return values[key];
  }
  return node.value;
}

function FieldNode({ node, values, onFieldChange }) {
  const type = node.type;
  const key = node.key;
  const raw = resolveValue(node, values);

  const emit = useCallback((next) => {
    if (key && onFieldChange) onFieldChange(key, next);
  }, [key, onFieldChange]);

  if (type === 'number') {
    const num = raw === '' || raw === undefined ? null : raw;
    return (
      <NumberField
        label={node.label || ''}
        tip={node.help || ''}
        value={typeof num === 'number' ? num : null}
        onChange={emit}
        min={node.min}
        max={node.max}
        step={node.step}
        integer={Boolean(node.integer)}
        disabled={Boolean(node.disabled)}
      />
    );
  }

  if (type === 'text_input') {
    return (
      <TextField
        label={node.label || ''}
        tip={node.help || ''}
        value={raw ?? ''}
        onChange={(e) => emit(e.target.value)}
        disabled={Boolean(node.disabled)}
        placeholder={node.placeholder || ''}
      />
    );
  }

  if (type === 'switch') {
    return (
      <Switch
        label={node.label || key || ''}
        tip={node.help || ''}
        checked={Boolean(raw)}
        disabled={Boolean(node.disabled)}
        onChange={(e) => emit(e.target.checked)}
      />
    );
  }

  if (type === 'select') {
    const options = Array.isArray(node.options) ? node.options : [];
    return (
      <Select
        label={node.label || ''}
        tip={node.help || ''}
        value={raw ?? ''}
        disabled={Boolean(node.disabled)}
        onChange={(e) => emit(e.target.value)}
        options={options.map((opt) => ({
          value: opt.value,
          label: opt.label ?? String(opt.value),
        }))}
      />
    );
  }

  return null;
}

/**
 * 渲染槽位 items[]：每项 { id, module, order, ui, meta }。
 */
export function SlotItems({
  items,
  valuesByModule,
  onFieldChange,
  onAction,
}) {
  const sorted = useMemo(() => {
    const list = Array.isArray(items) ? [...items] : [];
    list.sort((a, b) => {
      const ao = Number(a?.order) || 0;
      const bo = Number(b?.order) || 0;
      if (ao !== bo) return ao - bo;
      return String(a?.module || '').localeCompare(String(b?.module || ''));
    });
    return list;
  }, [items]);

  return (
    <Section gap="lg" className="ntq-module-slot-items">
      {sorted.map((item) => (
        <div key={item.id || `${item.module}-${item.order}`} className="ntq-module-slot-item">
          <UiTree
            node={item.ui}
            values={valuesByModule?.[item.module]}
            onFieldChange={(key, next) => {
              if (onFieldChange) onFieldChange(item.module, key, next);
            }}
            onAction={onAction}
            itemMeta={item.meta || null}
          />
        </div>
      ))}
    </Section>
  );
}

/** 本地草稿：按 module 存字段，便于无 BFF 时试用解析器。 */
export function useSlotFieldDraft(initialByModule = {}) {
  const [valuesByModule, setValuesByModule] = useState(initialByModule);
  const onFieldChange = useCallback((module, key, next) => {
    setValuesByModule((prev) => ({
      ...prev,
      [module]: { ...(prev[module] || {}), [key]: next },
    }));
  }, []);
  return { valuesByModule, setValuesByModule, onFieldChange };
}

export default UiTree;
