# incident

People work on an incident, and agents help them. Someone writes `@kworkflow incident checkout is failing` in Slack. The run
pages the on-call person, investigates, and answers and acts in the thread. When a person says that it's over, an
agent drafts the postmortem. The [incident issue](https://github.com/kworkflow-dev/factories/issues/14) has the plan and the open questions.

- [`incident.yaml`](incident.yaml) has the Workflow, and an EventSource and a trigger for incidents that Grafana
  declares.
- [`pager/`](pager) is a small MCP server with one tool, `page`. It reaches a team through PagerDuty, Grafana or a
  phone call from Twilio.

**Keep your alerts' own paging.** This starts when someone declares an incident. It doesn't watch alerts.

## In the thread

| You write | What happens |
|---|---|
| `@kworkflow incident <what is wrong>` in the channel | A run starts, and pages the team `oncall`. With a question mark, quotes or parentheses in it, you confirm a card first. |
| A question, or "restart checkout" | The responder answers, or asks for approval of the change |
| "page the database team" | The responder pages that team |
| Approve on "Is the incident over?" | The responder opens an issue with the draft postmortem |

After 3 days without an answer to that question, the run writes the postmortem anyway.

## Fill in

- `YOUR-ORG/YOUR-REPO`, for the postmortems.
- The groups. `engineering` can declare an incident and write in the thread. `oncall` approves changes and closes the
  incident.
- In kworkflow's Helm values, the Slack channel for these runs under `slack.channels`.
- A [`Person`](https://github.com/kworkflow-dev/kworkflow/tree/main/examples/people) for everyone who writes or
  approves in Slack, with their Slack account and groups.

Apply `incident.yaml` in the namespace of the agents, which is `kagent` in `pager.yaml`.

## Agents

| Agent | Tools |
|---|---|
| `pager` | `page`. It is in [`pager/pager.yaml`](pager/pager.yaml). |
| `responder` | Read tools for the cluster, logs, metrics and deploys, and `page`. Tools that change something go in a binding of their own with `requireApproval: true`. Without that setting, nobody approves the change. It also opens the issue with the postmortem. |

kworkflow's [`alert-remediation`](https://github.com/kworkflow-dev/kworkflow/tree/main/examples/alert-remediation)
shows the read and approval bindings.

## Paging

Each team has one service. Write them to `teams.json`:

```json
{
  "oncall": {"pagerduty": "<integration key>"},
  "database": {"grafana": "<integration URL>"},
  "backup": {"twilio": ["+15550100", "+15550101"]}
}
```

| Service | What to create | What it does |
|---|---|---|
| PagerDuty | An Events API v2 integration on a service. For an EU account, set `PAGERDUTY_URL`. | Your schedules and escalations apply. |
| Grafana | A Formatted Webhook integration in Grafana Cloud IRM. OnCall used the same format. Its open source version was [archived in 2026](https://github.com/grafana/oncall). | Your schedules and escalations apply. |
| Twilio | An API key and a phone number | Calls every number in the list at the same time, and reads the summary out twice. After a network failure it may call a number again. It has no schedule and no escalation, and can't tell whether someone answered. |

1. Try each team from your machine. **This pages real people.**

   ```sh
   pip install -r pager/requirements.txt
   PAGER_TEAMS=teams.json python pager/pager.py oncall "Test page, please ignore"
   ```

2. Build the image from `pager/`, push it, and put its name in `pager.yaml`.
3. Create the Secret with the teams, and for Twilio the one with the login:

   ```sh
   kubectl -n kagent create secret generic pager-teams --from-file=teams.json
   kubectl -n kagent create secret generic pager-twilio --from-literal=TWILIO_ACCOUNT_SID=... \
     --from-literal=TWILIO_API_KEY=... --from-literal=TWILIO_API_SECRET=... --from-literal=TWILIO_FROM=...
   ```

4. Name a Harness in `pager.yaml` and apply it.

A team is paged once in 5 minutes for the same incident ID, so an agent that repeats itself doesn't ring everybody
again. When some calls fail, a second try calls only those numbers. The agent chooses a team by name and never sees a key or a phone number. People close the page in
PagerDuty or Grafana themselves.

## Incidents that Grafana declares

Create the Secret with the token that Grafana sends:

```sh
kubectl -n kagent create secret generic incidents-hook --from-literal=current="$(openssl rand -hex 32)"
kubectl -n kagent annotate secret incidents-hook kworkflow.dev/event-sources=incidents
```

Then add an outgoing webhook in Grafana IRM with the trigger type "Incident declared":

- **URL:** `https://<kworkflow>/v1/events/<namespace>/incidents`. Grafana must be able to reach it.
- **Header:** `Authorization: Bearer <the value of current in the Secret incidents-hook>`
- **Body:**

  ```
  {
    "specversion": "1.0",
    "id": {{ incident.incidentID | tojson() }},
    "source": "grafana-irm",
    "type": "incident.declared",
    "data": {"summary": {{ incident.title | tojson() }}}
  }
  ```

These runs don't page, because Grafana has done so. PagerDuty can't start a run yet
([kworkflow#444](https://github.com/kworkflow-dev/kworkflow/issues/444)). Until it can, declare the incident in
Slack.

## Limits

- It compiles with kworkflow 0.39.0-alpha.15. On 0.39.0-alpha.13, 8 paths ran in kworkflow's test environment with
  fake agents. The pager's own test runs it against fake paging services: `python pager/test_pager.py`. No real
  incident, agent, cluster or paging service has used any of it, and nobody has built the image.
- An agent makes the page, so it needs the model. A step that calls a tool without one is
  [kworkflow#306](https://github.com/kworkflow-dev/kworkflow/issues/306).
- A run takes 200 messages. After that, the thread says that it takes no more, and people can still close the
  incident.
- An incident declared in both Slack and Grafana gets two runs.
- When the pager, the first investigation or the write-up fails, the run fails and the thread says so.
