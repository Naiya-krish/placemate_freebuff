# Setup Guide: Tools, Google Cloud, Domain, Email and CI

This covers everything the coding agent **cannot** create for you. Do the parts in order as the steps in `START_HERE.md` ask for them.

**Important:** cloud consoles and prices change. Treat names of buttons as hints, and check the current Google Cloud documentation before you click. Commands below are examples to adapt (replace the values in angle brackets). Never paste keys, passwords or key files into the chat with the agent.

---

## Part A: Tools on your Windows PC

| Tool | Why | Notes |
|---|---|---|
| Git | Version control | Install, then `git config --global user.name` and `user.email` |
| Docker Desktop | Runs the app, Postgres and Redis | Needs virtualisation on; uses WSL 2 on Windows |
| Node.js (LTS) | Frontend | Use the version in the project's `.nvmrc` or `package.json` |
| Python 3.12 | Backend scripts and tests | Use a virtual environment |
| VS Code | Editor | |
| Google Cloud CLI (`gcloud`) | Cloud setup and local auth | After install run `gcloud init` |
| GitHub account | Repository and CI | Make the repository **private** |

**Windows line endings.** Windows can add CRLF line endings that break shell scripts inside Docker containers. Add a file `.gitattributes` to the project root with:

```
* text=auto
*.sh text eol=lf
Dockerfile text eol=lf
```

---

## Part B: Run the project locally

1. Open a terminal in the project folder.
2. Copy the example settings: `copy .env.example .env` (Windows). Fill only placeholder or local values. The real `.env` must never be committed.
3. Start everything: `docker-compose up --build` (or `make dev` if the project's Makefile supports it on your system).
4. Load demo data: `make seed` (or the seed script named in `docs/PROJECT_MAP.md`).
5. Open `http://localhost:3000`. Run the tests with `make test`.

### Local run with the real Gemini model (no key files)

For local development use your own Google login instead of a downloaded key:

1. `gcloud auth application-default login`
2. Set in your local `.env` (names must match your project; check `docs/PROJECT_MAP.md`): the LLM provider to Vertex AI, your Google Cloud project ID, the region, and the model names for scoring and cheap tasks.
3. Run one interview and look at the logs: `docker-compose logs -f api worker`.

If the container cannot see your Google login, the agent will tell you what to mount or set. Do not create a service-account key file just to make this work; ask the agent for the safest option.

---

## Part C: Google Cloud account setup (do once)

### C1. Project, billing and budget

1. Create a Google Cloud project (for example `placemate-prod`) and, if possible, a separate one for staging (`placemate-staging`).
2. Link a billing account.
3. **Create a budget with alerts** at several thresholds (for example 50%, 80%, 100%). Budget alerts only notify you. They do not stop spending, so the app also has its own hard spending cap (stage L7A).
4. Choose a region. For Indian users, Mumbai (`asia-south1`) or Delhi (`asia-south2`) are the usual choices. **Check that the Gemini model you use is available in that region.** If it is not, ask your college or a lawyer about processing data in another region.

### C2. Turn on the services

Example (adapt to what you actually use):

```
gcloud config set project <PROJECT_ID>
gcloud services enable aiplatform.googleapis.com run.googleapis.com sqladmin.googleapis.com secretmanager.googleapis.com artifactregistry.googleapis.com storage.googleapis.com
```

You may also need Memorystore for Redis, Cloud Monitoring and Cloud Logging, and Speech-to-Text and Text-to-Speech later for voice.

### C3. Sign-in with Google (OAuth)

1. In the Google Cloud console open the OAuth consent screen setup. Fill in the app name, support email and your domain.
2. Create an OAuth client of type "Web application".
3. Add **authorised JavaScript origins** and **redirect URIs** for `http://localhost:3000` (development), your staging domain and your production domain. The exact redirect path comes from the auth library in your project; the agent will tell you (see `docs/PROJECT_MAP.md`).
4. Keep the client ID and secret for the Secret Manager step. Never commit them.
5. While the consent screen is in "testing" mode only listed test users can sign in. Before the beta you will publish it, which may require verification by Google. Allow time for that.

### C4. Service accounts and secrets

1. Create **one service account per service** (api, worker, deploy), each with only the roles it needs (least privilege). Examples: the api and worker need permission to call Vertex AI, read secrets and read or write the storage bucket.
2. Store secrets (JWT secret, OAuth client secret, database password, API keys) in **Secret Manager**. In production use workload identity so the services get access without key files.
3. Do not download service-account JSON keys unless there is no alternative, and never put one in the repository or a Docker image.

### C5. Data services

- **Database:** Cloud SQL for PostgreSQL. After creating the instance, enable the vector extension in your database with `CREATE EXTENSION vector;` (check that your chosen version supports it). Use a private connection if you can. Turn on automated backups.
- **Redis:** Memorystore for Redis (or a managed alternative). Used for the job queue and rate limits.
- **Files:** a private Cloud Storage bucket for resumes. Public access off. Files served only through short-lived links.

### C6. Hosting

- **Cloud Run** is the usual simple choice for three services: web (frontend), api, and worker.
- Things to check in the current Cloud Run documentation: WebSocket support and the maximum connection time (your interviews use WebSockets), minimum instances so interviews are not cut by cold starts, and CPU settings for the background worker (a worker that must run continuously needs different settings from a normal request-driven service).
- Put images in Artifact Registry.

The agent builds the deployment files in stage L5. You only create the project, the services above and the permissions.

---

## Part D: Domain, TLS and email

1. Buy a domain (for example `placemate.in`). Keep the registrar login safe and turn on two-step login.
2. Point the domain to your hosting using the instructions for Cloud Run domain mapping or a load balancer. TLS certificates are managed for you.
3. Choose a transactional email provider (for invites, reminders and password-free sign-in notices). Add the DNS records the provider gives you:
   - **SPF** and **DKIM** so mail is trusted.
   - **DMARC** (start with a monitoring policy).
4. Create the addresses you will list in the app: support, privacy or grievance contact, and security.

---

## Part E: GitHub and CI/CD

1. Private repository, `main` branch protected: pull requests required, CI must pass.
2. GitHub Actions deploys to staging automatically and to production only after a manual approval.
3. Authenticate GitHub Actions to Google Cloud with **workload identity federation**, not a JSON key. The agent writes the workflow; you create the identity pool and the deploy service account following Google's current guide.
4. Store only non-secret settings as GitHub variables. Secrets live in Secret Manager.

---

## Part F: Optional third-party services

| Service | Use | Care |
|---|---|---|
| Error tracking (such as Sentry) | See crashes | Turn on personal-data scrubbing; never send resume text or answers |
| Product analytics (such as PostHog) | Count funnel steps | Pseudonymous IDs only; list it in the data inventory; check where the data is stored |
| Status page | Tell users about outages | Keep it free of personal data |

Record every third party in `docs/DATA_INVENTORY.md` (stage L4).

---

## Part G: Where each setting lives

| Setting type | Local development | Staging and production |
|---|---|---|
| Non-secret config (region, model names, feature flags) | `.env` (not committed) | Service environment variables set by the deploy |
| Secrets (JWT secret, OAuth secret, DB password, API keys) | `.env` placeholders or your own dev values | Secret Manager |
| Google access | `gcloud auth application-default login` | Workload identity |
| Feature flags | `.env` | Environment variables, with kill switches |

Keep three separate environments (local, staging, production) with different secrets and different databases. Never point staging at the production database.

---

## Part H: Setup checklist

- [ ] Tools installed; `.gitattributes` added
- [ ] Project runs locally; tests pass
- [ ] Real Gemini call works locally with your own Google login
- [ ] Google Cloud project, billing, budget alerts
- [ ] Region chosen and Gemini availability checked
- [ ] APIs enabled
- [ ] OAuth consent screen and client created (localhost, staging, production)
- [ ] Service accounts with least privilege; secrets in Secret Manager
- [ ] Cloud SQL with vector extension and backups; Redis; private storage bucket
- [ ] Cloud Run services created; WebSocket limits checked
- [ ] Domain, TLS, email with SPF, DKIM and DMARC
- [ ] GitHub repository private; branch protection; workload identity for CI
- [ ] Support, privacy and security email addresses working
- [ ] Optional third parties listed in the data inventory
