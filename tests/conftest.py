import os

# Offline tests must never export telemetry, even if a developer's shell
# has Langfuse credentials. Set before any Langfuse client is created.
os.environ["LANGFUSE_TRACING_ENABLED"] = "false"
