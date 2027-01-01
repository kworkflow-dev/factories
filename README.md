# factories

A factory takes a request, such as a GitHub issue, and has agents do the work while people decide at set points.
This repository will hold factories for software development that you can install. Each one will be a Helm chart with
the Workflows, triggers and agents for one job. They run on [kworkflow](https://github.com/kworkflow-dev/kworkflow)
and [kagent](https://github.com/kagent-dev/kagent).

**There is no chart to install yet.** Most of what is here is a plan.

## What works today

- **Issue to pull request** works, but not from this repository. It is a plain Workflow in a maintainer's own
  cluster. It has taken [an issue](https://github.com/kworkflow-dev/kworkflow/issues/238) to
  [a pull request](https://github.com/kworkflow-dev/kworkflow/pull/239) that a person merged. It moves here as
  [`request-to-pr`](https://github.com/kworkflow-dev/factories/issues/6), once kworkflow has a command that tests a Workflow.
  kworkflow's [`pull-request-feedback`](https://github.com/kworkflow-dev/kworkflow/tree/main/examples/pull-request-feedback)
  example has the same shape, and you can use it now with your own agents.
- **[The incident example](examples/incident/README.md)** is here to try. Someone declares an incident in Slack,
  and agents page people, investigate and draft the postmortem. The Workflow compiles, and its pager passes its tests
  against fake paging services. Nobody has used it with a real agent, cluster, PagerDuty, Grafana or Twilio account,
  and nobody has built the pager's image.

## Planned factories

`request-to-pr` comes first, as the [order of work](docs/design.md#order-of-work) says. Most of the others are ideas
that nobody has scheduled. Each has its design in its issue.

| Factory | What it is for |
|---|---|
| [`request-to-pr`](https://github.com/kworkflow-dev/factories/issues/6) | Takes a request to a reviewed pull request. Other factories build on it. |
| [`refactor`](https://github.com/kworkflow-dev/factories/issues/7) | Makes one change across many repositories, in waves. |
| [`ai-dlc`](https://github.com/kworkflow-dev/factories/issues/8) | Turns a conversation into an approved intent, splits it into units and builds each one. |
| [`pr-review`](https://github.com/kworkflow-dev/factories/issues/9) | Reviews pull requests that people open, and answers questions about the review. |
| [`ci`](https://github.com/kworkflow-dev/factories/issues/10) | Tells a flaky CI failure from a real one. |
| [`dependency-update`](https://github.com/kworkflow-dev/factories/issues/11) | Reviews dependency updates, and fixes what they break. |
| [`release`](https://github.com/kworkflow-dev/factories/issues/12) | Writes release notes, and rolls a release out one environment at a time. |
| [`deploy-watch`](https://github.com/kworkflow-dev/factories/issues/13) | Watches the metrics after a deploy, and proposes a revert. |
| [`incident`](https://github.com/kworkflow-dev/factories/issues/14) | Helps people through an incident. The example above is its first version. |
| [`prototype`](https://github.com/kworkflow-dev/factories/issues/2) | Puts a designer's idea in a test environment, and shares it. |
| [`app-builder`](https://github.com/kworkflow-dev/factories/issues/15) | Builds a small app from approved components, for people who aren't engineers. |
| [`swat`](https://github.com/kworkflow-dev/factories/issues/16) | Has several agents study a business problem, for a decision that a person makes. |
| [`agent-evals`](https://github.com/kworkflow-dev/factories/issues/17) | Compares models, prompts and tools on the same tasks. |

## Where to look next

- [docs/design.md](docs/design.md) says how a factory is built and what each one promises.
- [The open issues](https://github.com/kworkflow-dev/factories/issues) also hold ideas that several factories share,
  such as [a Jira start](https://github.com/kworkflow-dev/factories/issues/23) and [how much oversight a change gets](https://github.com/kworkflow-dev/factories/issues/18).
- [kworkflow's examples](https://github.com/kworkflow-dev/kworkflow/tree/main/examples) have Workflows to try today.

## License

Apache License 2.0. See [LICENSE](LICENSE).
