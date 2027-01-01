"""An MCP server with one tool, page. It pages a team through PagerDuty, Grafana or a Twilio phone call.

Test a team without an agent: python pager.py oncall "Test page, please ignore"
"""

import base64
import collections
import hashlib
import http.client
import json
import os
import re
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from xml.sax.saxutils import escape

from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError

# EU accounts of PagerDuty have another address.
PAGERDUTY = os.environ.get("PAGERDUTY_URL", "https://events.pagerduty.com/v2/enqueue")
TWILIO = "https://api.twilio.com/2010-04-01/Accounts/{}/Calls.json"
QUIET = 300  # seconds in which a team isn't paged again for the same incident
RETRY_WAIT = 2


def post(url, body, headers, secret):
    request = urllib.request.Request(url, data=body, headers=headers, method="POST")
    for attempt in range(3):
        try:
            with urllib.request.urlopen(request, timeout=10):
                return
        except urllib.error.HTTPError as e:
            if attempt == 2 or (e.code != 429 and e.code < 500):
                # The service can repeat the number or the key, and the agent must not see it.
                detail = e.read(2000).decode(errors="replace").replace(secret.lstrip("+"), "...")[:200]
                raise ToolError(f"the paging service answered {e.code} {detail}") from None
        except (OSError, http.client.HTTPException):
            if attempt == 2:
                raise ToolError("the paging service can't be reached") from None
        time.sleep(RETRY_WAIT * (attempt + 1))


def post_json(url, body, secret):
    post(url, json.dumps(body).encode(), {"Content-Type": "application/json"}, secret)


def pagerduty(routing_key, key, summary):
    post_json(PAGERDUTY, {
        "routing_key": routing_key,
        "event_action": "trigger",
        "dedup_key": key,
        "payload": {"summary": summary, "source": "kworkflow", "severity": "critical"},
    }, routing_key)


def grafana(url, key, summary):
    post_json(url, {"alert_uid": key, "title": summary, "message": summary, "state": "alerting"}, url)


def twilio(number, key, summary):
    say = f"<Say>Incident. {escape(summary[:300])}. Please open Slack.</Say><Pause/>"
    call = {"To": number, "From": os.environ["TWILIO_FROM"], "Twiml": f"<Response>{say * 2}</Response>"}
    login = f"{os.environ['TWILIO_API_KEY']}:{os.environ['TWILIO_API_SECRET']}"
    post(TWILIO.format(os.environ["TWILIO_ACCOUNT_SID"]), urllib.parse.urlencode(call).encode(), {
        "Authorization": "Basic " + base64.b64encode(login.encode()).decode(),
        "Content-Type": "application/x-www-form-urlencoded",
    }, number)


SERVICES = {"pagerduty": pagerduty, "grafana": grafana, "twilio": twilio}
VALID = {"pagerduty": r"\S+", "grafana": r"https?://\S+", "twilio": r"\+[1-9]\d{6,14}"}
TWILIO_LOGIN = ["TWILIO_ACCOUNT_SID", "TWILIO_API_KEY", "TWILIO_API_SECRET", "TWILIO_FROM"]


def load_teams(path):
    """Returns each team's service and its targets. Twilio has one target for each number."""
    with open(path) as f:
        config = json.load(f)
    if not config:
        raise SystemExit("teams.json has no team")
    teams = {}
    for name, team in config.items():
        if len(team) != 1 or not set(team) <= set(SERVICES):
            raise SystemExit(f"team {name} needs exactly one of {', '.join(SERVICES)}")
        [(service, value)] = team.items()
        targets = value if service == "twilio" else [value]
        if not isinstance(targets, list) or not targets or not all(
            isinstance(t, str) and re.fullmatch(VALID[service], t) for t in targets
        ):
            raise SystemExit(f"team {name} has a wrong value for {service}")
        missing = [v for v in TWILIO_LOGIN if not os.environ.get(v)]
        if service == "twilio" and missing:
            raise SystemExit(f"team {name} needs {', '.join(missing)}")
        teams[name] = service, targets
    return teams


TEAMS = load_teams(os.environ.get("PAGER_TEAMS", "/etc/pager/teams.json"))
# shortcut: in memory, so a restart forgets it and a second replica needs a shared store
paged = {}
locks = collections.defaultdict(threading.Lock)

mcp = MCPServer("pager")


@mcp.tool(description=f"Page a team about an incident. Teams: {', '.join(TEAMS)}.")
def page(team: str, incident: str, summary: str) -> str:
    if team not in TEAMS:
        raise ToolError(f"no team {team}. Teams: {', '.join(TEAMS)}")
    summary = " ".join(summary.split())[:1000]
    if not summary or not incident:
        raise ToolError("a page needs an incident and a summary")
    service, targets = TEAMS[team]
    key = hashlib.sha256(f"{team}\n{incident}".encode()).hexdigest()

    def send(target):
        guard = key, target
        with locks[guard]:
            if time.monotonic() - paged.get(guard, -QUIET) < QUIET:
                return "again"
            try:
                SERVICES[service](target, key, summary)
            except ToolError as e:
                return str(e)
            paged[guard] = time.monotonic()
            return "sent"

    with ThreadPoolExecutor(max_workers=len(targets)) as pool:
        results = list(pool.map(send, targets))
    failed = [r for r in results if r not in ("sent", "again")]
    if len(failed) == len(results):
        raise ToolError(f"{team} was NOT paged: {failed[0]}")
    if failed:
        return f"{len(failed)} of {len(results)} calls failed: {failed[0]}. Call this tool again to try only those."
    if "sent" not in results:
        return f"{team} was paged for this incident less than {QUIET // 60} minutes ago. Not paged again."
    if service == "twilio":
        return f"Twilio is calling {team}. Nobody has answered yet."
    return f"{team} was paged through {service}. Nobody has answered yet."


if __name__ == "__main__":
    if len(sys.argv) == 3:
        try:
            print(page(sys.argv[1], f"test-{time.time()}", sys.argv[2]))
        except ToolError as e:
            sys.exit(str(e))
    elif len(sys.argv) == 1:
        mcp.run(transport="streamable-http", host="0.0.0.0", port=8000, stateless_http=True)
    else:
        sys.exit(__doc__)
