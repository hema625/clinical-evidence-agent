"""Clinical evidence research assistant — runtime package.

Layout mirrors the runtime boundaries: `nodes/` holds one thin graph node per file,
`tools/` holds the shared I/O and LLM plumbing those nodes call, `graph.py` wires them
together, and `api.py` serves the result. Data loading lives outside this package (in
`ingestion/`) because it runs on a different cadence than the server.
"""

__version__ = "0.1.0"
