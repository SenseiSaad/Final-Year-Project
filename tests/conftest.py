import os

# Tests check behaviour, not the local embedding model, so vector search stays off unless a test turns it on.
os.environ["DOCUTRUST_EMBED_MODEL"] = ""
