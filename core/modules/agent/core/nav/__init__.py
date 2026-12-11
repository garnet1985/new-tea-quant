"""选路层（与 intents 同层）：root 粗分流 + 各 intent 二级 nav。

- root：``router`` / ``classifier`` / …
- 二级：``redline`` / ``search`` / … → 只返回 chain id
执行体在 ``intents/<intent>/chains``；文案在 ``intents/<intent>/prompts/``。
"""
