"""intent=chat：陪聊或导回 NTQ。"""

from core.modules.agent.core.intents.chat.run import run
from core.modules.agent.core.nav.chat import has_clear_chat_topic, is_continuing_chat

__all__ = ["run", "has_clear_chat_topic", "is_continuing_chat"]
