"""Runs the server against fake paging services: python test_pager.py"""

import asyncio
import json
import os
import socket
import subprocess
import sys
import tempfile
import threading
import time
import urllib.parse
from concurrent.futures import ThreadPoolExecutor
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

got = []
answers = []
bad = set()


class Fake(BaseHTTPRequestHandler):
    def do_POST(self):
        body = self.rfile.read(int(self.headers["Content-Length"])).decode()
        got.append((self.path, self.headers.get("Authorization"), body))
        # A number in bad fails. The reply repeats it, as Twilio's does.
        code = 400 if any(n in body for n in bad) else answers.pop(0) if answers else 202
        self.send_response(code)
        self.end_headers()
        self.wfile.write(f"reason for {body}".encode())

    def log_message(self, *_):
        pass


fake = ThreadingHTTPServer(("127.0.0.1", 0), Fake)
threading.Thread(target=fake.serve_forever, daemon=True).start()
url = f"http://127.0.0.1:{fake.server_port}"

teams = tempfile.NamedTemporaryFile("w", suffix=".json", delete=False)
json.dump({
    "oncall": {"pagerduty": "routing-key"},
    "database": {"grafana": url + "/grafana"},
    "backup": {"twilio": ["+15550100", "+15550101"]},
}, teams)
teams.close()
os.environ.update(
    PAGER_TEAMS=teams.name, PAGERDUTY_URL=url + "/pagerduty", TWILIO_ACCOUNT_SID="AC1",
    TWILIO_API_KEY="SK1", TWILIO_API_SECRET="s", TWILIO_FROM="+15550199",
)

import pager  # noqa: E402
from mcp.server.mcpserver.exceptions import ToolError  # noqa: E402

pager.TWILIO = url + "/twilio/{}"
pager.RETRY_WAIT = 0


def fails(text, *args):
    try:
        pager.page(*args)
    except ToolError as e:
        assert text in str(e), e
        assert "routing-key" not in str(e) and "1555010" not in str(e), e
    else:
        raise AssertionError("no error")


pager.page("oncall", "run-1", "Checkout\nis down")
event = json.loads(got[-1][2])
assert event["event_action"] == "trigger" and event["routing_key"] == "routing-key", event
assert event["payload"]["summary"] == "Checkout is down", event

assert "Not paged again" in pager.page("oncall", "run-1", "Checkout is still down")
assert len(got) == 1
pager.page("oncall", "run-2", "Search is down")
assert json.loads(got[-1][2])["dedup_key"] != event["dedup_key"]

pager.page("database", "run-1", "Checkout is down")
assert got[-1][0] == "/grafana" and json.loads(got[-1][2])["state"] == "alerting", got[-1]

said = pager.page("backup", "run-1", "<Hangup/> & down")
assert "is calling backup" in said, said
calls = [urllib.parse.parse_qs(body) for path, _, body in got if path == "/twilio/AC1"]
assert sorted(c["To"][0] for c in calls) == ["+15550100", "+15550101"], calls
assert "&lt;Hangup/&gt; &amp; down" in calls[0]["Twiml"][0], calls[0]
assert got[-1][1].startswith("Basic ")

# Only the number that failed is called again.
bad.add("15550100")
said = pager.page("backup", "run-3", "x")
assert "1 of 2 calls failed" in said and "15550100" not in said, said
bad.clear()
got.clear()
assert "is calling" in pager.page("backup", "run-3", "x")
assert len(got) == 1 and "15550100" in got[0][2], got
bad.update(["15550100", "15550101"])
fails("NOT paged", "backup", "run-4", "x")
bad.clear()

# Of two pages at once, the second goes out when the first fails.
answers[:] = [400]
with ThreadPoolExecutor() as pool:
    both = [pool.submit(pager.page, "oncall", "run-9", "x") for _ in range(2)]
assert sorted(b.exception() is None for b in both) == [False, True]

answers[:] = [500, 429]
pager.page("oncall", "run-5", "x")
answers[:] = [500, 500, 500]
fails("answered 500", "oncall", "run-6", "x")
answers[:] = [400]
fails("answered 400", "oncall", "run-6", "x")
pager.page("oncall", "run-6", "x")  # a page that failed can be tried again

fails("Teams: oncall", "nobody", "run-1", "x")
fails("needs an incident", "oncall", "run-7", " ")


def refuses(config, text, **env):
    with open(teams.name, "w") as f:
        json.dump(config, f)
    run = subprocess.run(
        [sys.executable, pager.__file__, "a", "x"], env={**os.environ, **env}, capture_output=True, text=True
    )
    assert run.returncode and text in run.stderr and "SECRET" not in run.stderr, run.stderr


with open(teams.name) as f:
    good = json.load(f)
refuses({"a": {"pagerduty": 5}}, "wrong value")
refuses({"a": {"grafana": "SECRET.example/x"}}, "wrong value")
refuses({"a": {"twilio": ["5550100"]}}, "wrong value")
refuses({"a": {"twilio": "+15550100"}}, "wrong value")
refuses({"a": {"email": "x"}}, "exactly one of")
refuses({"a": {"twilio": ["+15550100"]}}, "TWILIO_FROM", TWILIO_FROM="")
with open(teams.name, "w") as f:
    json.dump(good, f)


async def over_mcp():
    from mcp import Client

    async with Client("http://127.0.0.1:8000/mcp") as client:
        tools = (await client.list_tools()).tools
        assert [t.name for t in tools] == ["page"] and "database" in tools[0].description, tools
        ok = await client.call_tool("page", {"team": "oncall", "incident": "run-8", "summary": "x"})
        assert not ok.is_error and "paged through pagerduty" in ok.content[0].text, ok
        bad = await client.call_tool("page", {"team": "nobody", "incident": "run-8", "summary": "x"})
        assert bad.is_error and "no team nobody" in bad.content[0].text, bad


server = subprocess.Popen([sys.executable, pager.__file__])
try:
    for _ in range(100):
        try:
            socket.create_connection(("127.0.0.1", 8000)).close()
            break
        except OSError:
            time.sleep(0.1)
    asyncio.run(over_mcp())
finally:
    server.terminate()
    os.unlink(teams.name)
print("ok")
