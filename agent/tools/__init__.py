"""Shared plumbing the nodes call: LLM client, PubMed client, vector store, sandbox.

`llm.py` in particular is the single seam through which every model call passes, which
is what makes the whole suite runnable with no network and no API key. Populated from M1
onward.
"""
