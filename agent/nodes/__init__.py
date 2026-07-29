"""Graph nodes: supervisor, planner, retriever, analyst, critic, synthesizer.

One node per module, each exposing a single node function plus its Pydantic input/output
models. Nodes stay thin — anything reusable belongs in `agent/tools/`. Populated from M2
onward.
"""
