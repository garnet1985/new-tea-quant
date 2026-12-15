# Membership — 设计

**模块：** `infra.membership` · **版本：** `0.6.1`

**最低支持核心版本：** `0.6.1`

现状见 [ARCHITECTURE.md](./ARCHITECTURE.md)。取舍见 [DECISIONS.md](./DECISIONS.md)。

---

## 只存凭证

官网登录用的通用凭证放在本机文件里。设置页写入，其它会员能力只读。在线验真、续期、资料都不在这一层：那些请求要带官网协议和计费，删掉官网模块之后，本机仍要能保存和清掉这份文件。见 [DEC-02](./DECISIONS.md)。

格式在本地用正则检查。写盘时把权限收成仅所有者可读。这样坏字符串不会落成「已配置」，密钥文件也不会变成任意用户可读。

## 明文不出 HTTP

`status` 只返回 configured、invalid 和相对路径。设置页和其它 HTTP 面只用这三个结果。`read()` 返回明文，只给本机进程里的官网通道和命令行内部使用。凭证等同登录密钥，响应体和日志里出现一次就会被转发走。见 [DEC-01](./DECISIONS.md)。

---

## 相关文档

- [架构](./ARCHITECTURE.md)
- [决策](./DECISIONS.md)
