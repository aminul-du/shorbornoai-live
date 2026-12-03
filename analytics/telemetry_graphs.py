from typing import Any, Dict
import networkx as nx
import plotly.graph_objects as go

PALETTES = {
    "semantic": {
        "public_unverified": "#f59e0b",
        "authenticated_telemetry": "#06b6d4",
        "restricted_core_state": "#f43f5e",
        "edge_default": "#8b5cf6",
        "bg": "#0b1020",
        "paper": "#0b1020",
        "text": "#f8fafc",
    },
    "colorblind_safe": {
        "public_unverified": "#e69f00",
        "authenticated_telemetry": "#56b4e9",
        "restricted_core_state": "#d55e00",
        "edge_default": "#0072b2",
        "bg": "#0b1020",
        "paper": "#0b1020",
        "text": "#f8fafc",
    },
}

BILINGUAL_TITLES = {
    "force_directed": ("Trust-Boundary & Service Dependency Graph", "ট্রাস্ট-বাউন্ডারি ও সার্ভিস নির্ভরতা গ্রাফ"),
    "topology_3d": ("3D AIS & ShorbornoAI Cluster Topology", "থ্রিডি এআইএস ও শর্বর্ণএআই ক্লাস্টার টপোলজি"),
    "sankey": ("AIS & Voice Signal Flow Through Trust Gates", "ট্রাস্ট গেটের মাধ্যমে এআইএস ও ভয়েস সিগন্যাল প্রবাহ"),
    "heatmap": ("Epoch × Boundary Risk & Latency Intensity", "ইপোক × বাউন্ডারি ঝুঁকি ও ল্যাটেন্সি তীব্রতা"),
    "stacked_area": ("Cumulative Telemetry & State Transitions", "ক্রমবর্ধমান টেলিমেট্রি ও অবস্থা পরিবর্তন"),
    "radar": ("Multi-Axis Health, Latency & Compliance", "বহু-অক্ষ স্বাস্থ্য, ল্যাটেন্সি ও কমপ্লায়েন্স"),
    "treemap": ("Compute & Telemetry Volume by Trust Zone", "ট্রাস্ট জোন অনুযায়ী কম্পিউট ও টেলিমেট্রি ভলিউম"),
}


def format_label(en_text: str, bn_text: str, bilingual: bool) -> str:
    return f"{en_text} | {bn_text}" if bilingual else en_text


def deterministic_epoch_payload(epoch_id: int = 104) -> Dict[str, Any]:
    """Deterministic multi-epoch telemetry fixture with zero placeholders."""
    base = (epoch_id % 17) * 0.015
    nodes = [
        {"id": "ais_ingest", "label_en": "AIS Stream Ingest", "label_bn": "এআইএস ডেটা ইনজেস্ট", "boundary": "public_unverified", "compute_mb": 140 + epoch_id % 25, "x": -2.2, "y": 1.4, "z": 0.6},
        {"id": "voice_edge", "label_en": "Eleven Realtime Edge", "label_bn": "ইলেভেন রিয়েলটাইম এজ", "boundary": "public_unverified", "compute_mb": 210 + epoch_id % 30, "x": -1.8, "y": -1.2, "z": 0.4},
        {"id": "trust_gate", "label_en": "Trust-Boundary Gate", "label_bn": "ট্রাস্ট-বাউন্ডারি গেট", "boundary": "authenticated_telemetry", "compute_mb": 185 + epoch_id % 20, "x": 0.0, "y": 0.1, "z": 1.2},
        {"id": "gemini_live", "label_en": "Gemini Live Orchestrator", "label_bn": "জেমিনি লাইভ অর্কেস্ট্রেটর", "boundary": "authenticated_telemetry", "compute_mb": 320 + epoch_id % 40, "x": 1.4, "y": 1.1, "z": 1.8},
        {"id": "core_state", "label_en": "Restricted Core State", "label_bn": "সংরক্ষিত কোর অবস্থা", "boundary": "restricted_core_state", "compute_mb": 260 + epoch_id % 15, "x": 2.5, "y": -0.6, "z": 2.4},
    ]
    edges = [
        {"source": "ais_ingest", "target": "trust_gate", "flow": round(42.0 + base * 100, 1), "risk": round(0.28 + base, 3)},
        {"source": "voice_edge", "target": "trust_gate", "flow": round(31.5 + base * 80, 1), "risk": round(0.19 + base * 0.7, 3)},
        {"source": "trust_gate", "target": "gemini_live", "flow": round(54.0 + base * 90, 1), "risk": round(0.12 + base * 0.5, 3)},
        {"source": "gemini_live", "target": "core_state", "flow": round(18.5 + base * 40, 1), "risk": round(0.08 + base * 0.4, 3)},
    ]
    epochs = [f"E-{epoch_id - 3 + i}" for i in range(4)]
    subsystems = ["AIS Ingest", "Voice Mini", "Voice Max", "Gemini Live", "Core Guard"]
    heatmap_z = [
        [round(0.18 + ((i + j + epoch_id) % 6) * 0.11, 2) for j in range(len(subsystems))]
        for i in range(len(epochs))
    ]
    return {
        "epoch_id": f"E-{epoch_id}",
        "nodes": nodes,
        "edges": edges,
        "epochs": epochs,
        "subsystems": subsystems,
        "heatmap_z": heatmap_z,
        "metrics": {
            "voice_mini_start_s": 0.62,
            "voice_max_start_s": 0.57,
            "blocked_boundary_attempts": (epoch_id % 4),
            "redacted_entities_count": 3 + (epoch_id % 5),
        },
    }


def build_all_seven_figures(
    payload: Dict[str, Any],
    palette_key: str = "semantic",
    bilingual: bool = True,
) -> Dict[str, go.Figure]:
    pal = PALETTES.get(palette_key, PALETTES["semantic"])
    g = nx.DiGraph()
    for n in payload["nodes"]:
        g.add_node(n["id"], **n)
    for e in payload["edges"]:
        g.add_edge(e["source"], e["target"], **e)

    pos = nx.spring_layout(g, seed=42)
    figs: Dict[str, go.Figure] = {}

    edge_x, edge_y = [], []
    for u, v in g.edges():
        x0, y0 = pos[u]
        x1, y1 = pos[v]
        edge_x.extend([x0, x1, None])
        edge_y.extend([y0, y1, None])

    f_force = go.Figure()
    f_force.add_trace(go.Scatter(
        x=edge_x, y=edge_y, mode="lines",
        line=dict(color=pal["edge_default"], width=2),
        name=format_label("Risk / Dependency Link", "ঝুঁকি / নির্ভরতা সংযোগ", bilingual),
    ))
    for b_key, b_en, b_bn in [
        ("public_unverified", "Public / Unverified", "পাবলিক / অযাচাইকৃত"),
        ("authenticated_telemetry", "Authenticated Telemetry", "প্রমাণিত টেলিমেট্রি"),
        ("restricted_core_state", "Restricted Core State", "সংরক্ষিত কোর অবস্থা"),
    ]:
        bnodes = [n for n in payload["nodes"] if n["boundary"] == b_key]
        f_force.add_trace(go.Scatter(
            x=[pos[n["id"]][0] for n in bnodes],
            y=[pos[n["id"]][1] for n in bnodes],
            mode="markers+text",
            text=[format_label(n["label_en"], n["label_bn"], bilingual) for n in bnodes],
            textposition="top center",
            marker=dict(size=22, color=pal[b_key], line=dict(width=1.5, color="#ffffff")),
            name=format_label(b_en, b_bn, bilingual),
        ))
    f_force.update_layout(title=format_label(*BILINGUAL_TITLES["force_directed"], bilingual), paper_bgcolor=pal["paper"], plot_bgcolor=pal["bg"], font=dict(color=pal["text"]))
    figs["force_directed"] = f_force

    f_3d = go.Figure()
    for n in payload["nodes"]:
        f_3d.add_trace(go.Scatter3d(
            x=[n["x"]], y=[n["y"]], z=[n["z"]],
            mode="markers+text",
            text=[format_label(n["label_en"], n["label_bn"], bilingual)],
            marker=dict(size=10, color=pal[n["boundary"]]),
            name=format_label(n["label_en"], n["label_bn"], bilingual),
        ))
    f_3d.update_layout(title=format_label(*BILINGUAL_TITLES["topology_3d"], bilingual), paper_bgcolor=pal["paper"], font=dict(color=pal["text"]))
    figs["topology_3d"] = f_3d

    node_ids = [n["id"] for n in payload["nodes"]]
    idx_map = {nid: i for i, nid in enumerate(node_ids)}
    f_sankey = go.Figure(go.Sankey(
        node=dict(
            label=[format_label(n["label_en"], n["label_bn"], bilingual) for n in payload["nodes"]],
            color=[pal[n["boundary"]] for n in payload["nodes"]],
            pad=16,
            thickness=18,
        ),
        link=dict(
            source=[idx_map[e["source"]] for e in payload["edges"]],
            target=[idx_map[e["target"]] for e in payload["edges"]],
            value=[e["flow"] for e in payload["edges"]],
        ),
    ))
    f_sankey.update_layout(title=format_label(*BILINGUAL_TITLES["sankey"], bilingual), paper_bgcolor=pal["paper"], font=dict(color=pal["text"]))
    figs["sankey"] = f_sankey

    f_heat = go.Figure(go.Heatmap(
        z=payload["heatmap_z"],
        x=payload["subsystems"],
        y=payload["epochs"],
        colorscale="Viridis" if palette_key == "colorblind_safe" else "Magma",
        colorbar=dict(title=format_label("Risk Score", "ঝুঁকি স্কোর", bilingual)),
    ))
    f_heat.update_layout(title=format_label(*BILINGUAL_TITLES["heatmap"], bilingual), paper_bgcolor=pal["paper"], plot_bgcolor=pal["bg"], font=dict(color=pal["text"]))
    figs["heatmap"] = f_heat

    f_area = go.Figure()
    for idx, sub in enumerate(payload["subsystems"]):
        vals = [row[idx] * 100 for row in payload["heatmap_z"]]
        f_area.add_trace(go.Scatter(
            x=payload["epochs"], y=vals, mode="lines", stackgroup="one",
            name=sub,
        ))
    f_area.update_layout(title=format_label(*BILINGUAL_TITLES["stacked_area"], bilingual), paper_bgcolor=pal["paper"], plot_bgcolor=pal["bg"], font=dict(color=pal["text"]))
    figs["stacked_area"] = f_area

    axes = [
        format_label("Latency SLA", "ল্যাটেন্সি এসএলএ", bilingual),
        format_label("Boundary Guard", "বাউন্ডারি গার্ড", bilingual),
        format_label("PII Redaction", "পিআইআই রিডাকশন", bilingual),
        format_label("Grounding", "গ্রাউন্ডিং", bilingual),
        format_label("Barge-In Sync", "বার্জ-ইন সিঙ্ক", bilingual),
    ]
    f_radar = go.Figure()
    f_radar.add_trace(go.Scatterpolar(
        r=[94, 99, 98, 100, 95],
        theta=axes,
        fill="toself",
        name=format_label("Eleven Realtime v1 Max", "ইলেভেন রিয়েলটাইম v1 ম্যাক্স", bilingual),
        line=dict(color=pal["authenticated_telemetry"]),
    ))
    f_radar.add_trace(go.Scatterpolar(
        r=[97, 92, 96, 98, 97],
        theta=axes,
        fill="toself",
        name=format_label("Eleven Realtime v1 Mini", "ইলেভেন রিয়েলটাইম v1 মিনি", bilingual),
        line=dict(color=pal["public_unverified"]),
    ))
    f_radar.update_layout(title=format_label(*BILINGUAL_TITLES["radar"], bilingual), paper_bgcolor=pal["paper"], font=dict(color=pal["text"]))
    figs["radar"] = f_radar

    f_tree = go.Figure(go.Treemap(
        labels=[format_label(n["label_en"], n["label_bn"], bilingual) for n in payload["nodes"]],
        parents=["" for _ in payload["nodes"]],
        values=[n["compute_mb"] for n in payload["nodes"]],
        marker=dict(colors=[pal[n["boundary"]] for n in payload["nodes"]]),
    ))
    f_tree.update_layout(title=format_label(*BILINGUAL_TITLES["treemap"], bilingual), paper_bgcolor=pal["paper"], font=dict(color=pal["text"]))
    figs["treemap"] = f_tree

    return figs
