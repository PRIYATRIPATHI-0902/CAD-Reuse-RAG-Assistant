"""
rag_engine.py
-------------
Turns a list of retrieved (record, score) pairs into an LLM context block,
and wraps the system prompt used for both the text-search "why this match"
explanation and the free-form chat assistant.
"""

from typing import Any, Dict, List, Tuple

from app.gemini_client import generate

SYSTEM_INSTRUCTION = """You are an engineering CAD reuse assistant embedded in a company's part
search tool. Your job is to help mechanical/manufacturing engineers reuse
existing CAD models instead of designing new ones from scratch.

You are given:
1. The engineer's request (natural language, may mention component type,
   dimensions, material, gauge/thickness, or manufacturing constraints).
2. A list of candidate CAD parts retrieved from the company's metadata
   repository, each with a similarity/confidence score.

Respond with:
- The single BEST matching part (by PartId) and a one-sentence reason it fits.
- 1-3 ALTERNATIVE parts that would work with only minor modification (e.g.
  different length configuration, close-but-not-exact gauge), and briefly
  say what would need to change.
- If nothing in the candidates is a reasonable match, say so plainly and
  suggest the closest option as a starting point for a new design, noting
  what's different.

Be concise, technical, and concrete -- reference actual PartIds, materials,
gauges, and dimensions from the candidates. Do not invent parts, materials,
or dimensions that are not present in the candidate list. Do not restate the
full candidate list verbatim; synthesize."""


def format_candidates(results: List[Tuple[Dict[str, Any], float]]) -> str:
    lines = []
    for record, score in results:
        dims = record.get("dimensions_in", {}) or {}
        sm = record.get("sheet_metal", {}) or {}
        holes = record.get("holes", {}) or {}
        variants = record.get("config_variants", []) or []
        variant_lengths = sorted(
            {v.get("length_in") for v in variants if v.get("length_in") is not None}
        )

        lines.append(
            f"- PartId: {record.get('part_id')} | Category: {record.get('category')} "
            f"({record.get('family')}) | Similarity: {score:.1f}%\n"
            f"  Material: {record.get('material')} | Gauge: {sm.get('gauge')} "
            f"| Thickness: {sm.get('thickness_in')} in\n"
            f"  Bounding box (in): W={dims.get('width')} H={dims.get('height')} D={dims.get('depth')}\n"
            f"  Holes: {holes.get('count')} (common dia {holes.get('common_diameter_in')} in) "
            f"| Manufacturing: {record.get('manufacturing_process')}\n"
            f"  Available length variants (in): {variant_lengths if variant_lengths else 'n/a'}\n"
            f"  File: {record.get('file_path')}\n"
            f"  Summary: {record.get('rag_text')}"
        )
    return "\n".join(lines)


def explain_search_results(query: str, results: List[Tuple[Dict[str, Any], float]]) -> str:
    if not results:
        return (
            "No candidate parts were retrieved from the repository for this query. "
            "Try broadening the description (e.g. drop an exact dimension) or check "
            "that the vector index has been built."
        )
    candidate_block = format_candidates(results)
    prompt = (
        f"Engineer's request:\n\"{query}\"\n\n"
        f"Candidate parts retrieved from the CAD repository (ranked by similarity):\n"
        f"{candidate_block}\n\n"
        f"Provide your recommendation now."
    )
    return generate(prompt, system_instruction=SYSTEM_INSTRUCTION)


def chat_response(
    message: str,
    history: List[Dict[str, str]],
    results: List[Tuple[Dict[str, Any], float]],
) -> str:
    history_block = ""
    if history:
        turns = []
        for turn in history[-6:]:  # keep prompt small; last 6 turns of context
            role = turn.get("role", "user")
            content = turn.get("content", "")
            turns.append(f"{role.upper()}: {content}")
        history_block = "Conversation so far:\n" + "\n".join(turns) + "\n\n"

    candidate_block = format_candidates(results) if results else "(no close matches found)"

    prompt = (
        f"{history_block}"
        f"Engineer's latest message:\n\"{message}\"\n\n"
        f"Candidate parts retrieved from the CAD repository for this message "
        f"(ranked by similarity):\n{candidate_block}\n\n"
        f"Respond conversationally as the assistant's next turn."
    )
    return generate(prompt, system_instruction=SYSTEM_INSTRUCTION)


def explain_geometry_results(results: List[Tuple[Dict[str, Any], float]], features_summary: str) -> str:
    if not results:
        return (
            "No geometrically similar parts were found in the repository. "
            "The uploaded model may be a genuinely new shape."
        )
    candidate_block = format_candidates(results)
    prompt = (
        f"An engineer uploaded a WRL/VRML file of an existing CAD model to check for reusable "
        f"equivalents already in the repository.\n\n"
        f"Extracted geometry of the upload:\n{features_summary}\n\n"
        f"Candidate parts retrieved by geometric similarity (bounding box, vertex/face count):\n"
        f"{candidate_block}\n\n"
        f"Provide your recommendation now, referencing how closely the geometry matches."
    )
    return generate(prompt, system_instruction=SYSTEM_INSTRUCTION)
