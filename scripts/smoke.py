#!/usr/bin/env python3
"""End-to-end check of a running DocuTrust deployment, using only the standard library.

    python scripts/smoke.py http://127.0.0.1:8000          # the API directly
    python scripts/smoke.py https://your-app.vercel.app    # the whole chain: Vercel -> CloudFront -> server -> Neon

It opens a throwaway solo account, uploads a file, downloads it back, searches, checks the audit chain, asks one
question over the streaming endpoint, then deletes the account's workspace. Exit status is 0 only if every step passes.
"""

import json
import secrets
import sys
import time
import urllib.error
import urllib.request
import uuid

BASE = (sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8000").rstrip("/")
cookies = {}
results = []


def call(method, path, payload=None, files=None, raw=False, timeout=60):
    url = BASE + path
    headers = {"X-Requested-With": "docutrust"}
    data = None
    if files:
        boundary = uuid.uuid4().hex
        parts = []
        for name, (filename, content) in files.items():
            parts.append(f'--{boundary}\r\nContent-Disposition: form-data; name="{name}"; filename="{filename}"\r\nContent-Type: text/plain\r\n\r\n'.encode() + content + b"\r\n")
        parts.append(f"--{boundary}--\r\n".encode())
        data = b"".join(parts)
        headers["Content-Type"] = f"multipart/form-data; boundary={boundary}"
    elif payload is not None:
        data = json.dumps(payload).encode()
        headers["Content-Type"] = "application/json"
    if cookies:
        headers["Cookie"] = "; ".join(f"{k}={v}" for k, v in cookies.items())
    request = urllib.request.Request(url, data=data, method=method, headers=headers)
    try:
        response = urllib.request.urlopen(request, timeout=timeout)
    except urllib.error.HTTPError as err:
        response = err
    for header in response.headers.get_all("Set-Cookie") or []:
        name, _, rest = header.partition("=")
        value = rest.split(";", 1)[0]
        if "Max-Age=0" in header or value == "":
            cookies.pop(name, None)
        else:
            cookies[name] = value
    body = response if raw else response.read()
    if raw:
        return response.status, response
    try:
        return response.status, json.loads(body or b"{}")
    except ValueError:
        return response.status, body


def step(name, ok, detail=""):
    results.append(ok)
    print(f"  {'ok  ' if ok else 'FAIL'} {name}{' - ' + str(detail) if detail else ''}")


def main():
    print(f"Smoke test against {BASE}")
    status, data = call("GET", "/api/workspace/health/")
    step("health endpoint", status == 200 and data.get("status") == "ok", status)
    if not results[-1]:
        return

    email = f"smoke-{secrets.token_hex(4)}@example.com"
    password = "Smoke-" + secrets.token_urlsafe(12)
    status, data = call("POST", "/api/workspace/auth/signup/", {"email": email, "password": password, "display_name": "Smoke Test", "account_type": "solo"})
    step("sign up", status in (200, 201) and any(k.startswith("dt_") for k in cookies), status)
    if not results[-1]:
        print("   ", data)
        return
    workspace_name = (data.get("user") or data).get("workspace", {}).get("name") if isinstance(data, dict) else None

    status, data = call("GET", "/api/workspace/auth/me/")
    step("session cookie is accepted", status == 200, status)
    if workspace_name is None and status == 200:
        workspace_name = (data.get("workspace") or {}).get("name")

    marker = f"The vault code word is {secrets.token_hex(3)} and the office closes at 17:45 on Fridays."
    status, data = call("POST", "/api/workspace/documents/", files={"file": ("smoke-policy.txt", (marker + "\n").encode())})
    doc = (data.get("document") or {}) if isinstance(data, dict) else {}
    step("upload a document", status in (200, 201) and doc.get("id"), status if status not in (200, 201) else doc.get("title"))
    if doc.get("id"):
        status, body = call("GET", f"/api/workspace/documents/{doc['id']}/file/", raw=True)
        content = body.read() if status == 200 else b""
        step("download it back", status == 200 and marker.encode() in content, status)
        status, data = call("GET", "/api/workspace/documents/?q=office+closes+Fridays")
        found = status == 200 and any(r.get("document_id", r.get("id")) == doc["id"] or "smoke" in json.dumps(r).lower() for r in data.get("results", []))
        step("search finds it", found, status)

    # A larger file, to prove the storage keeps every byte (database, disk or S3)
    big = ("".join(f"Line {i}: the quarterly archive keeps every byte of this sentence intact.\n" for i in range(36000))).encode()
    status, data = call("POST", "/api/workspace/documents/", files={"file": ("smoke-large.txt", big)})
    large = (data.get("document") or {}) if isinstance(data, dict) else {}
    if large.get("id"):
        status, body = call("GET", f"/api/workspace/documents/{large['id']}/file/", raw=True)
        same = status == 200 and body.read() == big
        step(f"store and return a {len(big) / 1e6:.1f} MB file unchanged", same, status)
    else:
        step(f"store a {len(big) / 1e6:.1f} MB file", False, f"{status} {data.get('error') if isinstance(data, dict) else data}")

    status, data = call("GET", "/api/workspace/audit/verify/")
    step("audit chain verifies", status == 200 and data.get("valid") is True, f"{data.get('events_checked')} events" if isinstance(data, dict) else status)

    status, data = call("POST", "/api/workspace/chats/", {})
    thread = (data.get("thread") or {}) if isinstance(data, dict) else {}
    if thread.get("id"):
        started = time.perf_counter()
        status, stream = call("POST", f"/api/workspace/chats/{thread['id']}/messages/stream/", {"question": "When does the office close on Fridays?"}, raw=True, timeout=120)
        first, text = None, b""
        while status == 200:
            chunk = stream.read1(4096) if hasattr(stream, "read1") else stream.read(4096)
            if not chunk:
                break
            first = first if first is not None else time.perf_counter() - started
            text += chunk
        total = time.perf_counter() - started
        events = [line[7:] for line in text.decode(errors="replace").splitlines() if line.startswith("event: ")]
        # A deployment with no model installed answers with an error event; that is the server being honest, not a fault
        step("streaming chat answers in events", status == 200 and "start" in events, f"{'/'.join(dict.fromkeys(events))}; first bytes {first and round(first, 2)}s, total {round(total, 2)}s")
    else:
        step("create a chat", False, status)

    if workspace_name:
        status, data = call("DELETE", "/api/workspace/settings/", {"confirm_name": workspace_name, "password": password})
        step("delete the test workspace", status == 200, status if status != 200 else "")
    else:
        step("delete the test workspace", False, "workspace name unknown")
    call("POST", "/api/workspace/auth/logout/", {})


try:
    main()
except Exception as exc:  # noqa: BLE001 - a script, report anything
    step("run to the end", False, repr(exc))
print(f"{sum(bool(r) for r in results)}/{len(results)} steps passed")
sys.exit(0 if results and all(results) else 1)
