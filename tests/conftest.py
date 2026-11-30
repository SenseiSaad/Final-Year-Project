import os

# Tests check behaviour, not the local embedding model, so vector search stays off unless a test turns it on.
os.environ["DOCUTRUST_EMBED_MODEL"] = ""

# Tests describe the private mode unless one turns the beta mode on itself (a developer's .env may select cloud).
os.environ["DOCUTRUST_AI_MODE"] = "private"
