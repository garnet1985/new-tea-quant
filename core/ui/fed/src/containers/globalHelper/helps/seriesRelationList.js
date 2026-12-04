/** 序列关系列表：`/advanced/series-relation` */
export function matchSeriesRelationList(pathname) {
  const path = String(pathname || '').replace(/\/+$/, '') || '/';
  return path === '/advanced/series-relation';
}

export const SERIES_RELATION_LIST_HELP = {
  id: 'series-relation-list',
  version: 1,
  trigger: 'enter',
  match: matchSeriesRelationList,
  steps: [
    {
      pages: [
        {
          titleKey: 'ui.help.series_relation_list.intro.title',
          bodyKey: 'ui.help.series_relation_list.intro.body',
          title: '走势关联',
          body: '「走势关联」用来看两条或多条曲线的相关度：是一起上升，还是一个升另一个降；形状是否相似，却总是一快一慢。用这个工具可以把这些关系直观对比出来。',
        },
      ],
    },
    {
      target: 'series-relation-list-refresh',
      pages: [
        {
          titleKey: 'ui.help.series_relation_list.refresh.title',
          bodyKey: 'ui.help.series_relation_list.refresh.body',
          title: '刷新',
          body: '重新加载当前的走势关联场景列表，无需重启应用。',
        },
      ],
    },
    {
      target: 'series-relation-list-create',
      pages: [
        {
          titleKey: 'ui.help.series_relation_list.create.title',
          bodyKey: 'ui.help.series_relation_list.create.body',
          title: '新建',
          body: '创建一个新的走势关联场景，并查看它们之间的关系。',
        },
      ],
    },
  ],
};