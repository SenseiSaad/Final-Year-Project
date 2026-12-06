"""Which model handles which job: documents stay local, typed text may use a cloud model only when everything allows it."""

from types import SimpleNamespace

import pytest

from workspace import providers, router


@pytest.fixture(autouse=True)
def no_cloud_budget(monkeypatch):
    """These tests use stand-in actors with no database rows; the daily budget has its own test."""
    from workspace import abuse

    monkeypatch.setattr(abuse, "cloud_budget", lambda actor: None)


def test_an_exhausted_cloud_budget_stops_the_send(catalog, monkeypatch):
    from workspace import abuse

    def spent(actor):
        raise abuse.Blocked("You have used your 30 AI answers for today.", 3600, "budget")

    monkeypatch.setattr(abuse, "cloud_budget", spent)
    monkeypatch.setattr(router, "append_audit", lambda *a: pytest.fail("nothing may be sent or audited"))
    actor = SimpleNamespace(persona=SimpleNamespace(workspace=workspace()))
    with pytest.raises(providers.ProviderUnavailable, match="30 AI answers"):
        router.run(actor, "form_draft", "system", "write a letter about my leave")


def entry(pid, kind, available=True, label=None):
    return {"id": pid, "label": label or pid.title(), "kind": kind, "external": kind == "cloud", "status": "ready" if available else "unreachable",
            "available": available, "note": "", "models": [f"{pid}-model"], "default_model": f"{pid}-model"}


@pytest.fixture
def catalog(monkeypatch):
    state = {"local": entry("local", "local"), "gemini": entry("gemini", "cloud", label="Gemini"), "hosted": entry("hosted", "cloud", available=False)}
    monkeypatch.setattr(providers, "provider_catalog", lambda: {"providers": list(state.values()), "selected": {"provider": "local", "model": "local-model"}})
    router._latency.clear()
    return state


def workspace(**kw):
    base = dict(allow_cloud=True, cloud_tasks=["form_draft"], ai_priority="balanced")
    return SimpleNamespace(**{**base, **kw})


def test_documents_always_run_locally(catalog):
    d = router.decide(workspace(), "doc_qa", "what is the leave policy?")
    assert (d.provider, d.cloud) == ("local", False)


def test_documents_refuse_a_cloud_choice_whatever_the_settings(catalog):
    with pytest.raises(router.CloudBlocked):
        router.decide(workspace(cloud_tasks=["doc_qa", "form_draft"]), "doc_qa", "", requested="gemini")


def test_documents_do_not_fall_back_to_cloud_when_local_is_down(catalog):
    catalog["local"] = entry("local", "local", available=False)
    assert router.decide(workspace(), "doc_qa", "question").provider == "local"


def test_plain_typed_text_goes_to_the_cloud_when_allowed(catalog):
    d = router.decide(workspace(), "form_draft", "write a letter asking for Friday off")
    assert (d.provider, d.cloud) == ("gemini", True)


@pytest.mark.parametrize("text, kind", [
    ("send it to ali@example.com", "an email address"),
    ("call me on +92 300 1234567", "a phone or ID number"),
    ("about my salary review", "confidential subject matter"),
    ("my password is hunter2!", "a password or secret"),
])
def test_sensitive_text_stays_local(catalog, text, kind):
    d = router.decide(workspace(), "form_draft", text)
    assert d.provider == "local" and not d.cloud and kind in d.reason


@pytest.mark.parametrize("ws", [
    workspace(allow_cloud=False),
    workspace(cloud_tasks=[]),
    workspace(ai_priority="privacy"),
])
def test_each_switch_keeps_typed_text_local(catalog, ws):
    assert not router.decide(ws, "form_draft", "write a letter asking for Friday off").cloud


def test_no_person_means_no_cloud_send(catalog):
    assert not router.decide(None, "form_draft", "write a letter").cloud


def test_unreachable_local_model_uses_the_cloud_for_plain_text(catalog):
    catalog["local"] = entry("local", "local", available=False)
    d = router.decide(workspace(ai_priority="privacy"), "form_draft", "write a letter")
    assert d.provider == "local"  # privacy first still wins
    d = router.decide(workspace(), "form_draft", "write a letter")
    assert d.provider == "gemini" and "not reachable" in d.reason


def test_speed_first_uses_measured_latency(catalog):
    ws = workspace(ai_priority="speed")
    assert router.decide(ws, "form_draft", "write a letter").provider == "gemini"  # nothing measured yet
    for _ in range(3):
        router.note_latency("local", 600)
        router.note_latency("gemini", 1800)
    assert router.decide(ws, "form_draft", "write a letter").provider == "local"
    for _ in range(20):
        router.note_latency("local", 9000)
    assert router.decide(ws, "form_draft", "write a letter").provider == "gemini"


def test_an_explicit_local_choice_is_respected(catalog):
    d = router.decide(workspace(), "form_draft", "write a letter", requested="local")
    assert d.provider == "local" and not d.cloud


def test_an_explicit_cloud_choice_still_obeys_the_switches(catalog):
    assert router.decide(workspace(), "form_draft", "write a letter", requested="gemini").cloud
    assert not router.decide(workspace(cloud_tasks=[]), "form_draft", "write a letter", requested="gemini").cloud
    assert not router.decide(workspace(), "form_draft", "mail ali@example.com", requested="gemini").cloud


def test_unknown_provider_is_a_value_error(catalog):
    with pytest.raises(ValueError):
        router.decide(workspace(), "form_draft", "x", requested="skynet")


def test_a_cloud_send_is_audited_without_the_text(catalog, monkeypatch):
    events = []
    monkeypatch.setattr(router, "append_audit", lambda actor, kind, *a: events.append((kind, a)))
    monkeypatch.setattr(providers, "generate_text", lambda provider, model, system, prompt, temperature=0.1: "done")
    actor = SimpleNamespace(persona=SimpleNamespace(workspace=workspace()))
    text, d = router.run(actor, "form_draft", "system", "write a letter about my leave", scan=None)
    assert d.cloud and text == "done"
    kind, args = events[0]
    assert kind == "ai.cloud_send" and "write a letter" not in str(args)
    assert args[2]["task"] == "form_draft" and args[2]["characters"] == len("system") + len("write a letter about my leave")


def test_a_local_run_is_not_audited(catalog, monkeypatch):
    events = []
    monkeypatch.setattr(router, "append_audit", lambda *a: events.append(a))
    monkeypatch.setattr(providers, "generate_text", lambda *a, **k: "done")
    actor = SimpleNamespace(persona=SimpleNamespace(workspace=workspace(cloud_tasks=[])))
    router.run(actor, "form_draft", "s", "write a letter")
    assert events == []


def test_a_failed_cloud_call_falls_back_to_the_local_model(catalog, monkeypatch):
    calls = []

    def fake(provider, model, system, prompt, temperature=0.1):
        calls.append(provider)
        if provider == "gemini":
            raise providers.ProviderFailure("down")
        return "local text"

    monkeypatch.setattr(router, "append_audit", lambda *a: None)
    monkeypatch.setattr(providers, "generate_text", fake)
    actor = SimpleNamespace(persona=SimpleNamespace(workspace=workspace()))
    text, d = router.run(actor, "form_draft", "s", "write a letter")
    assert calls == ["gemini", "local"] and text == "local text" and not d.cloud


def test_document_passages_cannot_be_sent_to_a_cloud_provider(catalog):
    with pytest.raises(providers.ProviderUnavailable):
        providers.generate_answer("gemini", "gemini-model", "q", [])
    with pytest.raises(providers.ProviderUnavailable):
        providers.stream_answer("gemini", "gemini-model", "q", [])


def test_policy_lists_each_task_and_warns_about_a_missing_local_model(catalog):
    catalog["local"] = entry("local", "local", available=False)
    result = router.policy(workspace())
    assert {r["id"] for r in result["rows"]} == set(router.TASKS)
    assert next(r for r in result["rows"] if r["id"] == "doc_qa")["can_use_cloud"] is False
    assert any(n["tone"] == "warn" and "local model" in n["text"] for n in result["notes"])


# ------------------------------------------------------------------ beta: Gemini for everything

@pytest.fixture
def beta(catalog, monkeypatch):
    monkeypatch.setenv("DOCUTRUST_AI_MODE", "cloud")
    return catalog


def test_mode_defaults_to_cloud_on_vercel_and_private_elsewhere(monkeypatch):
    monkeypatch.delenv("DOCUTRUST_AI_MODE", raising=False)
    monkeypatch.delenv("VERCEL", raising=False)
    assert providers.ai_mode() == "private"
    monkeypatch.setenv("VERCEL", "1")
    assert providers.ai_mode() == "cloud"
    monkeypatch.setenv("DOCUTRUST_AI_MODE", "private")
    assert providers.ai_mode() == "private"


def test_beta_sends_documents_and_everything_else_to_gemini(beta):
    for task in router.TASKS:
        d = router.decide(workspace(cloud_tasks=[]), task, "what is the leave policy?")
        assert (d.provider, d.cloud) == ("gemini", True), task


def test_beta_lets_gemini_read_document_passages(beta):
    providers._documents_stay_local("gemini")  # no error in cloud mode


def test_beta_still_obeys_the_owner_switches(beta):
    assert not router.decide(workspace(allow_cloud=False), "doc_qa", "q").cloud
    assert not router.decide(workspace(ai_priority="privacy"), "doc_qa", "q").cloud
    assert not router.decide(None, "doc_qa", "q").cloud


def test_beta_uses_local_only_when_it_is_installed_and_text_is_sensitive(beta):
    catalog = beta
    catalog["local"] = entry("local", "local", available=False)
    assert router.decide(workspace(), "form_draft", "mail ali@example.com about his salary").provider == "gemini"
    catalog["local"] = entry("local", "local", available=True)
    d = router.decide(workspace(), "form_draft", "mail ali@example.com about his salary")
    assert d.provider == "local" and "email address" in d.reason
    assert router.decide(workspace(), "doc_qa", "mail ali@example.com").provider == "gemini"


def test_beta_without_a_gemini_key_falls_back_to_local(beta):
    beta["gemini"] = entry("gemini", "cloud", available=False)
    d = router.decide(workspace(), "doc_qa", "q")
    assert d.provider == "local" and "No cloud model" in d.reason


def test_beta_respects_an_explicit_local_choice(beta):
    assert router.decide(workspace(), "doc_qa", "q", requested="local").provider == "local"


def test_beta_policy_says_so_and_marks_everything_allowed(beta):
    result = router.policy(workspace(cloud_tasks=[]))
    assert all(r["cloud_allowed"] and not r["can_use_cloud"] for r in result["rows"])
    assert any("Beta mode" in n["text"] for n in result["notes"])
