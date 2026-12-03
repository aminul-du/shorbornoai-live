import re
import time
from dataclasses import dataclass, field
from typing import Any, Dict

TRUST_RANK = {
    "public_unverified": 1,
    "authenticated_telemetry": 2,
    "restricted_core_state": 3,
}

ROLE_MAX_RANK = {
    "guest": 1,
    "operator": 2,
    "admin_core": 3,
}

REDACTION_RULES = [
    ("EMAIL", re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")),
    ("PHONE_BD", re.compile(r"(?:\+?880|0)1[3-9]\d{8}\b")),
    ("TOKEN", re.compile(r"\b(?:sk-|lk_|Bearer\s+)[A-Za-z0-9._-]{8,}\b", re.IGNORECASE)),
    ("IPV4", re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}\b")),
]


def redact_text(text: str) -> str:
    redacted = text
    for tag, pattern in REDACTION_RULES:
        redacted = pattern.sub(f"[REDACTED:{tag}]", redacted)
    return redacted


def build_gemini_system_instruction(locale: str = "en") -> str:
    """Strictly ordered: Persona -> Conversational Rules -> Guardrails."""
    persona = (
        "PERSONA: You are the ShorbornoAI-Live multimodal telemetry and trust-boundary assistant "
        "operating on MCORE-FDR-AIS-001. You speak concisely in English and Bengali (bn-BD)."
    )
    conversational_rules = (
        "CONVERSATIONAL RULES: Keep spoken replies short and natural for voice turn-taking. "
        "Support immediate barge-in and noisy-audio clarification. Issue one focused tool call at a time "
        "and reference the active epoch, trust boundary filter, and selected node from visual context."
    )
    guardrails = (
        "GUARDRAILS: Ground every AIS and system-state claim strictly in verified epoch telemetry. "
        "Never fabricate missing metrics; state clearly when a metric is unavailable. "
        "Never cross trust boundaries above the caller's authorized tier, and always request explicit "
        "user confirmation before any restricted state mutation."
    )
    lang_note = (
        "ACTIVE LOCALE: Respond primarily in natural Bengali (bn-BD) with key technical terms clear."
        if locale == "bn-BD"
        else "ACTIVE LOCALE: Respond in clear English, including brief Bengali labels when bilingual mode is active."
    )
    return "\n\n".join([persona, conversational_rules, guardrails, lang_note])


def select_realtime_model(intent: str, step_count: int = 1, requires_mutation: bool = False) -> Dict[str, Any]:
    complex_intents = {"trust_audit", "multi_step_diagnostic", "lateral_risk_analysis", "state_mutation"}
    if requires_mutation or step_count > 1 or intent in complex_intents:
        return {
            "model": "eleven-realtime-v1-max",
            "target_start_latency_s": 0.57,
            "reason": "multi_step_or_restricted_boundary",
        }
    return {
        "model": "eleven-realtime-v1-mini",
        "target_start_latency_s": 0.62,
        "reason": "low_latency_conversational_or_lookup",
    }


@dataclass
class TrustGateResult:
    allowed: bool
    reason: str
    required_boundary: str
    caller_boundary: str
    requires_confirmation: bool = False
    timestamp: float = field(default_factory=time.time)


class TrustBoundaryEnforcer:
    def authorize(
        self,
        role: str,
        required_boundary: str,
        is_mutation: bool = False,
        user_confirmed: bool = False,
    ) -> TrustGateResult:
        caller_rank = ROLE_MAX_RANK.get(role, 1)
        req_rank = TRUST_RANK.get(required_boundary, 3)
        caller_label = {1: "public_unverified", 2: "authenticated_telemetry", 3: "restricted_core_state"}[caller_rank]

        if caller_rank < req_rank:
            return TrustGateResult(
                allowed=False,
                reason=f"blocked_boundary_crossing: role '{role}' ({caller_label}) cannot access '{required_boundary}'",
                required_boundary=required_boundary,
                caller_boundary=caller_label,
            )

        if is_mutation and not user_confirmed:
            return TrustGateResult(
                allowed=False,
                reason="confirmation_required: high-impact state mutation requires explicit user confirmation",
                required_boundary=required_boundary,
                caller_boundary=caller_label,
                requires_confirmation=True,
            )

        return TrustGateResult(
            allowed=True,
            reason="authorized",
            required_boundary=required_boundary,
            caller_boundary=caller_label,
        )


def answer_grounded_query(
    epoch_snapshot: Dict[str, Any],
    metric_key: str,
    locale: str = "en",
) -> Dict[str, Any]:
    """Never fabricates missing telemetry metrics."""
    metrics = epoch_snapshot.get("metrics", {})
    if metric_key not in metrics or metrics[metric_key] is None:
        msg_en = f"Metric '{metric_key}' is not present in epoch {epoch_snapshot.get('epoch_id', 'unknown')}; no value fabricated."
        msg_bn = f"ইপোক '{epoch_snapshot.get('epoch_id', 'unknown')}'-এ '{metric_key}' মেট্রিক অনুপস্থিত; কোনো মান অনুমান করা হয়নি।"
        return {
            "grounded": False,
            "metric": metric_key,
            "value": None,
            "message": msg_bn if locale == "bn-BD" else msg_en,
            "message_bilingual": f"{msg_en} / {msg_bn}",
        }

    val = metrics[metric_key]
    ep = epoch_snapshot.get("epoch_id")
    msg_en = f"In epoch {ep}, {metric_key} is {val}."
    msg_bn = f"ইপোক {ep}-এ {metric_key} এর মান {val}।"
    return {
        "grounded": True,
        "metric": metric_key,
        "value": val,
        "message": msg_bn if locale == "bn-BD" else msg_en,
        "message_bilingual": f"{msg_en} / {msg_bn}",
    }
