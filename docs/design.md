# How factories work

This page describes the design that the factories in this repository follow. No factory is built yet, so read it as a
plan. What it says about kworkflow was checked against the documentation on kworkflow's `main` branch on 2027-01-01,
after release 0.39.0-alpha.15.

## The goal

A factory turns a request into finished work, such as a merged pull request. Agents do the work. People decide at set
points, can steer a run while it works, and can take the work over.

The first factory builds kworkflow itself. Anyone should be able to install the same chart in their own cluster and
change only its settings.

A model never invents the next step of a run. It can only choose among the steps that the Workflow declares.

## How a factory is built

A factory has a start, a core and settings, and is one Helm chart.

```mermaid
flowchart LR
  issue[GitHub issue] --> core
  slack[Slack message] --> core
  jira[Jira ticket] -.-> core
  other[Another Workflow] --> core
  settings([Settings]) --> core
  core[request-to-pr] --> pr[Merged pull request]
```

### The start

A start turns an event or a person's message into the input of a core. A core can have several starts at once.

| Start | How it works in kworkflow | When |
|---|---|---|
| A GitHub issue | A `WorkflowTrigger` filters the webhook's events, such as a label on an issue, and maps them to the input. | First |
| A Slack message | The Workflow lists phrases in `allowedStarters.requests`, such as `fix issue <issue:number>`. kworkflow matches them without a model, and the run starts as the person who wrote the message. | First |
| Another Workflow | A `workflow` step starts the core and waits for its result. Both are in one namespace. | First |
| A Jira ticket | kworkflow has no source for Jira's webhooks. See [the issue](https://github.com/kworkflow-dev/factories/issues/23). | When somebody needs it |

Two starts can name the same work, such as a label and a message about one issue. The trigger and the Workflow use the
same concurrency key, so only one run is open for it.

### The core

The core is the Workflow that does the work. It reads only its input, so it doesn't know which start it has. kworkflow
enforces part of this rule: a Workflow that people, agents or other Workflows may start can't read the event that
started it.

[`request-to-pr`](https://github.com/kworkflow-dev/factories/issues/6) is the core that most factories need:

1. A planner reads the request and writes a plan.
2. A person approves the plan, asks about it or rejects it.
3. A coder writes the change and opens a pull request.
4. Reviews, comments and failed CI runs go back to the coder, which continues its conversation.
5. A person merges the pull request, and the run ends.

A bigger core calls a smaller one. [`ai-dlc`](https://github.com/kworkflow-dev/factories/issues/8) agrees on an intent with people and splits it into units.
Then it calls `request-to-pr` for each unit, in waves. [`refactor`](https://github.com/kworkflow-dev/factories/issues/7) does the same for one change in
many repositories. Neither has a coding loop of its own.

### The settings

The settings are the chart's values: the repositories, the agents and their models, who may start and approve, the
name of the CI workflow, and where people see the run.

A run gets a Slack thread by default, and people read and steer it there. A channel of its own, for a large piece of
work, comes later and only on request, because kworkflow can't open one for a run yet.

### The chart

The chart holds the Workflows, the triggers, the agents and their tools. Each Workflow is a plain file that the chart
includes unchanged, because Helm would try to read kworkflow's `${{ }}` expressions as its own. A plain file can also
be compiled and tested without Helm. Most settings reach the Workflow through its input. Some can't, such as the
groups that approve, and the first chart has to settle how those get in.

CI will render each chart and compile its Workflows with `kworkflow compile`, and then publish the chart to an OCI
registry. What several factories need, such as an agent or a network rule, moves to a shared library chart when a
second factory needs it, and not before.

## What people decide, and what agents may do

People decide:

- whether the plan is right, before anyone writes code;
- whether the change is merged;
- what happens to a run that is stuck: take it over, or end it;
- each use of a tool that the factory marks as needing approval.

People can write to a run at any time, in its Slack thread or a terminal. The factory names the agents that get
messages, so a message reaches the agent that works on the change and never a reviewer. At an approval, the agent answers and then the approval asks again. A
message is never a decision, even when it says "approved".

Agents may read the request and the repository, ask questions, write a plan, push to the work's own branch, open a
pull request and review one. An agent can't answer an approval, because kworkflow gives agents no tool for it.

An agent does influence where a run goes. A reviewer's verdict can send a change back, for example. The agent picks
one of a few named values, and the Workflow says what each value leads to.

## What every factory promises

kworkflow keeps some of these promises by itself. The rest depend on how each factory is written, so each factory needs
a test for them.

| Promise | How it is kept |
|---|---|
| A person approves every merge. | The person merges on GitHub, or approves in the run. A ruleset on the default branch stops the coder's account from merging, because an account that can push can also merge. |
| Silence never approves a plan or a merge. | kworkflow ends an unanswered approval as rejected or failed. The factory sends that to a person, and never back to the coder as if someone had asked for changes. |
| People approve exactly what gets built. | A plan is a kworkflow `document`. The approval shows one version of it, and the coder gets that version's text. A merge names one commit. |
| A run's path is fixed in advance. | The Workflow declares each step that can come next. A reply with a missing or unknown value goes to a person, or the agent gets one more try. |
| Every loop ends. | The factory caps each loop and then asks a person. kworkflow's `maxVisits` is the backstop, and fails the run. |
| Reviewers judge the change and not the author's reasons. | A reviewer has a session of its own and gets no text from the coder. |
| Agents get text from outside as data, not as instructions. | Issues and comments go in an agent's `data`. This lowers the risk of prompt injection and doesn't remove it, so the next promise matters more. |
| Each agent can reach only what its job needs. | Reviewers and planners can't push. A coder's GitHub App is installed only on the repositories it works on, and kagent's gateway adds the token, so the agent never sees it. Network rules name the hosts that each agent may call. |
| The run doesn't trust an agent's word for a fact. | Facts come from GitHub's events, such as the pull request's number and the commit that CI checked. A weak model can copy them wrong. |

One gap is known. The same person can answer two approvals in one run, because kworkflow can't yet exclude whoever
answered an earlier one ([kworkflow#125](https://github.com/kworkflow-dev/kworkflow/issues/125)). Until then, a factory
that needs two people gives the two approvals to groups that share no member.

## Order of work

1. **A test command in kworkflow.** `kworkflow test` will run a Workflow with scripted agents and events, so that a
   factory can prove its promises in CI. It doesn't exist yet.
2. **`request-to-pr`.** The Workflow that works today moves here with its tests, as the first chart. It gets the
   GitHub and Slack starts.
3. **`refactor` and `ai-dlc`.** Both call `request-to-pr` in waves, and share the Workflow that runs one wave.
4. **The others, when somebody needs them.** They have no order yet. The [README](../README.md#planned-factories) lists
   their issues.

Some ideas apply to several factories and have issues of their own:

- [how much oversight a change gets](https://github.com/kworkflow-dev/factories/issues/18)
- [taking over from an agent in a workspace](https://github.com/kworkflow-dev/factories/issues/19)
- [screenshots and recordings as proof of work](https://github.com/kworkflow-dev/factories/issues/20)
- [an agent in Slack that starts runs](https://github.com/kworkflow-dev/factories/issues/21)
- [which model each agent uses, and what it may spend](https://github.com/kworkflow-dev/factories/issues/22)
- [a Jira start](https://github.com/kworkflow-dev/factories/issues/23)
