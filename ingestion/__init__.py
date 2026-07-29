"""Offline corpus pipeline: fetch guideline documents, chunk them, embed into pgvector.

Kept out of the `agent` package because it runs on a different cadence (occasionally, by
hand or by cron) than the request-serving code, and must be independently re-runnable
without touching the server. Populated in M1.
"""
