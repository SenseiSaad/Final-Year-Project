"""Load test for the proposal's performance target (10 to 50 simulated users, time to first answer token).

    pip install locust
    # create a workspace and a member first, then:
    DOCUTRUST_EVAL_EMAIL=you@example.com DOCUTRUST_EVAL_PASSWORD='...' \
      locust -f eval/locustfile.py --host http://127.0.0.1:8300 --users 25 --spawn-rate 5 --run-time 2m --headless

Each simulated user signs in, opens a chat and asks questions through the streaming endpoint. The time to the first
`token` event is reported as its own request line, next to the total time.
"""
import json
import os
import random
import time

from locust import HttpUser, between, events, task

QUESTIONS = ["How many unused leave days can I carry over?", "When does a travel expense need approval?", "Can I work from home on Fridays?", "kitni chhuttiyan carry ho sakti hain?"]
H = {"X-Requested-With": "docutrust", "Content-Type": "application/json"}


class Member(HttpUser):
    wait_time = between(2, 6)

    def on_start(self):
        r = self.client.post("/api/workspace/auth/login/", data=json.dumps({"email": os.environ["DOCUTRUST_EVAL_EMAIL"], "password": os.environ["DOCUTRUST_EVAL_PASSWORD"]}), headers=H, name="login")
        r.raise_for_status()
        self.thread = self.client.post("/api/workspace/chats/", data="{}", headers=H, name="new chat").json()["thread"]["id"]

    @task(3)
    def ask(self):
        started = time.perf_counter()
        first = None
        with self.client.post(f"/api/workspace/chats/{self.thread}/messages/stream/", data=json.dumps({"question": random.choice(QUESTIONS)}), headers=H, stream=True, name="ask (stream total)", catch_response=True) as response:
            for line in response.iter_lines():
                if line.startswith(b"event: token") and first is None:
                    first = time.perf_counter() - started
            response.success()
        if first is not None:
            events.request.fire(request_type="STREAM", name="ask (first token)", response_time=first * 1000, response_length=0, exception=None, context={})

    @task(1)
    def list_documents(self):
        self.client.get("/api/workspace/documents/", headers=H, name="documents")
