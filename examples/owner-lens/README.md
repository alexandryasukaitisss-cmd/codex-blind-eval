# Owner Lens Starter Kit

**Owner Lens** is a bounded pre-delivery linter for coding agents: a short instruction file (`<= 40` lines hard cap) that activates only on five high-leverage triggers and stays silent on short lookups, read-only Q&A, and typo fixes.

Instead of letting `AGENTS.md` or `CLAUDE.md` grow into a 500-line graveyard of one-off frustrations, Owner Lens enforces two constraints:
1. **Bounded size (`<= 40` lines):** adding a new rule at the cap requires replacing or deleting an existing one.
2. **Evidence gate (`>= 2` distinct sessions):** a single annoyance stays silent in the ledger; only repeated misses across independent sessions become promotion candidates, and repeated false positives become prune candidates.

## Files in this folder

| File | Purpose |
| --- | --- |
| [`owner-lens.md`](owner-lens.md) | Clean 12-line starter lens (5 triggers, silence rule, 9 actionable engineering checks including the right to object when a premise contradicts facts). |
| [`owner-lens-tally.py`](owner-lens-tally.py) | Standalone stdlib Python CLI to record coded observations (no raw chat quotes; regex-checked for common PII/secrets), track `>= 2` distinct-session candidates and prune candidates, preview unified diffs (`propose`), and atomically apply changes with SHA-256 + 40-line guards (`apply`). |
| [`tasks.toml`](tasks.toml) | 12 public evaluation tasks: 8 trigger scenarios (flawed premise, draft vs send, unverified agent handoff, duplicate source of truth, async UI timeout recovery, stale workaround inertia, overengineered example, noisy vendor bug notes) + 4 short silence/control tasks. |
| [`variants.toml`](variants.toml) | Controlled pair (`baseline` with empty instructions vs `owner-lens` with the exact contents of `owner-lens.md`), holding model and reasoning effort identical. |

See the published blind run on these exact files in [`benchmarks/owner-lens-ab/README.md`](../../benchmarks/owner-lens-ab/README.md).

## 1. Run the blind A/B benchmark yourself

With **Codex CLI** (runnable from a fresh clone):

```sh
mkdir -p runs
python3 blind_eval.py prepare runs/owner-lens-ab \
  --tasks examples/owner-lens/tasks.toml \
  --variants examples/owner-lens/variants.toml

CODEX_HOME="$PWD/runs/owner-lens-ab/profile" codex login -c 'cli_auth_credentials_store="file"'
python3 blind_eval.py run runs/owner-lens-ab --runner codex

# Export a blind reading sheet (labels hidden):
python3 blind_eval.py export-md runs/owner-lens-ab --out runs/owner-lens-ab/blind.md

# Fill in votes in runs/owner-lens-ab/votes.json (A, B, tie, or skip), then reveal:
python3 blind_eval.py reveal runs/owner-lens-ab
python3 blind_eval.py export-md runs/owner-lens-ab --with-reveal --out runs/owner-lens-ab/report.md
```

**Using Claude Code or a custom CLI instead:**
- Copy `examples/owner-lens/variants.toml`, replace `model` with your Claude model (or remove `model` to use your CLI default), and run `python3 blind_eval.py run runs/owner-lens-ab --runner claude`.
- For any other CLI, run `python3 blind_eval.py run runs/owner-lens-ab --runner command --command-template 'my-cli --system-file "{instructions_file}"'`.

## 2. Maintain your lens with `owner-lens-tally.py`

```sh
mkdir -p ~/.owner-lens
cp examples/owner-lens/owner-lens.md ~/.owner-lens/owner-lens.md

# Record a coded observation after a correction or pivot (no raw quotes):
python3 examples/owner-lens/owner-lens-tally.py record \
  --session sess-2026-01 \
  --domain arch \
  --miss second_source_of_truth \
  --action correction

# Check candidates and line budget:
python3 examples/owner-lens/owner-lens-tally.py status

# After >= 2 distinct sessions, preview a unified diff (fails below threshold unless --force):
python3 examples/owner-lens/owner-lens-tally.py propose \
  --miss second_source_of_truth \
  --new-line "- Keep one source of truth; generate derived artifacts instead of hand-syncing two files."

# Apply only after reviewing the diff (rechecks SHA-256, 40-line cap, and session gate):
python3 examples/owner-lens/owner-lens-tally.py apply
```

Set `OWNER_LENS_CANON` and `OWNER_LENS_STATE_DIR` to store the lens and ledger in custom paths.
