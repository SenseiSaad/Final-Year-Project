"""Hybrid retrieval: 70% vector, 30% BM25, with keyword search alone as the fallback."""
from types import SimpleNamespace

import numpy as np

from workspace import providers, retrieval


def chunk(i, text, vector=None):
    emb = None if vector is None else np.asarray(vector, dtype=np.float32).tobytes()
    return SimpleNamespace(document_id=1, index=i, text=text, embedding=emb)


def stub_query(monkeypatch, vector):
    monkeypatch.setattr(providers, "try_embed", lambda texts, task="RETRIEVAL_DOCUMENT": [vector] if vector is not None else None)


def test_weights_follow_the_proposal():
    assert retrieval.VECTOR_WEIGHT == 0.7 and retrieval.KEYWORD_WEIGHT == 0.3


def test_keyword_search_alone_when_nothing_is_embedded(monkeypatch):
    stub_query(monkeypatch, [1, 0])
    chunks = [chunk(0, "Annual leave carries over five unused days"), chunk(1, "Warehouse safety boots required")]
    ranked = retrieval.rank_chunks(chunks, "how many leave days carry over", limit=2)
    assert [c.index for _s, c in ranked] == [0]


def test_keyword_search_alone_when_the_model_is_unreachable(monkeypatch):
    stub_query(monkeypatch, None)
    chunks = [chunk(0, "Annual leave carries over five unused days", [1, 0]), chunk(1, "Warehouse safety boots required", [0, 1])]
    ranked = retrieval.rank_chunks(chunks, "leave days carry over", limit=2)
    assert [c.index for _s, c in ranked] == [0]


def test_meaning_beats_shared_words(monkeypatch):
    # The question shares words with chunk 1, but chunk 0 means the same thing: vectors outweigh keywords 7 to 3
    stub_query(monkeypatch, [1.0, 0.0])
    chunks = [
        chunk(0, "Employees may roll forward up to five days of holiday", [1.0, 0.0]),
        chunk(1, "Unused leave days are discussed at the annual party", [0.0, 1.0]),
    ]
    ranked = retrieval.rank_chunks(chunks, "unused leave days carry over", limit=2)
    assert ranked[0][1].index == 0


def test_a_vector_of_the_wrong_size_is_ignored(monkeypatch):
    stub_query(monkeypatch, [1.0, 0.0, 0.0])
    chunks = [chunk(0, "Annual leave carries over five unused days", [1.0, 0.0]), chunk(1, "Boots", [0.0, 1.0])]
    ranked = retrieval.rank_chunks(chunks, "leave days carry over", limit=2)
    assert [c.index for _s, c in ranked] == [0]


def test_nothing_close_returns_nothing(monkeypatch):
    stub_query(monkeypatch, [1.0, 0.0])
    chunks = [chunk(0, "Warehouse boots", [0.0, 1.0])]
    assert retrieval.rank_chunks(chunks, "zebra quantum", limit=3) == []


def test_signature_marks_documents_whose_vectors_failed(monkeypatch):
    monkeypatch.setenv("DOCUTRUST_EMBED_MODEL", "bge-m3")
    assert retrieval.index_signature().endswith("embed:bge-m3")
    assert retrieval.index_signature(embedded=False).endswith("embed:keyword")
    assert "search model changed" in retrieval.signature_note(retrieval.index_signature(embedded=False))


def test_the_beta_embeds_with_gemini_and_private_mode_does_not(monkeypatch):
    sent = []

    def fake_post(url, body, headers=None, timeout=60):
        sent.append((url, body, headers))
        return {"embeddings": [{"values": [0.1, 0.2]} for _ in body["requests"]]}

    monkeypatch.setattr(providers, "_post_json", fake_post)
    monkeypatch.setenv("DOCUTRUST_EMBED_MODEL", "")
    monkeypatch.setenv("DOCUTRUST_GEMINI_API_KEY", "test-key")
    monkeypatch.setenv("DOCUTRUST_AI_MODE", "private")
    assert providers.embedding_backend() == ("", "")
    monkeypatch.setenv("DOCUTRUST_AI_MODE", "cloud")
    assert providers.embedding_model() == "gemini:gemini-embedding-001"
    vectors = providers.embed_texts(["leave policy", "travel"], "RETRIEVAL_QUERY")
    url, body, headers = sent[0]
    assert vectors == [[0.1, 0.2], [0.1, 0.2]] and url.endswith("gemini-embedding-001:batchEmbedContents")
    assert body["requests"][0]["taskType"] == "RETRIEVAL_QUERY" and headers == {"x-goog-api-key": "test-key"}
    monkeypatch.setenv("DOCUTRUST_EMBED_PROVIDER", "off")
    assert providers.embedding_model() == ""
