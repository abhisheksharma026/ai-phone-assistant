from __future__ import annotations

import os


# Keep module-level Settings() imports stable during test collection.
os.environ.setdefault("PA_GEMINI_API_KEY", "test-gemini-api-key")
os.environ.setdefault("PA_GDPR_MODE", "false")
os.environ.setdefault("PA_LLM_PROVIDER", "gemini-dev")
