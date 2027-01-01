# NtqExternal（`modules.ntq_external`）

**模块：** `modules.ntq_external` · **版本：** `0.6.3`

**最低兼容核心版本：** `0.6.3`

## 简介

NTQ 本地和官网之间的唯一对接点。拿官网页面地址、查会员资料、走官网的 AI 通道、提交应用内反馈。凡是要和远端服务器交互的会员能力，都从这里走。默认官网续传在 `userspace/extension/data_source/`，不放在本模块。

## 适用场景

- 其他模块要展示免责声明、注册入口等官网页面链接
- 需要读用户的会员档位、猫粮余额等资料
- Agent 调 AI 时走官网会员通道（模型密钥留在官网，本机只有通用凭证）
- 用户在应用内提交评分或意见反馈
- 会员凭证给官网续传用；续传登记和 handler 在 userspace，不在本模块

## 模块依赖

- `infra.membership`：读取会员通用凭证
- `infra.project_context`：路径与配置
- `infra.trace`：登记官网接收端

## 设计初衷

- **要解决的问题：** 所有对外交互集中一处，URL 不分散拼、凭证不回传明文、断网和未登录分开处理。商用时可以整模块拿掉。
- **明确不做：** 不保存模型密钥、不做登录注册（跳转官网）、不做支付；不承载 data_source mapping 和 handler。那些在 `userspace/extension/data_source/` 或 custom 模块的 `core/data_source/`。

## 调用时注意

- 没配置会员凭证时，查资料或走官网 AI 通道会回到访客态，原因是缺少凭证或被拒绝。界面要提示去登录，不要当成接口故障。
- 断网或官网不可达时不抛异常，也会回到访客态，原因是不可达。和未登录要分开提示。
- 返回值里没有凭证。日志里也不要打印请求头。
- 反馈提交失败只返回 `False`，不会抛错。
- 本机回环地址会改成 `127.0.0.1`。开发时写 `localhost` 也会被改写，用来避免 IPv6 走到 502。

## 相关文档

- [公开 API](./API.md)
- [术语表](./glossary.yaml)
- [架构](./docs/ARCHITECTURE.md)
- [默认官网续传](../../../userspace/extension/data_source/README.md)
