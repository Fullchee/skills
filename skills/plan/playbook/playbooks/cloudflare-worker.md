# Cloudflare Worker backend

Covers a Bun + TypeScript backend on one Cloudflare Worker with D1 and Cloudflare Access login, harvested from prices and other Workers.

## Wrangler config

- **One `wrangler.jsonc`, with comments**: Keep the Worker config in `wrangler.jsonc` at the repo root and comment each non-obvious binding or var. JSONC lets the config explain itself. Tools: wrangler (TypeScript, proven in prices at `wrangler.jsonc`). Setup: add `"$schema": "node_modules/wrangler/config-schema.json"` for editor checks (prices/wrangler.jsonc:2).
- **Pin `compatibility_date` no later than the installed workerd**: Set the date to a recent day, but never past the date in the installed workerd version (`1.YYYYMMDD.N`). A later date makes `wrangler dev` refuse to start, and bun's `minimumReleaseAge` can hold wrangler back. Tools: bun test (TypeScript, proven). Setup: copy that test. It parses `node_modules/workerd/package.json` and compares dates.
- **Turn off preview URLs behind Access**: Set `"preview_urls": false`. A hostname-based Access app guards only that hostname, so preview URLs skip login unless the app protects the Worker itself. Tools: wrangler (TypeScript, proven in prices at `wrangler.jsonc:9`). Setup: `"workers_dev": true, "preview_urls": false`.
- **Serve static assets without the Worker**: With an SPA, set `assets.not_found_handling` to `single-page-application` and `run_worker_first` to the API paths only. Static files then cost no Worker calls and skip the auth check. Tools: Workers static assets (TypeScript, proven in prices at `wrangler.jsonc:10`). Setup: `"run_worker_first": ["/api/*"]`.
- **Turn on observability**: Set `"observability": { "enabled": true }` so Workers Logs keeps request logs. Tools: Workers Logs (TypeScript, proven in prices at `wrangler.jsonc:31`).
- **Commit public ids, not personal data**: D1 ids, R2 bucket names, the Access team domain and AUD tags are public by design and stay in `wrangler.jsonc`. Emails and tokens move to secrets. Tools: wrangler (TypeScript, proven). Setup: list each id in a "Stays" table with the reason it is safe.
- **Comment the cron budget**: The free plan allows 5 cron triggers per account. Name each cron in a constant the Worker reads, and note the budget next to `triggers.crons`. Tools: wrangler crons (TypeScript, proven).
- **Path aliases for Worker code**: Use `package.json` `imports` (`#worker/*`, `#lib/*`) so Worker, scripts and tests share absolute imports. Tools: Node subpath imports (TypeScript, proven in prices at `package.json:5`).

## D1 migrations

- **Numbered SQL files, never edited after apply**: Add `NNNN_name.sql` under the dir named in `migrations_dir`. Never edit an applied file. Add a new one. Tools: `wrangler d1 migrations` (TypeScript, proven in prices at `db/migrations/`). Setup: `"migrations_dir": "migrations"` in the `d1_databases` entry. Source: prices/docs/infrastructure.md:39.
- **Migrate before deploy, in the same command**: The deploy script applies remote migrations, then deploys. Code never runs against a schema that lacks its columns. Tools: wrangler (TypeScript, proven in prices at `package.json:23`). Setup: `"deploy": "wrangler d1 migrations apply <db> --remote && wrangler deploy"`.
- **Migrate the local D1 on `dev`**: The `dev` script applies local migrations first, so a fresh checkout runs. Tools: wrangler (TypeScript, proven in prices at `package.json:22`). Setup: `"dev": "wrangler d1 migrations apply <db> --local && wrangler dev"`.
- **Test data-changing migrations**: Some migrations rewrite rows or tables. For each, build a DB from the earlier migrations and seed old-shape rows. Then run the migration and assert the rows survive. Tools: node:sqlite (TypeScript, proven).
- **Read live data with `d1 execute`**: Query production with `bunx wrangler d1 execute <db> --remote --command "<SQL>"`. Document it in AGENTS.md. Tools: wrangler (TypeScript, proven in prices at `docs/infrastructure.md:40`).

## Cloudflare Access login

- **Check the Access JWT in the Worker too**: Read `Cf-Access-Jwt-Assertion`, check RS256 signature, issuer `https://<team>.cloudflareaccess.com`, audience and expiry, and fail closed. A misconfigured Access app or a bypass URL then still gets 401. Tools: WebCrypto (TypeScript, proven), jose (TypeScript, proven in prices at `src/server/access.ts`). Setup: keys come from `https://<team>/cdn-cgi/access/certs`.
- **Cache signing keys and refetch once on an unknown `kid`**: Access rotates keys. Cache the key set per team. On a missing `kid`, refetch once. Drop a failed fetch from the cache. Tools: WebCrypto (TypeScript, proven), jose `createRemoteJWKSet` (TypeScript, proven in prices at `src/server/access.ts:13`).
- **Keep an allow list inside the Worker**: A one-time-PIN policy admits any email that gets a PIN. Check the email against `OWNER_EMAIL(S)` / `ALLOWED_EMAILS` and answer 403 otherwise. Tools: Worker code (TypeScript, proven).
- **Reject every request until Access is configured**: Empty `ACCESS_AUD` or team domain means no token passes. Tools: vitest (TypeScript, proven in prices at `src/server/access.test.ts` "rejects every request until Access is configured").
- **Accept several AUD tags**: Store `POLICY_AUD` as a comma-separated list so two Access apps (a custom one and the `workers.dev` one) can guard the same Worker during a move. Tools: Worker code (TypeScript, proven).
- **Service tokens for machines**: A GitHub Action can write with an Access service token. Its JWT carries `common_name`, not `email`. The Access policy decides which tokens get in. Tools: Access service tokens (TypeScript, proven).
- **Test auth with a locally signed JWT**: Generate an RSA key pair in the test, serve its JWK at the certs URL, and sign tokens for this app and another app. Tools: node:crypto + fetch stub (TypeScript, proven), jose `createLocalJWKSet` (TypeScript, proven in prices at `src/server/access.test.ts`).
- **Use the current Access URLs**: Read OAuth endpoints from `https://<team>.cloudflareaccess.com/.well-known/oauth-authorization-server` (authorize path `/cdn-cgi/access/oauth/authorization`). Link Zero Trust pages under `https://dash.cloudflare.com/<account>/one/…` (apps at `/one/access-controls/apps`). Links to `one.dash.cloudflare.com` are dead.
- **Check managed OAuth per Access app**: Before a native client points at a new origin, request the authorize URL with `resource=<origin>`. `invalid_target` means managed OAuth is off for that app.

## Terraform

- **Terraform owns Access and D1, wrangler owns the Worker**: Terraform manages the D1 database, Access app and Access policy, and only reads the Worker. Wrangler owns code, bindings, vars and routes. Two owners of the Worker overwrite each other's changes. Tools: Terraform + cloudflare provider ~> 5 (HCL, proven in prices at `infra/main.tf`, `docs/adr/0002-terraform-owns-access-and-d1.md`). Setup: `data "cloudflare_worker"` plus an Access app with `destinations = [{ type = "worker", worker_id = … }]`.
- **Import the existing D1 and block its destroy**: Use an `import` block for a database `wrangler d1 create` made, and set `lifecycle { prevent_destroy = true }`. Tools: Terraform (HCL, proven in prices at `infra/main.tf:14-26`).
- **Write Terraform outputs into `wrangler.jsonc`**: `infra:apply` runs `terraform apply`, then a script copies the AUD and team domain into `wrangler.jsonc` vars. A deploy then needs no Terraform state. Tools: Node script (TypeScript, proven in prices at `scripts/sync-access-vars.ts`, tested in `scripts/sync-access-vars.test.ts`). Setup: `"infra:apply": "terraform -chdir=infra init -input=false >/dev/null && terraform -chdir=infra apply && node scripts/sync-access-vars.ts"`.
- **Keep state and allowed emails local**: Git-ignore `*.tfstate`, `*.tfvars` and `.terraform/`. Commit a `terraform.tfvars.example`. Require a non-empty `allowed_emails` in a `validation` block. Tools: Terraform (HCL, proven in prices at `infra/variables.tf:10`, `.gitignore:13-17`).
- **CI checks infra, never plans**: CI runs `terraform fmt -check`, `validate` with `-backend=false`, and tflint. Plan and apply need a Cloudflare token, so they stay local. Tools: terraform, tflint (HCL, proven in prices at `scripts/lint-tf.sh`, `infra/.tflint.hcl`). Setup: pin both in `mise.toml`.
- **Document the manual pieces**: The Zero Trust team (it picks a billing plan) and the API token stay manual. List the token's exact permissions in the docs. Source: prices/docs/infrastructure.md:11-19.

## Local dev

- **Bypass Access only on localhost**: Access never fronts localhost, so local requests skip the token check. Decide by hostname, so no leaked dev var can open production. Tools: Worker code (TypeScript, proven in prices at `src/server/access.ts:42`). See Open questions.
- **Seeded local API with no Cloudflare calls**: UI work and e2e need a local API. Start `wrangler dev` with a separate config, a temp `--persist-to` dir and a fake AI service binding. Load all migrations plus a seed with one `d1 execute --file`. One execute is far faster than `migrations apply`, which starts a runtime per migration. Tools: wrangler (TypeScript, proven).
- **Silence wrangler telemetry in scripts**: Export `WRANGLER_SEND_METRICS=false`, `WRANGLER_SEND_ERROR_REPORTS=false`, `WRANGLER_HIDE_BANNER=true`, `CLOUDFLARE_CF_FETCH_ENABLED=false`. Tools: wrangler (proven).
- **Kill wrangler with SIGKILL in scripts**: On SIGTERM, `wrangler dev` can hang once a service binding is gone. Kill the process tree with SIGKILL. Local state is temp, so nothing is lost.

## Secrets

- **Vars in config, secrets with `wrangler secret`**: Public values go in `vars`. Emails and tokens are Worker secrets. Locally, `wrangler dev` reads them from git-ignored `.dev.vars`. Tools: wrangler (TypeScript, proven). Setup: list each secret's name in a `wrangler.jsonc` comment.
- **Declare env in a schema and push secrets from it**: Declare every var in `.env.schema` with `@sensitive` and `@required=forEnv(...)`. `dev` writes `.dev.vars` from it. `secrets:push` resolves production values and pipes them to `wrangler secret bulk`. Use `.env.development.local` and `.env.production.local`, never `.env.local`, which loads in every env. Tools: varlock (TypeScript, proven).
- **Move a var to a secret with versions**: A secret cannot share a name with a deployed var (`wrangler secret put` fails with code 10053). Run `wrangler versions secret put <NAME>`, deploy it with `wrangler versions deploy <version>@100%`, then push the config change.
- **Copy `.dev.vars` into new worktrees**: The worktree setup script copies untracked `.dev.vars`, so a new worktree can run `wrangler dev`. Tools: Worktrunk (proven).

## Worker tests

- **Fake D1 with in-memory SQLite built from the real migrations**: Type the slice of D1 the code uses, and implement it over in-memory SQLite that runs every migration file. Turn on `PRAGMA foreign_keys` and wrap `batch` in a transaction to match D1. Tests then run in milliseconds. Tools: bun:sqlite (TypeScript, proven), node:sqlite (TypeScript, proven). See Open questions.
- **Real local D1 through `getPlatformProxy`**: For code that needs real D1 behavior, use wrangler's `getPlatformProxy({ persist: false })` and dispose it after. D1 `exec` runs one statement per line, so strip comments and join lines first. Tools: wrangler + vitest (TypeScript, proven in prices at `src/server/stores.test.ts`).
- **Drive the app through its request handler**: Send real `Request`s to the Hono app with a test `env`. Set `request.cf` for timezone tests. Tools: Hono `app.request` (TypeScript, proven).
- **Fake every binding the code uses**: Hand-write fakes for KV, R2 and Workers AI that record calls. Workers AI only runs on Cloudflare. Tools: plain objects (TypeScript, proven).
- **Keep D1 failures async in fakes**: D1 reports a failed statement as a rejected promise, never a synchronous throw. Wrap fake calls in `Promise.try`.
- **Copy rows into the Jest test context**: Jest runs each suite in its own vm context, so rows from `node:sqlite` and JSON from Node's `Response` fail strict `deepEqual`. Route new helpers through the copying ones.
- **Raise the timeout for wrangler-backed tests**: A test that starts a local D1 can pass bun's 5 s default. CI runs with `--timeout 30000`. Tools: CircleCI testsuite (proven).
- **Separate Worker suite**: the Worker has its own test config, with `roots` wide enough to see every source file. Tools: Jest + ts-jest (TypeScript, proven).

## Deploys

- **Deploy from CI on `main`**: A `release` job runs after `check` on `main`, applies migrations, then `wrangler deploy`, with `CLOUDFLARE_API_TOKEN` as a secret and `CLOUDFLARE_ACCOUNT_ID` as a variable. It uses a GitHub `production` environment and a concurrency group that never cancels a running deploy. Tools: GitHub Actions (proven). See Open questions.
- **A local fallback deploy that ships only `origin/main`**: The script refuses a dirty tree or a HEAD that is not `origin/main`, runs checks, migrates and deploys. Tools: bash (proven).
- **Pin wrangler's major in CI**: Call `bunx wrangler@4` in CI and deploy scripts. Tools: wrangler (proven).
- **First deploy through a wizard**: A `/wizard` script opens each dashboard page, collects ids and writes them into `wrangler.jsonc`. Tools: bash wizard (proven).
- **Group Cloudflare updates in Renovate**: Group `wrangler` and `@cloudflare/**` and automerge them. Tools: Renovate (proven).
- **Document the health check**: The docs state the text a healthy live page shows ("Connected. 5 stores ready."). Open the page after each deploy. Source: prices/docs/infrastructure.md:31.

## Conflicts

Repos differed on these. Use the choice below.

- **Access setup**: manage the Access app and D1 in Terraform, as prices does, not with dashboard clicks.
- **JWT verification**: use jose, as prices does, not hand-rolled WebCrypto with a key cache.
- **Localhost bypass**: skip auth on localhost only, as prices does. Never trust a dev variable on any other host.
- **Secrets**: use `wrangler secret put` and `.dev.vars`. A varlock `.env.schema` with `secret bulk` also works.
- **D1 in tests**: use `getPlatformProxy` with a real local D1, as prices does, not in-memory SQLite.
- **Deploy trigger**: deploy from CI on `main`, not from the laptop.
