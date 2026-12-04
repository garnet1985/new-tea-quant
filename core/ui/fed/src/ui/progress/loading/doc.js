const doc = {
  summary: '加载态：只有两种——整页 page、局部 inline（inlineRow 是 inline 的横排形态）。',
  params: [
    {
      name: 'variant',
      type: "'page' | 'inline' | 'inlineRow'",
      defaultValue: "'inline'",
      description: 'page=整页占位；inline=区块懒加载；inlineRow=工具条旁横排（仍属局部加载）。',
    },
    {
      name: 'message',
      type: 'ReactNode',
      defaultValue: 'null',
      description: '可选说明；page 时常配合 PageLayout.loadingMessage。',
    },
  ],
  scenarios: [
    '应用冷启动 / 页壳未就绪：LocaleBootstrap 或 PageLayout → variant="page"。',
    '列表区、卡片、设置子面板懒加载：variant="inline"。',
    '工具条旁短状态：variant="inlineRow"。',
  ],
  antiPatterns: [
    '不要为 locale 再单独套一层整页 spinner；PageLayout 传 localePrefix 即可。',
    '不要在 PageLayout 已 loading 时再在 children 里套第二个 page Loading。',
    '整页占位不要只用 LoadingBars；走本组件 page。',
  ],
};

export default doc;
