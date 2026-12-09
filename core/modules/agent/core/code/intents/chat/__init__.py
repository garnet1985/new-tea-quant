"""intent=chat：陪聊或导回 NTQ。"""

from core.modules.agent.core.code.intents.chat.run import run
from core.modules.agent.core.code.nav.chat import has_clear_chat_topic, is_continuing_chat

__all__ = ["run", "has_clear_chat_topic", "is_continuing_chat"]
