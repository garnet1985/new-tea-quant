"""Agent implementer — 懒加载 ``modules.agent``。"""

from __future__ import annotations

from typing import Any, Dict, Optional, Tuple


def _status_for_agent_error(exc: Exception) -> int:
    msg = str(exc)
    if "用完" in msg or "额度" in msg or "猫粮" in msg:
        return 429
    if "凭证" in msg:
        return 401
    if any(
        token in msg
        for token in ("空", "未找到", "没有可用", "未配置", "已禁用", "过长", "上限")
    ):
        return 400
    return 502


class AgentImplementer:
    def __init__(self) -> None:
        self._Agent = None
        self._AgentError = None

    def lazy_load(self) -> "AgentImplementer":
        if self._Agent is None:
            from core.modules.agent import Agent
            from core.modules.agent.contracts import AgentError

            self._Agent = Agent
            self._AgentError = AgentError
        return self

    def ntq_quota(self) -> Dict[str, Any]:
        """会员猫粮余额快照（产品 NTQ dock 用）。无官网层时 available=False。"""
        unavailable = {
            "available": False,
            "balance": None,
            "token_balance": None,
            "currency": "猫粮",
        }
        try:
            from userspace.modules.ntq_external.gate import is_enabled as ntq_enabled
            from userspace.modules.ntq_external.ai.member_channel import fetch_member_quota
        except ImportError:
            return unavailable
        if not ntq_enabled():
            return unavailable
        snap = fetch_member_quota()
        if not snap:
            return unavailable
        return {"available": True, **snap}

    def run(
        self,
        content: str,
        session_id: Optional[str] = None,
        provider_id: Optional[str] = None,
    ) -> Tuple[Optional[Dict[str, Any]], Optional[str], int]:
        """同步跑完一轮（CLI / 测试）。UI 请用 ``start_run`` + ``run_progress``。"""
        assert self._Agent is not None
        assert self._AgentError is not None
        text = str(content or "").strip()
        if not text:
            return None, "消息不能为空", 400
        sid = str(session_id or "").strip() or None
        pid = str(provider_id or "").strip() or None
        try:
            outcome = self._Agent.run(text, session_id=sid, provider_id=pid)
        except self._AgentError as exc:
            return None, str(exc), _status_for_agent_error(exc)
        except Exception as exc:
            return None, str(exc) or "Agent 执行失败", 502
        return self._run_payload(outcome, sid), None, 200

    def start_run(
        self,
        content: str,
        session_id: Optional[str] = None,
        provider_id: Optional[str] = None,
    ) -> Tuple[Optional[Dict[str, Any]], Optional[str], int]:
        """异步开一轮；立刻返回 turnId，前端短轮询 progress。"""
        assert self._Agent is not None
        assert self._AgentError is not None
        text = str(content or "").strip()
        if not text:
            return None, "消息不能为空", 400
        sid = str(session_id or "").strip() or None
        pid = str(provider_id or "").strip() or None
        try:
            payload = self._Agent.start_run(text, session_id=sid, provider_id=pid)
        except self._AgentError as exc:
            return None, str(exc), _status_for_agent_error(exc)
        except ValueError as exc:
            return None, str(exc), 400
        except RuntimeError as exc:
            return None, str(exc), 409
        except Exception as exc:
            return None, str(exc) or "Agent 启动失败", 502
        return payload if isinstance(payload, dict) else {}, None, 200

    def run_progress(
        self, turn_id: str
    ) -> Tuple[Optional[Dict[str, Any]], Optional[str], int]:
        assert self._Agent is not None
        assert self._AgentError is not None
        tid = str(turn_id or "").strip()
        if not tid:
            return None, "缺少 turnId", 400
        try:
            payload = self._Agent.get_run_progress(tid)
        except self._AgentError as exc:
            return None, str(exc), _status_for_agent_error(exc)
        except Exception as exc:
            return None, str(exc) or "读取进度失败", 502
        if not payload:
            return None, "回合不存在或已过期", 404
        return payload, None, 200

    @staticmethod
    def _run_payload(outcome: Any, session_id: Optional[str]) -> Dict[str, Any]:
        sid = str(session_id or "").strip() or "default"
        if isinstance(outcome, dict):
            reply = str(outcome.get("reply") or "")
            mode = str(outcome.get("mode") or ("work" if outcome.get("handoff") else "ask"))
            try:
                spent = round(max(0.0, float(outcome.get("catfood_spent") or 0)), 2)
            except (TypeError, ValueError):
                spent = 0.0
            balance = outcome.get("balance")
            try:
                balance_out = None if balance is None else round(max(0.0, float(balance)), 2)
            except (TypeError, ValueError):
                balance_out = None
        else:
            reply = str(outcome or "")
            mode = "ask"
            spent = 0.0
            balance_out = None
        payload = {
            "reply": reply,
            "sessionId": sid,
            "mode": mode,
            "catfoodSpent": spent,
            "balance": balance_out,
        }
        if isinstance(outcome, dict) and isinstance(outcome.get("debug"), dict):
            payload["debug"] = outcome["debug"]
        if isinstance(outcome, dict) and outcome.get("llm_trace") is not None:
            payload["llmTrace"] = outcome.get("llm_trace")
        frames = outcome.get("pending_frames") if isinstance(outcome, dict) else None
        if isinstance(frames, dict):
            payload["pendingFrames"] = frames
        return payload

    def clear_session(
        self,
        session_id: Optional[str] = None,
    ) -> Tuple[Optional[Dict[str, Any]], Optional[str], int]:
        assert self._Agent is not None
        assert self._AgentError is not None
        sid = str(session_id or "").strip() or None
        try:
            self._Agent.clear_session(sid)
        except self._AgentError as exc:
            return None, str(exc), _status_for_agent_error(exc)
        return {"cleared": True, "sessionId": sid or "default"}, None, 200

    def focus_pending(
        self,
        task_id: str,
        session_id: Optional[str] = None,
    ) -> Tuple[Optional[Dict[str, Any]], Optional[str], int]:
        assert self._Agent is not None
        assert self._AgentError is not None
        sid = str(session_id or "").strip() or None
        try:
            outcome = self._Agent.focus_pending(task_id, session_id=sid)
        except self._AgentError as exc:
            return None, str(exc), _status_for_agent_error(exc)
        except Exception as exc:
            return None, str(exc) or "放回任务失败", 502
        frames = outcome.get("pending_frames") if isinstance(outcome, dict) else None
        return {
            "sessionId": str((outcome or {}).get("session_id") or sid or "default"),
            "focused": str((outcome or {}).get("focused") or ""),
            "pendingFrames": frames if isinstance(frames, dict) else {"top": None, "shelf": []},
        }, None, 200

    def session_history(
        self,
        session_id: Optional[str] = None,
        *,
        limit: int = 20,
    ) -> Tuple[Optional[Dict[str, Any]], Optional[str], int]:
        assert self._Agent is not None
        assert self._AgentError is not None
        sid = str(session_id or "").strip() or None
        try:
            outcome = self._Agent.session_history(sid, limit=limit)
        except self._AgentError as exc:
            return None, str(exc), _status_for_agent_error(exc)
        except Exception as exc:
            return None, str(exc) or "读取会话失败", 502
        messages = outcome.get("messages") if isinstance(outcome, dict) else []
        if not isinstance(messages, list):
            messages = []
        frames = (outcome or {}).get("pending_frames") if isinstance(outcome, dict) else None
        return {
            "sessionId": str((outcome or {}).get("session_id") or sid or "default"),
            "pendingFrames": frames if isinstance(frames, dict) else {"top": None, "shelf": []},
            "messages": [
                {
                    "role": str(item.get("role") or ""),
                    "content": str(item.get("content") or ""),
                }
                for item in messages
                if isinstance(item, dict) and item.get("content")
            ],
        }, None, 200

    def get_settings(self) -> Tuple[Optional[Dict[str, Any]], Optional[str], int]:
        assert self._Agent is not None
        assert self._AgentError is not None
        try:
            raw = self._Agent.get_settings()
        except self._AgentError as exc:
            return None, str(exc), _status_for_agent_error(exc)
        except Exception as exc:
            return None, str(exc) or "读取 Agent 设置失败", 502
        return self._settings_payload(raw), None, 200

    def update_settings(
        self, payload: Dict[str, Any]
    ) -> Tuple[Optional[Dict[str, Any]], Optional[str], int]:
        assert self._Agent is not None
        assert self._AgentError is not None
        kwargs: Dict[str, Any] = {}
        if "defaultProviderId" in payload or "default_provider_id" in payload:
            kwargs["default_provider_id"] = str(
                payload.get("defaultProviderId", payload.get("default_provider_id"))
                or ""
            ).strip()
        if "contextPrompt" in payload or "context_prompt" in payload:
            kwargs["context_prompt"] = str(
                payload.get("contextPrompt", payload.get("context_prompt")) or ""
            )
        if "preferences" in payload:
            rules = payload.get("preferences")
            if rules is None:
                kwargs["preferences"] = []
            elif isinstance(rules, list):
                kwargs["preferences"] = [str(item or "") for item in rules]
            else:
                return None, "preferences 须为字符串数组", 400
        if not kwargs:
            return None, "没有可更新的字段", 400
        try:
            raw = self._Agent.update_settings(**kwargs)
        except ValueError as exc:
            return None, str(exc), 400
        except self._AgentError as exc:
            return None, str(exc), _status_for_agent_error(exc)
        except Exception as exc:
            return None, str(exc) or "保存 Agent 设置失败", 502
        return self._settings_payload(raw), None, 200

    @staticmethod
    def _settings_payload(raw: Any) -> Dict[str, Any]:
        data = raw if isinstance(raw, dict) else {}
        prefs = data.get("preferences")
        if not isinstance(prefs, list):
            prefs = []
        return {
            "defaultProviderId": str(data.get("default_provider_id") or "ntq"),
            "contextPrompt": str(data.get("context_prompt") or ""),
            "contextPromptLane": str(data.get("context_prompt_lane") or "context"),
            "contextPromptMaxChars": int(data.get("context_prompt_max_chars") or 2000),
            "preferences": [str(item) for item in prefs if str(item or "").strip()],
            "preferenceMaxRules": int(data.get("preference_max_rules") or 40),
            "preferenceMaxChars": int(data.get("preference_max_chars") or 200),
        }


impl = AgentImplementer()
