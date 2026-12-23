# Drift alerts in GitHub Actions

This GitHub Action (`adudley78/credenzo/team`) tells your team when an MCP
server, or one of its tools, changed without review. It runs
`credenzo lock --verify` and, when the check fails, it opens an issue and
sends a message to a webhook.

The action is free for every repository, public or private, under Apache 2.0.

## Set it up

1. Write the lock and commit it ([lock.md](lock.md)):

   ```bash
   credenzo lock
   git add mcp-lock.json && git commit -m "Lock approved MCP servers"
   ```

2. Add the workflow:

   ```yaml
   # .github/workflows/mcp-lock.yml
   name: MCP lock
   on:
     push:
       branches: [main]
     pull_request:
     schedule:
       - cron: "17 6 * * *"

   permissions:
     contents: read
     issues: write

   jobs:
     lock:
       runs-on: ubuntu-latest
       steps:
         - uses: actions/checkout@v4
         - uses: adudley78/credenzo/setup-action@v0.38.0
         - uses: adudley78/credenzo/team@v0.38.0
           with:
             alert-webhook: ${{ secrets.MCP_ALERT_WEBHOOK }}
   ```

   `alert-webhook` is optional. A Slack incoming webhook accepts the message.
   The same workflow with every action pinned to a commit is in
   [`examples/github-actions/team-drift-alerts.yml`](../examples/github-actions/team-drift-alerts.yml).

## When an alert is sent

| Run | The step | The alert |
|---|---|---|
| Push, schedule or manual run (`workflow_dispatch`) on the default branch | Fails on drift | One issue, and one webhook message for each new set of findings |
| Push or manual run on another branch, or a push of a tag | Fails on drift | None. The failed check is in front of the person who pushed. |
| Each other event: a pull request, a review, a comment, `workflow_run`, `repository_dispatch`, a release | Fails on drift | None. On these events the files that were checked can come from a pull request. |
| The same check passes again on the default branch | Passes | The issue is closed |

The action keeps one open issue for each check, titled "MCP lock drift". A
check is a workflow, a job, a `path` and the `connect` and `resolve` inputs.
So a scheduled check with `connect` and a check on each push have one issue
each, and a check that passes does not close the issue of the other check.
The action changes the issue when the findings change. The same drift on the
next scheduled run sends nothing new.

The action reads an issue as its own only when the issue was written by the
account of its token (`github-actions[bot]` for the workflow token), or by a
bot account and has the label `credenzo-lock-drift`. An issue that another
person opens is not read, whatever its text.

## A server that changes its tools with no commit

A server can list a new tool tomorrow with no change in your repository. A
check on pull requests does not see that. A scheduled check with `connect`
does: it starts each locked server and compares its tools with the digests in
the lock.

```yaml
      - uses: actions/setup-python@v5
        with:
          python-version: "3.12"
      - run: pip install 'credenzo[mcp]'
      - uses: adudley78/credenzo/team@v0.38.0
        with:
          connect: "true"
        env:
          API_KEY: ${{ secrets.API_KEY }}
```

Record the tools first with `credenzo lock --connect`. The release binary
cannot connect, so this job installs the package. `connect` runs the servers
that the lock approves; read "Tool definitions" in [lock.md](lock.md) before
you turn it on.

A server that takes its key from `${API_KEY}` in `.mcp.json` gets the value
from the job's `env:`, as it does from your shell in Claude Code
(`lock --verify --connect --expand-env`; credenzo 0.37.0 or later). Put each
key in a secret. Only the servers that the lock approves, with no `LOCK-001`
drift, are started ([what is not drift](lock.md#keys-from-the-environment---expand-env)).
The action removes its own token and webhook URL from the
environment of the check. A started server runs as the same user as the job,
so do not count on that as a wall against a server. Set `expand-env: "false"`
to give each server the text `${API_KEY}` instead.

Run `connect` on `push`, `schedule` or `workflow_dispatch`. Never run it on
`pull_request_target`: there the job has your secrets, and a pull request
from a fork can change the lock and the config that say which servers start.
On `pull_request` from a fork, GitHub gives the job no secrets, unless the
repository turns on "Send secrets to workflows from fork pull requests"; then
treat `pull_request` like `pull_request_target`.

## Inputs and outputs

| Input | Default | Meaning |
|---|---|---|
| `path` | `.` | Project root that holds `mcp-lock.json` |
| `connect` | `false` | Also compare each server's live tools (`lock --verify --connect`) |
| `expand-env` | `true` | With `connect`: fill `${VAR}` in each locked server's launch from the job environment (`--expand-env`) |
| `resolve` | `false` | Also compare floating package versions with the registry (`--resolve`) |
| `alert-issue` | `true` | Keep the drift issue. Needs `issues: write`. |
| `alert-webhook` | none | HTTPS URL that gets `{"text": "..."}` |
| `fail-on-drift` | `true` | Fail the step on drift |
| `github-token` | the workflow token | Token for the issue |

| Output | Meaning |
|---|---|
| `drift` | `true` when the check did not pass |
| `alert` | What the action did about alerts in this run: `opened`, `updated`, `same`, `closed`, `none`, `failed`, `off`, `not on this event` or `not on this branch`, and the result of the webhook |

## What an alert holds

An alert holds finding IDs, severities, server names, tool names, the name of
the check and the link to the run:

```text
MCP lock drift in `acme/app`.

- LOCK-002 (HIGH) `notes`: server is not in the lock
- LOCK-006 (HIGH) `files` tool `delete_all`: tool added
- not verified (entry): `search`

Check: workflow `MCP?lock`, job `lock`, with connect.

Run: https://github.com/acme/app/actions/runs/123
```

A "not verified" line names a server that the check could not compare, for
example a server that did not start. The alert does not hold the reason; the
run log does.

On each event, pull requests included, the action writes the same text to the
step summary. From 0.36.1 it also prints the text in the run
log of the failed step.

It holds no evidence text, no file path and no config content. A name is cut
to 80 characters, and each character that is not a letter, a digit or one of
`. _ / @ : + -` becomes `?`, so a name in a pull request cannot write a link
or a mention into your issue.

## What leaves the runner

- The issue, in your own repository.
- The webhook message, to the URL that you give.

Nothing is sent to the Credenzo project. The action does not report use.

## Limits

- GitHub Actions only. GitHub Enterprise Server is not tested.
- An issue is found again by a marker in its body. If you edit the marker
  out, the next run opens a second issue.
- The issue belongs to a check: the name of the workflow, the job, `path`,
  `connect` and `resolve`. When you change one of them, the old issue stays
  open; close it by hand. Two workflow files with one name, one job name and
  one `path` share an issue. The legs of a matrix share an issue.
- When the issue list cannot be read, the action writes no issue (a new one
  could be a second one). The webhook message is still sent.
- When the token cannot read or write issues (issues are off in the
  repository, or the job has no `issues: write`), the webhook message is sent
  in each run that fails. Set `alert-issue: "false"` there.
- A workflow of your own that opens issues as `github-actions[bot]` from text
  that a stranger wrote can write the marker. Do not let such a workflow copy
  HTML comments.
- Use the workflow token or the token of a user for `github-token`. With the
  token of another GitHub App, the action finds its issue again only when
  the issue has the label `credenzo-lock-drift`.
- A server that does not start in a `connect` run is "not verified". That
  opens the issue, and the next run that passes closes it. A server that
  fails now and then gives an issue now and then. When the reason is a
  variable that is not set, the run log has a warning that names the server
  and the variable (`did not start: not set: NAME`): add `NAME` to the job's
  `env:`. The issue and the webhook message name the server only.
- A tool that writes the date of the day into its text is not drift, when
  the lock was written with Credenzo 0.36.0 or later
  ([lock.md](lock.md#tool-definitions---connect)). Other text that a server
  changes by itself is drift each time.
- The check gets 30 minutes. After that the action stops it and the step
  fails with exit code 2.
- The action follows no redirect.
- The webhook body is `{"text": "..."}` and nothing else.
