#!/usr/bin/env bash
set -euo pipefail
cd /opt/workspace/shorbornoai-live

python3 -m py_compile api/orchestrator.py analytics/telemetry_graphs.py

python3 - <<'PY'
from api.orchestrator import TrustBoundaryEnforcer, redact_text, answer_grounded_query, select_realtime_model, build_gemini_system_instruction
from analytics.telemetry_graphs import deterministic_epoch_payload, build_all_seven_figures

gate = TrustBoundaryEnforcer()
assert not gate.authorize("guest", "restricted_core_state").allowed
assert not gate.authorize("admin_core", "restricted_core_state", is_mutation=True, user_confirmed=False).allowed
assert gate.authorize("admin_core", "restricted_core_state", is_mutation=True, user_confirmed=True).allowed

assert select_realtime_model("status_readout")["model"] == "eleven-realtime-v1-mini"
assert select_realtime_model("trust_audit")["model"] == "eleven-realtime-v1-max"

sys_prompt = build_gemini_system_instruction("bn-BD")
assert sys_prompt.index("PERSONA:") < sys_prompt.index("CONVERSATIONAL RULES:") < sys_prompt.index("GUARDRAILS:")

redacted = redact_text("Call +8801712345678 or ops@example.com from 10.0.0.5")
assert "[REDACTED:PHONE_BD]" in redacted and "[REDACTED:EMAIL]" in redacted and "[REDACTED:IPV4]" in redacted

snap = deterministic_epoch_payload(104)
missing = answer_grounded_query(snap, "unverified_sensor_xyz")
assert not missing["grounded"]

figs = build_all_seven_figures(snap, palette_key="colorblind_safe", bilingual=True)
assert set(figs.keys()) == {"force_directed", "topology_3d", "sankey", "heatmap", "stacked_area", "radar", "treemap"}
print("ALL_CHECKS_PASSED:", sorted(figs.keys()))
PY

systemctl is-active shorbornoai-quic.service shorbornoai-live-web.service shorbornoai-live-voice.service shorbornoai-live-api.service
curl -sf http://127.0.0.1:19080/ >/dev/null
curl -sf http://127.0.0.1:19081/ >/dev/null
curl -sf http://127.0.0.1:19082/health >/dev/null
echo "LOOPBACK_ENDPOINTS_OK"
