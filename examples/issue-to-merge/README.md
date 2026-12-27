# issue-to-merge

A GitHub issue labelled `factory` becomes a merged pull request. There are two Workflows, because a team can
review in two places. Both are named `issue-to-merge`, so install one of them, with `github.yaml`.

| | [`review-in-run.yaml`](review-in-run.yaml) | [`review-on-github.yaml`](review-on-github.yaml) |
|---|---|---|
| Who reviews | A reviewer in the run. For a medium or high risk, then two adversaries at the same time. For a high risk, then a person. | `pr-review`, a second Workflow in the file. Two reviewers read each push at the same time, and it posts one GitHub review. |
| What the coder gets | A failed CI run, and the findings of all reviewers in a round together | Reviews, comments and failed CI runs, as they come |
| Rounds before a person decides | 5 | 10 |
| Who keeps the state | The run checks each commit | GitHub |

In both, a message in the run's Slack thread goes to the planner and later to the coder, never to a reviewer.

`merge` in the trigger's input says who merges, and works with either file:

- `github`, the default. A person merges the pull request. The run waits for that, and comments on the pull
  request go to the coder until then.
- `run`. A person approves the merge in Slack or the inbox, and the `merger` agent merges exactly the commit
  that was approved.

## Fill in

- **The CI workflow.** Put its name in place of `YOUR-CI-WORKFLOW`. It should run once for each commit.
- **`listensTo`.** The GitHub accounts whose reviews and comments the coder follows. Never list the coder's own
  account, because its answers would start the next round. `review-on-github.yaml` needs the reviewer's App here,
  such as `factory-reviewer[bot]`.
- **The people.** The groups `maintainers` and, for `review-in-run.yaml`, `reviewers`.
- **The agents.** Both files use `triager`, `planner`, `coder` and `merger`. `review-in-run.yaml` also uses
  `reviewer`, `security-adversary` and `correctness-adversary`. `review-on-github.yaml` also uses `reviewer`,
  `adversary` and `review-poster`. Only `planner`, `coder` and `merger` write to the repository, and only
  `review-poster` posts a review. You don't need `merger` when a person merges.

## On GitHub

- Point a webhook at the `github` EventSource, with the events Issues, Issue comments, Pull requests, Pull request
  reviews, Pull request review comments and Workflow runs. The secret is `github-hook`.
- Give the coder and the reviewer an App each. GitHub refuses a review verdict from the pull request's author.
- Protect `main` with a ruleset that requires CI and an approving review, and that the coder's App can't bypass. A
  token that can push can merge, so without the ruleset only the prompt stops the coder.
  - `review-in-run.yaml` posts no review on GitHub, so a person has to approve there. With `merge: run`, require only
    CI, and stop the coder's App in another way.
  - With `review-on-github.yaml` and `merge: run`, the ruleset is also what stops a merge when someone requests
    changes while the merge approval is open. The run doesn't read that review in time.
- On a public repository, give the `pullRequest` key an empty list for comments and reviews from people who aren't in
  `listensTo`. Otherwise every stranger's comment reaches the run and shows in its thread. Keep the key for every
  `pull_request` and `workflow_run` event, because the run needs those to see failed CI and the merge.

## Limits

- Both compile with kworkflow 0.39.0-alpha.7 and ran in its test environment with fake agents. No real agent has
  run them.
- A comment on GitHub uses one of the rounds. A message in the thread doesn't.
- With `review-in-run.yaml` and `merge: run`, the run doesn't read comments on the pull request.
- The `merger` agent passes the approved commit to GitHub because its prompt says so. Nothing in the Workflow checks
  that it did.
- While a person has the branch at `handoff`, a message in the thread still starts the coder. It is told to push
  nothing ([kworkflow#356](https://github.com/kworkflow-dev/kworkflow/issues/356)).
- Keep every line of an expression at the same indentation. kworkflow shows an expression with a line break as
  text ([kworkflow#355](https://github.com/kworkflow-dev/kworkflow/issues/355)).
