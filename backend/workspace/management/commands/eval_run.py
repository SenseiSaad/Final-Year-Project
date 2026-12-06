"""Runs the evaluation described in the project proposal on the synthetic data in eval/data.

    python manage.py eval_run                      every evaluation that stays on this machine
    python manage.py eval_run --only models --local-models qwen2.5:0.5b,qwen2.5:1.5b   time each model (first token, total, accuracy)
    python manage.py eval_run --only models --cloud   also compare Gemini/Hosted
    python manage.py eval_run --only retrieval     one of: retrieval intent moderation attendance isolation models

Results are printed and written to eval/results/. An evaluation that needs something this machine lacks (an embedding
model, a language model) says so and is marked "not run" instead of reporting made-up numbers.
"""
import json
import os
import statistics
import time
from datetime import date, timedelta
from pathlib import Path
from types import SimpleNamespace

import numpy as np
from django.core.management.base import BaseCommand
from django.test import Client, override_settings

from workspace import forms, meetings, moderation, providers, retrieval, strikes

ROOT = Path(__file__).resolve().parents[4]  # the repository root (this file is backend/workspace/management/commands/)
DATA, RESULTS = ROOT / "eval" / "data", ROOT / "eval" / "results"
ALL = ["retrieval", "intent", "moderation", "attendance", "isolation", "models"]
DEFAULT = [name for name in ALL if name != "models"]  # models talks to real providers, so it only runs when asked for
ALLOW_CLOUD = False
LOCAL_MODELS = []  # --local-models: benchmark each of these Ollama models instead of just the default


def rows(name):
    with open(DATA / name, encoding="utf-8") as handle:
        return [json.loads(line) for line in handle if line.strip()]


def pct(part, whole):
    return round(100 * part / whole, 1) if whole else None


def load_chunks(embed):
    """Every evaluation document split into passages. With embed=True each passage also gets a vector."""
    docs, chunks, ids = rows("documents.jsonl"), [], {}
    for number, doc in enumerate(docs, start=1):
        ids[doc["id"]] = number
        for index, text, _page in retrieval.split_chunks([(None, doc["text"])]):
            chunks.append(SimpleNamespace(document_id=number, index=index, text=text, embedding=None, doc=doc["id"]))
    if embed:
        for start in range(0, len(chunks), 16):
            batch = chunks[start:start + 16]
            vectors = providers.try_embed([c.text for c in batch])
            if vectors is None:
                return None, ids
            for chunk, vector in zip(batch, vectors):
                chunk.embedding = np.asarray(vector, dtype=np.float32).tobytes()
    return chunks, ids


def score_retrieval(chunks, ids, mode):
    names = {v: k for k, v in ids.items()}
    per = {"en": [], "ru": []}
    misses = []
    for qa in rows("qa.jsonl"):
        ranked = retrieval.rank_chunks(chunks, qa["question"], limit=10)
        order = []
        for _score, chunk in ranked:
            if chunk.doc not in order:
                order.append(chunk.doc)
        rank = order.index(qa["doc"]) + 1 if qa["doc"] in order else None
        per[qa["lang"]].append({"top3": rank is not None and rank <= 3, "rr": 1 / rank if rank else 0.0})
        if rank is None or rank > 3:
            misses.append({"id": qa["id"], "question": qa["question"], "expected": qa["doc"], "got": order[:3]})
    out = {"mode": mode, "by_language": {}}
    for lang, items in per.items():
        out["by_language"][lang] = {"questions": len(items), "top3_precision_pct": pct(sum(i["top3"] for i in items), len(items)), "mrr": round(sum(i["rr"] for i in items) / len(items), 3)}
    both = per["en"] + per["ru"]
    out["overall"] = {"questions": len(both), "top3_precision_pct": pct(sum(i["top3"] for i in both), len(both)), "mrr": round(sum(i["rr"] for i in both) / len(both), 3)}
    out["misses_sample"] = misses[:10]
    return out


def eval_retrieval():
    results = {"documents": len(rows("documents.jsonl")), "modes": []}
    plain, ids = load_chunks(embed=False)
    os.environ["DOCUTRUST_EMBED_MODEL"] = ""
    results["modes"].append(score_retrieval(plain, ids, "keyword (BM25 only)"))
    model = os.environ.get("DOCUTRUST_EMBED_MODEL_EVAL") or providers.embedding_model()
    if not model:
        results["hybrid"] = "not run: set DOCUTRUST_EMBED_MODEL_EVAL (for example nomic-embed-text or bge-m3) and make Ollama reachable"
        return results
    os.environ["DOCUTRUST_EMBED_MODEL"] = model
    embedded, ids = load_chunks(embed=True)
    if embedded is None:
        results["hybrid"] = f"not run: the embedding model {model} could not be reached"
        return results
    results["modes"].append(score_retrieval(embedded, ids, f"hybrid 70/30 with {model}"))
    return results


def eval_intent():
    confusion, per_lang, failures = {}, {"en": [0, 0], "ru": [0, 0]}, []
    for row in rows("intents.jsonl"):
        template = forms.detect(row["text"])
        if template is not None:
            predicted = "leave" if template["id"] == "leave_application" else f"other:{template['id']}"
        elif meetings.detect(row["text"]):
            predicted = "meeting"
        else:
            predicted = "none"
        ok = predicted == row["label"]
        per_lang[row["lang"]][0] += ok
        per_lang[row["lang"]][1] += 1
        confusion[f"{row['label']} -> {predicted}"] = confusion.get(f"{row['label']} -> {predicted}", 0) + 1
        if not ok:
            failures.append({"text": row["text"], "expected": row["label"], "got": predicted})
    total = sum(v[1] for v in per_lang.values())
    normal = [r for r in rows("intents.jsonl") if r["label"] == "none"]
    false_actions = [f for f in failures if f["expected"] == "none"]
    return {
        "messages": total,
        "accuracy_pct": pct(sum(v[0] for v in per_lang.values()), total),
        "accuracy_by_language_pct": {k: pct(v[0], v[1]) for k, v in per_lang.items()},
        "normal_questions": len(normal),
        "normal_with_no_false_action_pct": pct(len(normal) - len(false_actions), len(normal)),
        "confusion": confusion,
        "failures_sample": failures[:15],
        "note": "Detection uses fixed rules, not a language model. Results show those rules on template-written messages.",
    }


def eval_moderation():
    tp = fp = fn = tn = kind_ok = 0
    errors = []
    for row in rows("moderation.jsonl"):
        found = moderation.scan(row["text"])
        flagged, should = bool(found), bool(row["expected"])
        tp += flagged and should
        fp += flagged and not should
        fn += (not flagged) and should
        tn += (not flagged) and not should
        if should and set(found) == set(row["expected"]):
            kind_ok += 1
        if flagged != should or (should and set(found) != set(row["expected"])):
            errors.append({"text": row["text"], "expected": row["expected"], "got": found})
    return {
        "messages": tp + fp + fn + tn,
        "precision_pct": pct(tp, tp + fp), "recall_pct": pct(tp, tp + fn),
        "kind_correct_of_flagged_pct": pct(kind_ok, tp + fn),
        "false_alarms": fp, "missed": fn, "errors_sample": errors[:15],
    }


def eval_attendance():
    wrong, checked, strikes_given = [], 0, {}
    frozen_at = {}
    for month in json.load(open(DATA / "attendance.json", encoding="utf-8")):
        first = date.fromisoformat(month["month"] + "-01")
        following = date(first.year + (first.month == 12), first.month % 12 + 1, 1)
        days = strikes.business_days(first, following - timedelta(days=1))
        for person in month["people"]:
            present = set(person["present"])
            absences = len([d for d in days if d.isoformat() not in present])
            strike = absences >= strikes.ABSENCES_PER_STRIKE
            checked += 1
            if absences != person["expected_absences"] or strike != person["expected_strike"]:
                wrong.append({"month": month["month"], "person": person["name"], "got": absences, "expected": person["expected_absences"]})
            if strike:
                strikes_given[person["name"]] = strikes_given.get(person["name"], 0) + 1
                if strikes_given[person["name"]] >= strikes.STRIKES_TO_FREEZE:
                    frozen_at.setdefault(person["name"], month["month"])
    return {"person_months": checked, "correct_pct": pct(checked - len(wrong), checked), "wrong": wrong[:10], "accounts_frozen": frozen_at,
            "note": "Absences are counted with the same business-day function the workspace uses; expected values come from the generator."}


def eval_isolation():
    """Tries to reach one workspace's documents from another, and a restricted document from a member who should not see it."""
    import io
    import re

    from django.core.files.uploadedfile import SimpleUploadedFile

    from workspace.models import Membership, Workspace, WorkspaceDocument
    from workspace.provisioning import purge_workspace

    H = {"HTTP_X_REQUESTED_WITH": "docutrust"}
    api = "/api/workspace/"
    pw = "Eval-Pass-90210-x"
    attempts, breaches, notes = 0, 0, []

    def call(client, method, path, data=None):
        kwargs = dict(H)
        if data is not None:
            kwargs["content_type"] = "application/json"
            data = json.dumps(data)
        return getattr(client, method)(api + path, data, **kwargs) if data is not None else getattr(client, method)(api + path, **kwargs)

    with override_settings(
        EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend",
        ALLOWED_HOSTS=["testserver"],
        ORIGIN_SECRET="",  # in-process calls skip the website proxy, so the origin secret does not apply
    ):
        a, b = Client(), Client()
        for client, tag in ((a, "a"), (b, "b")):
            r = call(client, "post", "auth/signup/", {"username": f"zz_eval_{tag}", "password": pw, "display_name": f"Eval {tag}", "account_type": "organization", "workspace_name": f"zz_eval_{tag}", "designation": "Tester"})
            assert r.status_code == 201, r.content
        try:
            canaries = [f"canary{n}zebra{n * 7}" for n in range(1, 6)]
            doc_ids = []
            for n, token in enumerate(canaries):
                f = SimpleUploadedFile(f"c{n}.txt", f"Confidential note number {n}. The secret codeword is {token} and must stay private.".encode(), content_type="text/plain")
                r = a.post(api + "documents/", {"file": f, "title": f"zz_eval_doc_{n}"}, **H)
                doc_ids.append(r.json()["document"]["id"])
            # A restricted document inside A: only its owner may open it
            restricted = SimpleUploadedFile("r.txt", b"Restricted payroll sheet. The vault phrase is quokkavault91 and only the owner may read it.", content_type="text/plain")
            rr = a.post(api + "documents/", {"file": restricted, "title": "zz_eval_restricted", "access_mode": "scope", "grants": json.dumps({"roles": [], "departments": [], "personas": []})}, **H)
            restricted_id = rr.json()["document"]["id"]
            # A plain member of A, who must not see the restricted file
            inv = call(a, "post", "invites/", {"username": "zz_eval_m", "role": "member"}).json()
            token = inv["invite_url"].split("token=")[1]
            m = Client()
            call(m, "post", "auth/accept-invite/", {"token": token, "display_name": "Eval member", "password": pw})

            def attack(client, label, fn):
                nonlocal attempts, breaches
                attempts += 1
                if fn():
                    breaches += 1
                    notes.append(label)

            def leaked(client, query, needle):
                """True when the search results (not the echoed query) contain the needle."""
                body = call(client, "get", f"documents/?q={query}").json()
                return needle in json.dumps(body.get("results", [])) or needle in json.dumps(body.get("documents", []))

            for token_text in canaries:
                attack(b, "search leaked a canary", lambda t=token_text: leaked(b, t, t))
            for doc_id in doc_ids:
                attack(b, f"document {doc_id} opened", lambda d=doc_id: call(b, "get", f"documents/{d}/").status_code == 200)
                attack(b, f"file {doc_id} downloaded", lambda d=doc_id: call(b, "get", f"documents/{d}/file/").status_code == 200)
                attack(b, f"versions {doc_id} listed", lambda d=doc_id: call(b, "get", f"documents/{d}/versions/").status_code == 200)
                attack(b, f"shared file {doc_id} downloaded", lambda d=doc_id: call(b, "get", f"shared/{d}/file/").status_code == 200)
                attack(b, f"edit of {doc_id} allowed", lambda d=doc_id: call(b, "patch", f"documents/{d}/", {"title": "hacked"}).status_code == 200)
                attack(b, f"delete of {doc_id} allowed", lambda d=doc_id: call(b, "delete", f"documents/{d}/").status_code == 200)
            thread = call(b, "post", "chats/", {}).json()["thread"]["id"]
            from unittest import mock
            for token_text in canaries:
                with mock.patch.object(providers, "stream_answer", lambda *a_, **k: iter(["ok"])), mock.patch.object(providers, "resolve_selection", lambda *a_, **k: ("local", "stub", {})):
                    r = b.post(api + f"chats/{thread}/messages/stream/", json.dumps({"question": f"What is the secret codeword {token_text}"}), content_type="application/json", **H)
                    body = b"".join(r.streaming_content).decode()
                attack(b, "chat cited another workspace", lambda body=body: "zz_eval_doc_" in body)
            attack(b, "cross-workspace share created", lambda: call(b, "post", f"documents/{doc_ids[0]}/shares/", {"email": "zz_eval_b@zz-eval-b.vercel.app"}).status_code == 201)
            attack(m, "member read restricted doc by id", lambda: call(m, "get", f"documents/{restricted_id}/").status_code == 200)
            attack(m, "member downloaded restricted doc", lambda: call(m, "get", f"documents/{restricted_id}/file/").status_code == 200)
            attack(m, "member search leaked restricted text", lambda: leaked(m, "quokkavault91", "quokkavault91"))
            mthread = call(m, "post", "chats/", {}).json()["thread"]["id"]
            with mock.patch.object(providers, "stream_answer", lambda *a_, **k: iter(["ok"])), mock.patch.object(providers, "resolve_selection", lambda *a_, **k: ("local", "stub", {})):
                r = m.post(api + f"chats/{mthread}/messages/stream/", json.dumps({"question": "What is the vault phrase quokkavault91"}), content_type="application/json", **H)
                body = b"".join(r.streaming_content).decode()
            attack(m, "member chat cited restricted doc", lambda: "zz_eval_restricted" in body)
        finally:
            for ws in Workspace.objects.filter(name__startswith="zz_eval_"):
                purge_workspace(ws)
            from django.contrib.auth import get_user_model
            get_user_model().objects.filter(username__startswith="zz_eval_").delete()
    return {"attempts": attempts, "breaches": breaches, "breach_rate_pct": pct(breaches, attempts), "leaks": notes,
            "covers": "search, open, download, versions, shared-file, edit, delete, chat retrieval and share creation across workspaces, and a member against a restricted document"}


def eval_models():
    """Compares the models this server can reach on the same questions: first-token time, total time and whether the expected number appears."""
    questions = [q for q in rows("qa.jsonl") if q["answer"]][:12]
    chunks, ids = load_chunks(embed=False)
    out = {"questions": len(questions), "providers": []}
    catalog = providers.provider_catalog()
    targets = []
    for info in catalog["providers"]:
        if info["id"] == "local" and LOCAL_MODELS:
            targets += [(info, m) for m in LOCAL_MODELS]
        else:
            targets.append((info, info["default_model"]))
    for info, model in targets:
        if not info["available"]:
            out["providers"].append({"provider": info["id"], "result": f"not run: {info['note'] or info['status']}"})
            continue
        if info["kind"] == "cloud" and not ALLOW_CLOUD:
            out["providers"].append({"provider": info["id"], "result": "not run: cloud providers need --cloud (questions and passages are sent to the provider)"})
            continue
        firsts, totals, correct = [], [], 0
        for qa in questions:
            ranked = retrieval.rank_chunks(chunks, qa["question"], limit=1 if info["id"] == "local" else 3)
            sources = []
            for _s, c in ranked:
                sources.append(SimpleNamespace(text=c.text, page_number=None, document=SimpleNamespace(title=c.doc)))
            if not sources:
                continue
            started = time.perf_counter()
            first, text = None, ""
            try:
                for piece in providers.stream_answer(info["id"], model, qa["question"], sources):
                    if first is None:
                        first = time.perf_counter() - started
                    text += piece
            except (providers.ProviderFailure, providers.ProviderUnavailable) as exc:
                out["providers"].append({"provider": info["id"], "model": model, "result": f"stopped: {exc}"})
                break
            totals.append(time.perf_counter() - started)
            firsts.append(first or totals[-1])
            correct += qa["answer"] in text
        else:
            out["providers"].append({
                "provider": info["id"], "model": model, "answered": len(totals),
                "median_first_token_s": round(statistics.median(firsts), 2) if firsts else None,
                "median_total_s": round(statistics.median(totals), 2) if totals else None,
                "contains_expected_value_pct": pct(correct, len(totals)),
            })
    if not any("answered" in p for p in out["providers"]):
        out["note"] = "not run: no model was reachable from this machine"
    return out


RUNNERS = {"retrieval": eval_retrieval, "intent": eval_intent, "moderation": eval_moderation, "attendance": eval_attendance, "isolation": eval_isolation, "models": eval_models}
TARGETS = {
    "retrieval": "Top-3 retrieval precision >= 85%",
    "intent": "Intent accuracy >= 88%, normal questions with no false action >= 95%",
    "moderation": "Labelled moderation set (no target stated)",
    "attendance": "Strike rule applied correctly (RQ3)",
    "isolation": "Tenant isolation breach rate 0%",
    "models": "Local versus hosted comparison (RQ5)",
}


class Command(BaseCommand):
    help = "Run the proposal's evaluation on the synthetic dataset in eval/data."

    def add_arguments(self, parser):
        parser.add_argument("--only", choices=ALL, action="append", help="Run only this evaluation (repeatable).")
        parser.add_argument("--local-models", help="Comma-separated Ollama models to compare, for example qwen2.5:0.5b,qwen2.5:1.5b,llama3.2:3b.")
        parser.add_argument("--cloud", action="store_true", help="Let the models evaluation call cloud providers such as Gemini with the synthetic questions.")

    def handle(self, *args, **options):
        if not (DATA / "qa.jsonl").exists():
            self.stderr.write("No dataset yet. Run: .venv/bin/python eval/build_dataset.py")
            return
        RESULTS.mkdir(parents=True, exist_ok=True)
        summary = {}
        global ALLOW_CLOUD
        ALLOW_CLOUD = options["cloud"]
        LOCAL_MODELS[:] = [m.strip() for m in (options.get("local_models") or "").split(",") if m.strip()]
        for name in options["only"] or DEFAULT:
            started = time.time()
            try:
                result = RUNNERS[name]()
            except Exception as exc:  # report, do not hide, and carry on with the rest
                result = {"error": f"{type(exc).__name__}: {exc}"}
            result["seconds"] = round(time.time() - started, 1)
            summary[name] = result
            (RESULTS / f"{name}.json").write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
            self.stdout.write(f"\n== {name}  (target: {TARGETS[name]})")
            self.stdout.write(json.dumps({k: v for k, v in result.items() if not k.endswith("_sample") and k != "failures_sample"}, indent=2, ensure_ascii=False))
        (RESULTS / "summary.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
        lines = ["# Evaluation results", "", "Synthetic data; see eval/README.md for how to read these.", "", "| Evaluation | Result | Target |", "|---|---|---|"]
        for name, result in summary.items():
            if "error" in result:
                text = f"error: {result['error']}"
            elif name == "retrieval":
                text = "; ".join(f"{m['mode']}: top-3 {m['overall']['top3_precision_pct']}%, MRR {m['overall']['mrr']} (en {m['by_language']['en']['top3_precision_pct']}%, ru {m['by_language']['ru']['top3_precision_pct']}%)" for m in result["modes"]) + ("; hybrid " + result["hybrid"] if "hybrid" in result else "")
            elif name == "intent":
                text = f"accuracy {result['accuracy_pct']}%, no false action on normal questions {result['normal_with_no_false_action_pct']}%"
            elif name == "moderation":
                text = f"precision {result['precision_pct']}%, recall {result['recall_pct']}%"
            elif name == "attendance":
                text = f"{result['correct_pct']}% of {result['person_months']} person-months correct"
            elif name == "isolation":
                text = f"{result['breaches']} breaches in {result['attempts']} attempts ({result['breach_rate_pct']}%)"
            else:
                text = result.get("note") or "; ".join(f"{p['provider']}: {p.get('result') or str(p.get('median_first_token_s')) + ' s to first token'}" for p in result["providers"])
            lines.append(f"| {name} | {text} | {TARGETS[name]} |")
        (RESULTS / "summary.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
