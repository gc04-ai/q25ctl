# q25-provisioner — Turn-by-Turn Execution Plan for `docs/14-identity-implementation-plan-v2.md`

## How to use this file

Use this with a cheaper model in strict sequence:
1. Prompt: **"open docs/14-identity-implementation-turns-v2.md and implement turn 1"**
2. Then do turn 2, turn 3, etc.
3. Do **not** skip turns.
4. Each turn includes:
   - exact scope
   - exact files to modify
   - exact acceptance checks
   - exact commit message

---

## Guardrails for every turn

- Never commit keybox material to git.
- No IMEI/NVRAM/modem-write logic.
- All destructive operations must require explicit flags.
- Commands must be idempotent where possible.
- Any manual/UI steps must be surfaced as operator checklists (not hidden).

---

## Turn 1 — Artifact inventory + checksums + data model

### Objective
Implement Phase 1.1 from v2 plan: normalize ben-fix artifact inventory from `analysis/ben-fix/` with checksum tracking.

### Files
- Create: `q25ctl/attestation_artifacts.py`
- Create: `tests/test_attestation_artifacts.py`
- If needed: `q25ctl/__init__.py` (export helper)

### Required implementation
- Define a canonical artifact manifest with required/optional entries:
  - busybox-ndk
  - zygisknext
  - pif
  - tricky_store
  - tricky_addon
  - playcurlnext (optional)
- Implement:
  - artifact path discovery rooted at `analysis/ben-fix/`
  - sha256 calculation
  - validation routine returning structured pass/fail + missing items
- Return machine-readable schema (dict/dataclass) usable by CLI.

### Acceptance checks
- `pytest -q tests/test_attestation_artifacts.py`
- Add a short fixture-based test proving missing artifact reporting.

### Commit message
`feat(attestation): add ben-fix artifact inventory and checksum validation`

---

## Turn 2 — Preflight framework (BusyBox, conflicts, environment)

### Objective
Implement Phase 1.4 + safety constraints (BusyBox dependency check + conflict detection + fail-fast diagnostics).

### Files
- Create: `q25ctl/attestation_preflight.py`
- Create/Update: `tests/test_attestation_preflight.py`

### Required implementation
- Preflight checks must include:
  - BusyBox availability (or planned install artifact present)
  - conflicting module detection (configurable blocklist/denylist)
  - required commands presence for target adb workflow
- Return actionable remediation hints (structured, user-facing).
- Provide a single entry point `run_attestation_preflight(mode, ...)`.

### Acceptance checks
- `pytest -q tests/test_attestation_preflight.py`

### Commit message
`feat(attestation): add preflight checks for busybox and module conflicts`

---

## Turn 3 — CLI namespace + command skeletons

### Objective
Create `q25ctl attestation` namespace with subcommands and mode switch.

### Files
- Update: `q25ctl/cli.py`
- Create: `q25ctl/attestation.py`
- Update/Create: `tests/test_attestation_cli.py`

### Required implementation
Add command surfaces exactly:
- `q25ctl attestation deploy --mode baseline|ben-fix --keybox <path> [--enable-playcurlnext]`
- `q25ctl attestation assist --mode ben-fix`
- `q25ctl attestation verify --mode baseline|ben-fix`
- `q25ctl attestation rollback --id <deployment-id>`

Behavior for this turn:
- wire arguments
- validate enums/required flags
- call placeholder handlers with TODO stubs

### Acceptance checks
- `pytest -q tests/test_attestation_cli.py`
- `q25ctl attestation --help`
- `q25ctl attestation deploy --help`

### Commit message
`feat(cli): add q25ctl attestation command group and mode-based subcommands`

---

## Turn 4 — Deploy pipeline core (ordered, idempotent, rollback metadata)

### Objective
Implement Phase 1.2 + 1.3: strict install ordering + idempotent deploy + rollback records.

### Files
- Update: `q25ctl/attestation.py`
- Create: `q25ctl/attestation_state.py`
- Create/Update: `tests/test_attestation_deploy.py`

### Required implementation
- Deploy ordering for ben-fix mode:
  1. busybox-ndk
  2. zygisknext
  3. pif
  4. tricky_store
  5. tricky_addon
  6. playcurlnext (optional, always last)
- Implement idempotency: skip already-installed identical versions/checksums.
- Record deployment transaction metadata (timestamp, mode, artifact hashes, installed list).
- Implement rollback metadata sufficient to reverse module activation/install actions.

### Acceptance checks
- `pytest -q tests/test_attestation_deploy.py`
- Add one test proving optional playcurlnext is last when enabled.

### Commit message
`feat(attestation): implement ordered idempotent deploy with rollback metadata`

---

## Turn 5 — Baseline branch (A) identity coherence hooks

### Objective
Implement Branch A A1/A2 integration points: Moto G72 identity-coherence rules + minimal attestation layer.

### Files
- Update: `q25ctl/identity.py` (or equivalent existing identity module)
- Update: `q25ctl/attestation.py`
- Create/Update: `tests/test_attestation_baseline_mode.py`

### Required implementation
- Enforce/validate coherence rules in baseline mode:
  - characteristics=phone
  - product/board first_api_level=31
  - runtime sdk remains 34
  - board/platform in mt6789 family
  - patch coherence checks
- Add deploy path: `attestation deploy --mode baseline` that uses minimal required stack and keybox path input.

### Acceptance checks
- `pytest -q tests/test_attestation_baseline_mode.py`

### Commit message
`feat(attestation): add baseline mode with moto-g72 coherence validations`

---

## Turn 6 — Ben-fix assist flow (operator checklist engine)

### Objective
Implement Branch B B2 and “assisted automation”: explicit terminal-driven checklists for non-scriptable UI actions.

### Files
- Update: `q25ctl/attestation.py`
- Create: `q25ctl/attestation_assist.py`
- Create/Update: `tests/test_attestation_assist.py`

### Required implementation
- `assist --mode ben-fix` must print an ordered checklist for:
  - Tricky Store bulk-select/deselect package targeting
  - valid keystore selection
  - security patch date set/get
  - PIF refresh/manual action
  - Play Store debug/manual checks
- Include step confirmation prompts and a non-interactive `--yes` mode for scripted pipelines.
- Persist operator confirmations in state/log.

### Acceptance checks
- `pytest -q tests/test_attestation_assist.py`

### Commit message
`feat(attestation): add ben-fix assist checklist with checkpoint confirmations`

---

## Turn 7 — Verify command (scripted + operator fallback)

### Objective
Implement two-layer verification method from v2 plan.

### Files
- Update: `q25ctl/attestation.py`
- Create: `q25ctl/attestation_verify.py`
- Create/Update: `tests/test_attestation_verify.py`

### Required implementation
- `verify` scripted checks:
  - module presence + persistence across boot markers
  - Play Store certification state probe (best effort parser)
  - key attestation helper/native detector hooks (where machine-readable)
- Emit report: PASS / SOFT_FAIL / HARD_FAIL + remediation hints.
- Persist raw outputs/logs for auditability.
- Include explicit operator fallback instructions when machine parsing is inconclusive.

### Acceptance checks
- `pytest -q tests/test_attestation_verify.py`

### Commit message
`feat(attestation): add layered verify flow with audit logs and remediation`

---

## Turn 8 — Hardening steps (guarded KSU uninstall + post-check)

### Objective
Implement Branch B B4 safety-gated hardening flow.

### Files
- Update: `q25ctl/attestation.py`
- Create/Update: `tests/test_attestation_hardening.py`

### Required implementation
- Add guarded action:
  - `q25ctl attestation harden --uninstall-ksu-manager --confirm`
- Enforce double-gate semantics (flag + explicit confirmation token/string).
- Automatically run `verify` after hardening and summarize delta.

### Acceptance checks
- `pytest -q tests/test_attestation_hardening.py`

### Commit message
`feat(attestation): add guarded post-verify hardening and revalidation`

---

## Turn 9 — End-to-end docs + decision gate output

### Objective
Finalize execution docs and branch decision logic output (A preferred if both pass).

### Files
- Update: `docs/14-identity-implementation-plan-v2.md` (if needed for exact command parity)
- Create: `docs/15-attestation-runbook.md`
- Create/Update: integration tests (if repo has pattern), e.g. `tests/test_attestation_e2e_plan.py`

### Required implementation
- Add operator runbook for both tracks:
  - Branch A standard path
  - Branch B recovery path
- Document exact go/no-go gate:
  - Prefer Branch A if both pass
  - Use Branch B as rapid recovery
- Include rollback cookbook.

### Acceptance checks
- `pytest -q` (or targeted suite if full suite too large)

### Commit message
`docs(attestation): add runbook and branch decision gate for v2 implementation`

---

## What I (stronger model) should do before you delegate to cheaper model

If you want highest success rate, I should first do these two prep tasks:

1. **Repo-specific command mapping audit**
   - Confirm where existing adb/module install/state helpers already live, so turns reference real internal APIs instead of guessed ones.
2. **Golden test harness stubs**
   - Pre-create thin fixtures/mocks for adb/module state so cheaper model can pass tests reliably without redesigning test infra each turn.

If you want, I can do that prep as a separate pass and then regenerate this turn file with exact function names and import paths.
