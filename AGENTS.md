# CyberSim Backend contributor map

This repository owns the CyberSim API and runtime behavior, database schema and migrations, scenario import pipeline, and Backend operations and deployment.

CyberSim-UI is the default home for system-wide and ambiguously owned project knowledge. In a unified checkout, start with `../CyberSim-UI/AGENTS.md`. The canonical system documents are:

- System overview: `CyberSim-UI/README.md` and `CyberSim-UI/docs/cybersim-architecture.md`
- System decisions and consequential open questions: `CyberSim-UI/docs/decisions.md`
- Planned and potential work: `CyberSim-UI/docs/cybersim-backlog.md`

If only this repository is available, the same files are available in the `cocitizen/CyberSim-UI` repository. Component-specific Backend truth remains here: begin with `README.md`, then use the relevant document under `docs/`.

## Working conventions

- Before starting: identify the intended result, affected repositories, relevant constraints, and verification method.
- If pausing: preserve recoverable work and record what remains and the next action in the active backlog item or pull request.
- If finishing: run proportionate checks, describe any checks not performed, and update durable documentation whose truth changed.
- For cross-repository work, name companion branches or pull requests explicitly. Ask whether the change also alters frontend behavior, a public claim, a decision another repository assumes, or a facilitation resource.
- Treat database resets, migrations, scenario imports, deployment, and changes to runtime data as consequential operations. Confirm the target environment and use the least destructive applicable command.
- Do not commit secrets, `.env` files, generated deployment archives, dependency directories, or private conversation/session state.
- Draft external communications for human review; do not send, publish, deploy, or otherwise communicate externally without explicit authorization.

## Backend validation

- Secret scan: `npm run secrets`
- Lint: `npm run lint`
- Jest tests: `npm run test`
- Smoke checks: `npm run smoke` when the affected runtime behavior warrants them

Tests use the database configured in `.env.test` and reset test state. The local pre-commit hook runs the secret scan and lint; the pre-push hook runs Jest. Record the checks actually performed in the pull request because hooks may be bypassed or unavailable in another environment.
