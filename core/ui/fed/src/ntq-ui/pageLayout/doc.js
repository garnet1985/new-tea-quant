const doc = {
  summary: '标准页壳：面包屑 + Banner + 正文。整页 loading 与 localePrefix 词条就绪共用 Loading page。',
  params: [
    { name: 'breadcrumbsItems', type: '{ label, to }[]', defaultValue: '[]', description: '祖先链。' },
    { name: 'breadcrumbsCurrent', type: 'ReactNode', defaultValue: '—', description: '当前页。' },
    { name: 'bannerTitle', type: 'ReactNode', defaultValue: '—', description: 'Banner 标题。' },
    { name: 'bannerDescription', type: 'ReactNode', defaultValue: 'null', description: 'Banner 说明。' },
    { name: 'bannerRightSlot', type: 'ReactNode', defaultValue: 'null', description: 'Banner 右侧。' },
    { name: 'loading', type: 'boolean', defaultValue: 'false', description: '数据未就绪 → 整页 Loading。' },
    {
      name: 'localePrefix',
      type: 'string',
      defaultValue: "''",
      description: '页面文案前缀；未就绪时并入整页 loading（勿再手写 localeLoading ||）。',
    },
    { name: 'loadingMessage', type: 'ReactNode', description: '整页 Loading 文案；默认 ui.ntq.page.loading。' },
    { name: 'showBreadcrumbs', type: 'boolean', defaultValue: 'true', description: '是否显示面包屑。' },
    { name: 'showBanner', type: 'boolean', defaultValue: 'true', description: '是否显示 Banner。' },
  ],
  scenarios: [
    '设置 / 列表 / 详情等标准业务页。',
  ],
  antiPatterns: [
    '不要在页面里再手拼一套面包屑+大标题。',
    '不要 loading={!ready || localeLoading}；传 localePrefix + loading={!ready}。',
    '局部懒加载用 Loading inline，不要再套第二套整页 spinner。',
  ],
};

export default doc;
