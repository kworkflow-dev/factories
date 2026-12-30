# incident

An alert from Alertmanager starts a run. An agent looks for the cause, a person approves any change to the cluster,
and the run ends when the alert resolves. When the fix fails or the agent isn't sure, it pages the on-call person,
then a backup. An agent then writes up what happened. The [design](../../docs/design.md#the-incident-blueprint) has
every stage.

[`incident.yaml`](incident.yaml) has the EventSource, the trigger, the `incident` Workflow, and three small Workflows
that it calls, one for each agent whose failure must lead to a page.

**Keep your pager on.** This runs next to it and doesn't replace it.

## Fill in

- In the trigger: `repo`, where the write-ups go, `org`, whose pull requests may be reverted, and `namespaces`, where
  an agent may ask to change something.
- The groups `oncall` and `oncall-backup`. Everybody in both can take over.

## Agents

| Agent | Tools |
|---|---|
| `sre` | Read only: the cluster, logs, metrics and deploys |
| `operator` | Restart and scale, in a tool binding with `requireApproval: true`. Without that setting, nobody approves the change. |
| `coder` | Opens pull requests. A ruleset must stop it from merging. |
| `scribe` | Issues in `repo` |
| `pager` | Reaches people, for example through your paging service. It runs 2 minutes after a page opens, and every 2 minutes until someone answers. |
| `incident-helper` | None. It answers questions in the thread. |

kworkflow's [`alert-remediation`](https://github.com/kworkflow-dev/kworkflow/tree/main/examples/alert-remediation)
shows the read and approval bindings.

## Alertmanager

- Send notifications to the `alerts` EventSource with a webhook receiver and `send_resolved: true`. Without resolved
  events, every incident pages a person. The bearer token is in the Secret `alertmanager-hook`.
- Give alerts a `severity` label. `warning` and `critical` start a run.
- Alertmanager sends "resolved" only when the whole group has resolved, and up to one `group_interval` later. Group by
  alert and service, and keep `group_interval` well under the 15 minutes that `verify` waits.

## Limits

- It compiles with kworkflow 0.39.0-alpha.13, and 31 paths ran in kworkflow's test environment with fake agents and
  alerts. No real agent, alert or cluster has used it.
- For a very large group, of a few hundred alerts, the check of a "resolved" event can cost more than kworkflow allows.
  The run then doesn't see that the alerts resolved, and pages a person.
