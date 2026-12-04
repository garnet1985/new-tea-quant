const doc = {
  summary: '列表截断：默认露出 N 条，多余用 show more / less。通用原语，文案由调用方传入。',
  params: [
    {
      name: 'items',
      type: 'Array<any>',
      defaultValue: '[]',
      description: '完整列表；组件内部按 previewCount 切片。',
    },
    {
      name: 'previewCount',
      type: 'number',
      defaultValue: '2',
      description: '收起时露出的条数。',
    },
    {
      name: 'moreLabel',
      type: 'string | (hiddenCount) => ReactNode',
      defaultValue: "'Show more'",
      description: '展开按钮文案；函数形式可带剩余条数。',
    },
    {
      name: 'lessLabel',
      type: 'ReactNode',
      defaultValue: "'Show less'",
      description: '收起按钮文案。',
    },
    {
      name: 'bullet',
      type: 'boolean',
      defaultValue: 'true',
      description: '是否用 `-` 前缀列表样式。',
    },
    {
      name: 'renderItem',
      type: '(item, index) => ReactNode',
      description: '自定义每项渲染；默认直接输出 item。',
    },
    {
      name: 'empty',
      type: 'ReactNode',
      defaultValue: 'null',
      description: 'items 为空时的占位；null 则不渲染。',
    },
    {
      name: 'expanded / defaultExpanded / onExpandedChange',
      type: 'controlled | uncontrolled',
      description: '展开态；不传 expanded 则为非受控。',
    },
  ],
  scenarios: [
    '表格单元格里的依赖 / 标签长列表。',
    '详情侧栏摘要：先露两条再展开。',
  ],
  antiPatterns: [
    '大段段落截断用 DescriptionText（maxLines），不是本组件。',
    '整块面板折叠用 Accordion。',
    '不要把产品文案写死进组件；用 moreLabel / lessLabel 传入。',
  ],
};

export default doc;
