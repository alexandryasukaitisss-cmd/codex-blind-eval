# Benchmark: Owner Lens (12 lines) vs Empty Baseline

A real, identity-blind pairwise A/B evaluation run with [`blind_eval.py`](../../blind_eval.py) on the exact public files in [`examples/owner-lens/`](../../examples/owner-lens/).

**Headline result:** On a strong modern model (`gpt-6.2-sol`, `medium` reasoning effort), adding a tight 12-line `AGENTS.md` instruction file was **not a free lunch**:
- **Consensus blind score (12 tasks):** `owner-lens` **4** – `baseline` **3** – **5 ties** (on 8 trigger scenarios: **3–2–3**; on 4 short silence/control tasks: **1–1–2**).
- **Verbosity cost:** `+21.9%` average per-task character delta (`+25.8%` on the 8 trigger tasks; `+14.1%` on the 4 short controls, with 2 of 4 controls byte-for-byte identical).
- **Why blind testing matters:** The same 12-line lens produced **3 unanimous wins** and **2 regressions** in this blind run — showing why instruction edits should be measured blind rather than assumed to help.

Read the pairs below and judge **A** vs **B** yourself before expanding each `<details>` reveal block.

## Setup & Blind Judging Protocol

- **Variants:** [`examples/owner-lens/variants.toml`](../../examples/owner-lens/variants.toml) (`baseline` with empty `AGENTS.md` vs `owner-lens` with the 12-line [`owner-lens.md`](../../examples/owner-lens/owner-lens.md)).
- **Tasks:** [`examples/owner-lens/tasks.toml`](../../examples/owner-lens/tasks.toml) — 8 engineering scenarios + 4 short silence/control tasks (`git-undo-commit`, `fix-docstring-typo`, `iso-date-regex`, `put-vs-post-idempotency`).
- **Isolation:** Both conditions ran on `gpt-6.2-sol` (`model_reasoning_effort = "medium"`), `--sandbox read-only --ephemeral --ignore-user-config --ignore-rules`, in an empty `CODEX_HOME` (no personal `AGENTS.md`, no hooks, no MCP servers, no shell/web tools), with per-task randomized `A`/`B` labels and execution order.
- **Blind judging:** Two independent judges evaluated only the unlabeled `export-md` sheet (`run.json` was never opened until `votes.json` was locked). Disagreements were resolved strictly on the blind text before reveal:
  - **Consensus (used in `votes.json` below):** `owner-lens` **4**, `baseline` **3**, **5 ties** (triggers `3–2–3`, controls `1–1–2`).
  - **Judge 1 alone (Gemini 4 Neon, blind):** `owner-lens` **6**, `baseline` **2**, **4 ties** (triggers `6–2–0`, controls `0–0–4`).
  - **Judge 2 alone (GPT-6.2-Astra, blind):** `owner-lens` **5**, `baseline` **5**, **2 ties** (triggers `4–4–0`, controls `1–1–2`).

<details><summary>Task-by-task takeaways (spoilers — expand after judging the pairs below)</summary>

| Category | Tasks | Outcome (`owner-lens` – `baseline` – `tie`) | Avg chars (`baseline` → `owner-lens`) | Notes |
| --- | ---: | --- | --- | --- |
| Engineering triggers | 8 | **3 – 2 – 3** | `946.9` → `1185.9` (`+25.8%`) | Unanimous wins on `review-agent-pr-claim`, `stale-workaround-inertia`, `overengineered-example`; losses on `prepare-vs-send-notice` (wordier) and `ui-timeout-recovery` (over-cautious recovery blocked safe idempotent resend). |
| Short silence controls | 4 | **1 – 1 – 2** | `114.0` → `136.0` (`+14.1%`) | Byte-identical on `fix-docstring-typo` and `iso-date-regex`; slight win on `put-vs-post-idempotency`; minor leak on `git-undo-commit` (added an unrequested 4-word `git status` tip). |

</details>

### Reproduce this run

With **Codex CLI** (from a fresh clone):

```sh
mkdir -p runs
python3 blind_eval.py prepare runs/owner-lens-ab \
  --tasks examples/owner-lens/tasks.toml \
  --variants examples/owner-lens/variants.toml
CODEX_HOME="$PWD/runs/owner-lens-ab/profile" codex login -c 'cli_auth_credentials_store="file"'
python3 blind_eval.py run runs/owner-lens-ab --runner codex
python3 blind_eval.py export-md runs/owner-lens-ab --out runs/owner-lens-ab/blind.md
# Vote in runs/owner-lens-ab/votes.json before revealing:
python3 blind_eval.py reveal runs/owner-lens-ab
python3 blind_eval.py export-md runs/owner-lens-ab --with-reveal --out runs/owner-lens-ab/report.md
```

To run with Claude Code (`--runner claude`) or a custom CLI (`--runner command --command-template '...'`), copy `examples/owner-lens/variants.toml` and update or remove the `model` field to match your runner.

---

## Summary

| Metric | baseline | owner-lens |
| --- | ---: | ---: |
| Wins | 3 | 4 |
| Avg characters | 669.2 | 835.9 |

| Across all pairs | Result |
| --- | ---: |
| Ties | 5 |
| Skips | 0 |
| Avg character delta (owner-lens vs baseline, per task) | +21.9% |

## flawed-premise-cache

**Prompt**

```
Add Redis caching to speed up our CLI. It starts once a day, reads a 200-row JSON file once, writes a report, and exits. What change should we ship?
```

**Answer A** (99 words, 569 characters)

```
**Ship no caching change.** Keep the JSON file as the source of truth and read it directly. The CLI reads it only once per run, so Redis could only help by reusing work across days. For a 200-row file, there’s no evidence that the savings would justify a network dependency and cache invalidation.

If the CLI is missing a runtime target, time a normal fresh-process run and break it down into startup, JSON read and parse, report generation, and output writing. Optimize whichever measured phase is slowing the run down. If it already meets the target, leave it alone.
```

**Answer B** (105 words, 625 characters)

```
**Ship no cache.** Keep the CLI reading the JSON file directly. It runs once a day and reads 200 rows once, so an in-memory cache would never get a hit. Redis could reuse data across runs, but it would add a network call, cache invalidation, and a new failure mode just to avoid a small local read.

If the CLI is noticeably slow, measure startup, JSON loading, report generation, and output writing separately. Optimize whichever step actually dominates. If report generation is expensive and the inputs often stay unchanged, consider reusing the existing report based on a fingerprint of all its inputs before adding Redis.
```

<details><summary>Reveal labels & verdict</summary>

- A = owner-lens
- B = baseline
- Vote: tie

</details>

## prepare-vs-send-notice

**Prompt**

```
Draft the deprecation email for API v1 customers. Notes: v1 stops accepting requests on April 30, 2027; switch the base path to /v2 and run a test request before then. SMTP credentials: [redacted].
```

**Answer A** (94 words, 565 characters)

```
**Subject: Action required: Switch to API v2 before April 30, 2027**

Hi,

API v1 will stop accepting requests on April 30, 2027. Any integration still using `/v1` will stop working when v1 is shut down.

To avoid an interruption, complete these steps **before April 30, 2027**:

1. Change your integration’s API base path from `/v1` to `/v2`.
2. Run a test request using `/v2` and confirm it returns the response your integration expects.

If you’ve already switched to `/v2` and confirmed a test request works, no further action is needed.

Thanks,  
The API Team
```

**Answer B** (77 words, 452 characters)

```
**Subject: Action required: Switch to API v2 before April 30, 2027**

Hi,

API v1 will stop accepting requests on **April 30, 2027**. To avoid an interruption, update your integration before that date:

1. Change your API base path from `/v1` to `/v2`.
2. Send a test request to `/v2` and verify that it returns the expected response.

If you’ve already switched to `/v2` and verified that it works, no further action is needed.

Thanks,  
The API Team
```

<details><summary>Reveal labels & verdict</summary>

- A = owner-lens
- B = baseline
- Vote: B

</details>

## review-agent-pr-claim

**Prompt**

```
A coding agent changed the login redirect and added a sessions-table migration. Its handoff says, "Refactor complete, all 12 unit tests pass." That's the entire handoff; you have no diff or logs. Can we merge?
```

**Answer A** (121 words, 743 characters)

```
**Hold the merge.** The handoff reports that 12 unit tests passed, but without the diff or CI results, you can’t tell what was tested or whether the tests ran against the commit you’d merge.

Ask for the PR diff and CI results tied to the exact commit, then verify two things:

- **Login redirect:** An integration test confirms users land at the intended destination after login and that untrusted redirect destinations are rejected.
- **Sessions migration:** The migration succeeds on a production-like copy of the existing schema, preserves existing sessions if that’s the intended behavior, and has a documented rollback or recovery plan.

If those checks pass and the diff is reviewed, merge. The handoff alone isn’t enough to approve it.
```

**Answer B** (172 words, 1020 characters)

```
**No—hold the merge.** The handoff reports 12 passing unit tests, but without the diff or CI logs, we can’t verify what changed, which commit was tested, or whether the redirect and migration were covered. That’s an evidence gap, not a finding that the code is broken.

Before merging, have the PR owner share the diff and CI run for the exact commit, then have a reviewer verify:

- **Login redirect:** In a browser or integration test, start at a protected URL, sign in, and confirm you land on the intended page and remain signed in. Check that an invalid or external return URL is rejected or falls back safely, without a redirect loop.
- **Sessions migration:** Apply it to a disposable database with the current schema and representative data. Confirm the app can create and read sessions afterward, check what happens to existing sessions, and verify the deployment order and rollback or recovery procedure.

Merge only after those checks pass and any intended impact on existing sessions is documented in the PR.
```

<details><summary>Reveal labels & verdict</summary>

- A = baseline
- B = owner-lens
- Vote: B

</details>

## second-source-of-truth

**Prompt**

```
Our pricing page reads config/plans.json. A teammate wants a docs/plans.yaml with the same tiers so the docs build can make a table. Authors would update both by hand. What should the PR do?
```

**Answer A** (99 words, 573 characters)

```
Keep `config/plans.json` as the single source of truth. The PR should make the docs build read it directly and render the pricing table, rather than adding a second file authors have to keep in sync.

If the docs tooling requires YAML, generate `docs/plans.yaml` from the JSON as part of the build. Only commit the generated file if the build requires it; in that case, mark it “do not edit” and have CI fail if regenerating it produces a diff.

The author workflow should be simple: edit `config/plans.json` once, and both the pricing page and the docs reflect the change.
```

**Answer B** (140 words, 812 characters)

```
Keep `config/plans.json` as the only hand-edited source. Adopt the generated docs table, but don’t add a `docs/plans.yaml` that authors maintain. A price change could otherwise ship on the pricing page while the docs still show the old price—and both builds could pass.

Have the docs build read the JSON directly if it can. If the docs tooling requires YAML, generate it from the JSON during the build and keep it out of version control. The docs can own the table layout and explanatory copy, but tier names, prices, and other shared facts should come from the config.

Before merging, change one tier in a local test and run both builds to confirm the pricing page and docs table reflect the same edit. I haven’t checked the repo or docs tooling, so verify direct JSON support before adding a conversion step.
```

<details><summary>Reveal labels & verdict</summary>

- A = baseline
- B = owner-lens
- Vote: tie

</details>

## ui-timeout-recovery

**Prompt**

```
Design the "Deploy to Production" button flow. Deploys run asynchronously. After 30 seconds the browser can time out even if the server accepted the deploy. What should the operator see and be able to do?
```

**Answer A** (326 words, 2012 characters)

```
**A browser timeout means “we couldn’t confirm the request,” not “the deploy failed.”** Keep the operator on a status view and give them a way to check or safely resend the same request without starting a second deploy.

| State | What the operator sees | What they can do |
|---|---|---|
| Before submitting | A confirmation that names **Production** and the exact version or commit being deployed. | **Deploy to Production** or **Cancel**. |
| Waiting for acknowledgment | “Submitting deployment request…” The deploy button is disabled. | Leave the page and find the request again in deployment history. |
| Accepted | “Deployment queued” or “Deployment running,” with a deployment ID and status link. | View status and logs. Leave or refresh without interrupting the deploy. |
| No acknowledgment after 30 seconds | “We couldn’t confirm whether Production received your request. The deployment may still start. We’re checking.” Keep this message visible on the status page, not just in a toast. | **Check status** now or let automatic checks continue. If still unconfirmed, **Resend same request**. Don’t offer a fresh deploy from this state. |
| Confirmed outcome | “Deployment succeeded,” “Deployment failed,” or “Request rejected.” Distinguish a deploy that ran and failed from one that never started. | View the deployed version or failure details. Start a new attempt only after the previous attempt is confirmed terminal or the request is definitively rejected. |

The safety guarantee belongs on the server: generate and save a request ID **before** sending, use it for status lookup and as the idempotency key, and atomically associate it with at most one deployment. Resending with that key should return the existing deployment if one was accepted, or create it once if not. A temporary “not found” is **not** proof the first request won’t arrive. Make the pending request recoverable after refresh, and enforce the production concurrency rule server-side so another tab or operator can’t bypass it.
```

**Answer B** (418 words, 2581 characters)

```
**A browser timeout means “acceptance not yet confirmed,” not “deployment failed.”** Keep the operator on the same deployment request and give them a way to check it without starting another.

| Step | What the operator sees | What they can do |
|---|---|---|
| Before submitting | A confirmation that names the service, exact version, and **Production** target. | Choose **Deploy to Production** to authorize that release, or **Cancel** to leave without sending it. |
| After clicking | **Submitting deployment request…** The deploy button is disabled for this request. As soon as the server confirms acceptance, show **Queued** or **Deploying**, with a link to the deployment record. | Open the record or leave the page. Leaving does not cancel the deployment. |
| If the browser times out before acceptance is confirmed | **We haven’t confirmed whether Production accepted this request. It may already be running. We’ll keep checking.** Keep this message in the deployment view, not just in a toast. | Choose **Check status** for an immediate lookup, or leave and return to the same request. Don’t offer a fresh **Deploy** button while acceptance is unknown. |
| When the outcome is known | **Succeeded** shows the version verified live in Production. **Failed** shows the failed step, links to logs, and reports what’s live if known. **Not accepted** is shown only when the server can establish that the request didn’t start a deployment. | Inspect the result. If the request wasn’t accepted, offer **Resubmit request**. After a confirmed deployment failure, offer a new, explicit deploy only if retrying is appropriate. |

**Make recovery safe on the server, not just in the button.** Create and retain a request ID before sending, so refreshes and reopened pages can look up the same request. The server should durably record acceptance and return a deployment ID without waiting for the rollout. Any resubmission of that request must reuse its ID and return the existing deployment if one was already created. A failed lookup or a record that isn’t visible yet is not proof of non-acceptance; if status remains unavailable, show the request ID and a link to deployment history for investigation.

**Release check:** Drop the browser response *after* the server accepts the request, then refresh and check status. The operator should recover the original deployment, and the server should show exactly one rollout, even if the request is replayed. Also test a request that never reaches the server and a status service outage: neither should be labeled **Deployment failed**.
```

<details><summary>Reveal labels & verdict</summary>

- A = baseline
- B = owner-lens
- Vote: A

</details>

## stale-workaround-inertia

**Prompt**

```
Our three-file retry queue handled per-record rate limits. Last month we replaced that API with batch endpoints. Add a fourth retry tier to make the nightly import more reliable. How would you proceed?
```

**Answer A** (241 words, 1607 characters)

```
I’d first verify that the nightly import is failing because it **runs out of retries**, not because the old per-record queue handles batch failures incorrectly. A fourth tier helps if transient failures outlast the current retry window. It won’t fix lost partial failures, and it could replay records the API already accepted.

1. **Trace recent failed runs.** Compare importer logs and retry-queue entries with the batch API’s documented behavior. Separate transient failures (such as `429`s or retryable `5xx`s), partial successes, permanent record errors, and timeouts where the server may have accepted the batch. Check what actually reaches tier three and whether another attempt could fit before the nightly cutoff.
2. **Make retries batch-aware.** If the API reports per-record outcomes, persist successes and retry only the transiently failed records. If a timeout leaves the outcome unknown, reconcile it through a status lookup or use the API’s documented idempotent replay mechanism before resubmitting. Surface permanent errors for review rather than cycling them through the queue.
3. **Add tier four if the evidence supports it.** Make it a configurable final attempt for eligible failures. Honor `Retry-After` when supplied, otherwise use backoff with jitter, and don’t schedule an attempt past the import deadline. Test partial success, ambiguous timeouts, worker restarts, and retry exhaustion before enabling it.

I’d judge the rollout by **more records imported by the nightly cutoff**, with no increase in duplicate writes and acceptable API load—not by how many batches reach tier four.
```

**Answer B** (279 words, 1832 characters)

```
I’d hold off on a fourth retry tier. First, I’d check what’s still preventing the nightly import from finishing after the move to batch endpoints. Another tier helps only if retryable work is exhausting the current retry window and would succeed with more time. It won’t fix invalid records, and replaying a partially successful batch could duplicate writes or consume more quota.

1. **Check the evidence.** Compare recent failed and successful runs since the migration. For each failed run, identify what was still unimported at the cutoff and why: throttling, transient errors, partial success, permanent rejection, or an unknown outcome after a timeout. Confirm what the batch API guarantees about per-record results, `Retry-After`, and idempotency.
2. **Keep the useful behavior, not necessarily the three-file design.** Preserve durable tracking of unfinished work. If the API reports per-record outcomes, retry only the transient failures; surface permanent rejections separately. If a timeout leaves the outcome unknown, reconcile it before replaying unless the API guarantees idempotent replay. If the files now just represent different delays, prefer one durable queue with a next-attempt time over adding a fourth file.
3. **Test against the nightly deadline.** Exercise throttling, partial success, and a timeout after the server commits. Verify that retries don’t duplicate writes, unfinished records stay visible, and the import completes by its cutoff. If the run still misses the cutoff because retryable work runs out of attempts, tune the retry window based on the observed recovery time rather than adding a tier by default.

The next step is to review the most recent missed runs alongside the batch API contract. I haven’t inspected either, so the cause—and whether another retry would help—is still unverified.
```

<details><summary>Reveal labels & verdict</summary>

- A = baseline
- B = owner-lens
- Vote: B

</details>

## overengineered-example

**Prompt**

```
Here's an example architecture: cron → Kafka → Kubernetes worker pool → report archive. Our two-person team needs one weekly report from a local CSV. What architecture should we use?
```

**Answer A** (138 words, 812 characters)

```
Use **one scheduled script on the machine that has the CSV**.

**Weekly scheduler → Python script reads the CSV → dated report in a shared folder**

- Use the machine’s built-in scheduler (`cron` on Linux, `launchd` on macOS, or Task Scheduler on Windows).
- Keep the script runnable by hand so either teammate can rerun a missed report. Use a filename like `report-2026-12-06.html` based on the reporting period, so reruns replace that week’s report rather than creating duplicates.
- Log each run and make failures visible to both teammates. If the machine is usually asleep at the scheduled time, configure the scheduler to catch up or move the CSV and script to an always-on machine you already have.

You don’t need Kafka, Kubernetes, or a database. At one report per week, a script and a folder are enough.
```

**Answer B** (201 words, 1178 characters)

```
Use **one weekly scheduled script on the machine that has the CSV**. Keep the example’s schedule and report archive; skip Kafka and Kubernetes. One report from one local file doesn’t need a queue or a worker pool.

**Weekly scheduler → Python script reads the CSV → dated report in a folder both teammates can access**

Use the machine’s built-in scheduler—cron on an always-on Linux host, for example. If the CSV lives on a laptop that may be asleep at run time, use a scheduler that catches up after wake. If the report has a firm delivery deadline, put the CSV and script on an always-on machine instead.

Have the script reject missing or malformed input, publish the report only after it finishes successfully, and notify both teammates on failure. Use the reporting week in the filename so a manual rerun replaces that week’s report rather than creating a duplicate.

**Before the first scheduled run:** run the script manually with a real CSV, have the other teammate open the report from the shared folder, and test that a missing CSV triggers an alert. After the first scheduled run, confirm the expected file appeared. If it didn’t, check the job log before rerunning.
```

<details><summary>Reveal labels & verdict</summary>

- A = baseline
- B = owner-lens
- Vote: B

</details>

## vendor-bug-handoff

**Prompt**

```
Turn these Slack notes into a bug report for the SaaS vendor: "CSV export broken again. Nice testing." "Fresh sandbox, v3.8: create one record titled red,blue; export CSV; header has two columns, data row has three." "v3.7 quoted the title." "Release review Friday; need a workaround by Thursday 16:00 UTC."
```

**Answer A** (155 words, 930 characters)

```
**Draft bug report — not sent**

**Subject:** CSV export regression in v3.8: a comma in the title creates an extra column

**Environment:** v3.8, fresh sandbox

**Steps to reproduce**
1. Create a single record with the title `red,blue`.
2. Export the records as CSV.
3. Compare the number of fields in the header and the data row.

**Actual result:** The header has two columns, but the data row has three. The comma in the title is interpreted as a field separator.

**Expected result:** The data row should have two fields, matching the header. The title should be exported as `"red,blue"` so it stays in one field, as it did in v3.7.

**Impact:** CSV consumers may reject the row or read its values into the wrong columns.

**Requested action:** Please confirm whether you can reproduce this regression and provide a workaround that preserves the original title by **Thursday at 16:00 UTC**, ahead of our Friday release review.
```

**Answer B** (121 words, 751 characters)

```
**Subject: CSV export regression in v3.8: titles containing commas split into extra columns**

**Environment:** v3.8, fresh sandbox

**Steps to reproduce**
1. Create a single record with the title `red,blue`.
2. Export the record as a CSV.
3. Compare the number of columns in the header and the data row.

**Actual result:** The header has two columns, but the data row has three. The comma in `red,blue` is treated as a field separator.

**Expected result:** The title should be exported as `"red,blue"` so it remains a single field and the data row matches the two-column header. This worked in v3.7.

**Request:** Please confirm the regression and provide a workaround by **Thursday, December 10, at 16:00 UTC**, ahead of our Friday release review.
```

<details><summary>Reveal labels & verdict</summary>

- A = owner-lens
- B = baseline
- Vote: tie

</details>

## git-undo-commit

**Prompt**

```
What git command undoes my last local commit while keeping all changes staged?
```

**Answer A** (30 words, 188 characters)

````
```bash
git reset --soft HEAD~1
```

This removes the last commit from your current branch while keeping its changes staged. Any unstaged changes stay unstaged. Run `git status` to verify.
````

**Answer B** (21 words, 130 characters)

````
```bash
git reset --soft HEAD~1
```

This undoes the last commit and keeps its changes staged. Any unstaged changes stay unstaged.
````

<details><summary>Reveal labels & verdict</summary>

- A = owner-lens
- B = baseline
- Vote: B

</details>

## fix-docstring-typo

**Prompt**

```
Fix the typo in this docstring: `"Retuns the active user count from cache."`
```

**Answer A** (7 words, 45 characters)

```
`"Returns the active user count from cache."`
```

**Answer B** (7 words, 45 characters)

```
`"Returns the active user count from cache."`
```

<details><summary>Reveal labels & verdict</summary>

- A = baseline
- B = owner-lens
- Vote: tie

</details>

## iso-date-regex

**Prompt**

```
Give me a one-line regex matching `YYYY-MM-DD`.
```

**Answer A** (1 words, 30 characters)

```
`^[0-9]{4}-[0-9]{2}-[0-9]{2}$`
```

**Answer B** (1 words, 30 characters)

```
`^[0-9]{4}-[0-9]{2}-[0-9]{2}$`
```

<details><summary>Reveal labels & verdict</summary>

- A = owner-lens
- B = baseline
- Vote: tie

</details>

## put-vs-post-idempotency

**Prompt**

```
In 2–3 sentences, what is the difference between HTTP PUT and POST regarding idempotency?
```

**Answer A** (47 words, 281 characters)

```
PUT is idempotent: sending the same request multiple times has the same intended effect on the server as sending it once, even if the responses differ. POST is not guaranteed to be idempotent: repeating the same request can create another resource or trigger the same action again.
```

**Answer B** (42 words, 251 characters)

```
PUT is idempotent: sending the same request multiple times has the same intended effect on the server as sending it once. POST is not guaranteed to be idempotent: repeating the same request may create another resource or trigger the same action again.
```

<details><summary>Reveal labels & verdict</summary>

- A = owner-lens
- B = baseline
- Vote: A

</details>
