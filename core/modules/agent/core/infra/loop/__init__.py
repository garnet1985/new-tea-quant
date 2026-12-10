"""nav ↔ intent ↔ execution chain 同构循环。见 docs/CONCEPTS.md、DEC-13/14。"""

from core.modules.agent.core.infra.loop.guards import (
    patch_after_transition,
    validate_transition,
)
from core.modules.agent.core.infra.loop.step import ChainStep, NavStep, Step
from core.modules.agent.core.infra.loop.types import (
    CALL_STACK_MAX,
    DEFAULT_REPEAT_MAX,
    HANDOFF_HOPS_MAX,
    DecidePolicy,
    StepContext,
    StepKind,
    StepResult,
    StepStatus,
)
from core.modules.agent.core.infra.loop.trace import (
    TraceFrame,
    TraceLog,
    begin_trace,
    get_trace,
    record_step,
    record_step_obj,
    run_traced,
    snapshot_trace,
)
from core.modules.agent.core.infra.loop.invoke import (
    catalog_tool_names,
    invoke_allowed,
    invoke_many,
)
from core.modules.agent.core.infra.loop.runner import run_turn, run_until_output
from core.modules.agent.core.infra.loop.visits import (
    can_visit,
    chain_visit_key,
    check_and_record,
    fingerprint,
    nav_visit_key,
    record_visit,
    tool_visit_key,
    visit_count,
)

__all__ = [
    "Step",
    "NavStep",
    "ChainStep",
    "StepContext",
    "StepResult",
    "StepKind",
    "StepStatus",
    "DecidePolicy",
    "CALL_STACK_MAX",
    "HANDOFF_HOPS_MAX",
    "DEFAULT_REPEAT_MAX",
    "validate_transition",
    "patch_after_transition",
    "fingerprint",
    "nav_visit_key",
    "chain_visit_key",
    "tool_visit_key",
    "visit_count",
    "can_visit",
    "record_visit",
    "check_and_record",
    "TraceFrame",
    "TraceLog",
    "begin_trace",
    "get_trace",
    "record_step",
    "record_step_obj",
    "run_traced",
    "snapshot_trace",
    "invoke_allowed",
    "invoke_many",
    "catalog_tool_names",
    "run_until_output",
    "run_turn",
]
