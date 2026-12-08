/** 图鉴用规范摘要（中文）。 */
const doc = {
  summary: '拖放 / 点选文件区。支持单多选、扩展名与大小限制；只做前端筛选，上传由调用方完成。',
  params: [
    {
      name: 'value / onChange / defaultValue',
      type: 'File[] 受控 / 非受控',
      defaultValue: '[]',
      description: '已选文件列表。单选时长度 0 或 1；多选时追加。',
    },
    {
      name: 'multiple',
      type: 'boolean',
      defaultValue: 'false',
      description: 'false=单文件（新选覆盖）；true=可追加多文件。',
    },
    {
      name: 'accept',
      type: "string | string[]",
      defaultValue: "''",
      description: "扩展名或 MIME，如 '.png' / 'image/*' / ['.zip','application/zip']。",
    },
    {
      name: 'maxFileSize / maxTotalSize',
      type: 'number | null（字节）',
      defaultValue: 'null',
      description: '单文件 / 合计大小上限；null 或不大于 0 表示不限。',
    },
    {
      name: 'maxFiles',
      type: 'number | null',
      defaultValue: 'null',
      description: '多选时文件个数上限；单选忽略。',
    },
    {
      name: 'onReject',
      type: '(rejections) => void',
      defaultValue: '—',
      description: "被拒文件列表：{ file, reason }；reason 为 type | file_too_large | total_too_large | too_many。",
    },
    {
      name: 'label / labelPlacement / tip / hint / error / required',
      type: 'Field 壳',
      defaultValue: '—',
      description: '与其它输入一致。',
    },
    {
      name: 'placeholder',
      type: 'string',
      defaultValue: '—',
      description: '拖放区主文案；空则用默认提示。',
    },
    {
      name: 'surface / radius / maxWidth / disabled',
      type: '外观',
      defaultValue: "'solid' / 'sm' / true",
      description: '同 TextArea；maxWidth 默认 capped-area（约 400px）；false 随父级拉满。',
    },
  ],
  scenarios: [
    '策略包导入：accept=".zip" + 单文件 + maxFileSize。',
    '助手附图：accept="image/*" + multiple + maxFiles + maxTotalSize。',
    '表单校验失败：用 Field error 展示，与 onReject 瞬时提示互补。',
  ],
  antiPatterns: [
    '不要在页面自写 input[type=file] + 拖放逻辑；统一用 FileDrop。',
    '组件不负责上传 / 预览缩略图；业务侧接 API。',
    '不要把猫粮计费或 vision 协议塞进本原语。',
  ],
};

export default doc;
