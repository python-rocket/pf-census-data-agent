import os

import census.settings  # noqa: F401  loads .env first, so a real key always wins

# The agent is built at import, and the OpenAI client refuses to build without a key.
# Offline tests never send a request, so any value works for them.
os.environ.setdefault("OPENAI_API_KEY", "offline-tests-do-not-call-openai")
