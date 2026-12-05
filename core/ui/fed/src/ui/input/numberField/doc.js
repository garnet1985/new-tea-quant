const doc = {
  summary: '数字输入（实底 TextField 壳）。value / onChange 为 number | null；空为 null。标签走 Field。',
  params: [
    {
      name: 'value / onChange',
      type: 'number | null；onChange(next)',
      defaultValue: 'null',
      description: '受控数字；清空为 null。',
    },
    {
      name: 'integer',
      type: 'boolean',
      defaultValue: 'false',
      description: 'true 时只接受整数（inputMode=numeric）。',
    },
    {
      name: 'min / max / step',
      type: 'number?',
      defaultValue: '—',
      description: 'min/max 在变更时钳制；step 传给原生属性（步进 UI 可后续加）。',
    },
    {
      name: 'label / labelPlacement / tip / hint / error',
      type: '同 TextField',
      defaultValue: '—',
      description: '标签与校验展示。',
    },
    {
      name: 'maxWidth / surface / radius / disabled',
      type: '同 TextField',
      defaultValue: '—',
      description: '宽度与铬外观。',
    },
  ],
  scenarios: [
    '协议 type=number、表单数量/阈值。',
    'integer + min/step：类似决策股数（通用控件；业务 ± 胶囊仍可自绘）。',
  ],
  antiPatterns: [
    '长文本请用 TextField / TextArea。',
    '不要用 TextField type="number" 作为新代码默认（保留兼容旧 editor 路径时可迁到本组件）。',
  ],
};

export default doc;
