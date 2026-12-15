# Export / Import — 决策

**模块：** `infra.export_import` · **版本：** `0.6.1`

**最低支持核心版本：** `0.6.1`

只记抉择。现状见 [ARCHITECTURE.md](./ARCHITECTURE.md)。理由见 [DESIGN.md](./DESIGN.md)。

---

## DEC-01：D1：stdlib zip 为唯一实现

去掉系统 `zip` 双路径，保证跨平台行为一致；目录条目由实现显式写入。

---

## DEC-02：D2：实现一律类方法，门面薄委托

公开只经 `ExportImport.*`；不导出模块级自由函数。

---

## DEC-03：D3：解压须拒绝 zip-slip

`BundleArchive.extract` 在 `extractall` 前校验每个成员路径仍落在目标目录内；绝对路径 / `..` 逃逸一律 `ValueError`。

---

## 相关文档

- [架构](./ARCHITECTURE.md)
- [API.md](../API.md)
- [术语表](../glossary.yaml)
