# ADR-0008: Cloudflare Workers (Python Runtime) as Compute Layer

**Status:** Accepted
**Date:** 2026-05-31
**Supersedes:** ADR-0001 (Use Cloud Run as the deployment target)

---

## Context

The AI Learning Agent backend is a REST API serving lesson generation, exercise evaluation, diagnostic assessment, and in-lesson chat. On GCP, this ran as a FastAPI application in a Docker container on Cloud Run. The migration to Cloudflare required selecting a new compute model.

The backend is stateless — all persistent state lives in the database. It handles HTTP requests, calls an external LLM API (Groq), and queries the database. It does not require a persistent process, a filesystem, or long-running background work.

---

## Options Considered

**Option A: Cloudflare Workers (Python runtime).**
Write the API as a single `on_fetch` handler in Python, running on Cloudflare's V8 isolate runtime via Pyodide. No containers, no Docker images, no registry, no cold-start wait. Deploys from source via Wrangler in seconds.

**Option B: Cloudflare Workers (TypeScript/JavaScript with Hono).**
Rewrite the backend in TypeScript using Hono, a lightweight framework designed for Workers. Native to the runtime; better ecosystem support; more documentation. Requires abandoning the existing Python codebase.

**Option C: Keep containers, use Cloudflare Tunnel.**
Run the FastAPI container on a VM or lightweight hosting service (Fly.io, Render), expose it through Cloudflare Tunnel. Preserves the existing application code with no rewrite. Does not demonstrate Workers.

---

## Decision

We chose **Option A: Cloudflare Workers with Python runtime**.

The Python runtime was chosen over TypeScript/Hono because the existing application logic (prompt engineering, agent pipelines, spaced-repetition mastery scoring) was already written in Python. Porting to TypeScript would have required rewriting application logic, not just infrastructure — expanding scope significantly for a portfolio project under time pressure.

The Workers model was chosen over containers because it directly demonstrates the Cloudflare platform competency the role requires. The JD asks for *"experience configuring and managing deployments on Cloudflare, including environment management and build configuration"* — Workers is the core Cloudflare compute product, not a workaround using containers behind a tunnel.

---

## Consequences

**Positive:**
- Near-zero cold starts — V8 isolates start in under 1ms, compared to 1–3 seconds for Cloud Run containers.
- No Docker, no Artifact Registry, no image build pipeline. Wrangler deploys source directly.
- Global distribution across 300+ edge locations by default, with no configuration.
- All runtime dependencies (D1, Secrets, KV) injected via the `env` binding object — no connection string construction, no credential files.
- Workers free tier (100,000 requests/day) is sufficient for portfolio use; no ongoing cost.

**Negative:**
- Workers Python runs on Pyodide — a Python/JavaScript bridge. Any value the runtime passes to Python (request bodies, D1 results, fetch responses) is a JS object, not a native Python type. This required establishing consistent patterns: always use `request.text()` + `json.loads()` for request bodies; access D1 results by attribute (`result.id`) not by key; use `pyodide.ffi.to_js()` with `dict_converter=Object.fromEntries` to pass Python dicts to `Response.new()`.
- Packages with native C extensions (OpenAI SDK, SQLAlchemy) cannot run in Workers Python. Both required custom replacements: direct HTTP calls to Groq's API via `fetch`, and raw D1 SQL queries via the binding API.
- `asyncio.gather()` with JavaScript `fetch` calls is unreliable in the Workers Python runtime. Parallel LLM section writes had to be made sequential.
- No persistent filesystem; no shared memory between requests. All state must be in D1 or KV.

**Production gotcha — JS bridge type coercion:**
What fails: calling Python methods (`.get()`, dictionary indexing) on values returned by the Workers runtime. Why: `request.json()` returns a JavaScript object, not a Python dict; `Response.new()` takes a JS object as its init parameter, not Python keyword arguments. How we prevent it: established codebase-wide conventions documented in `CLAUDE.md` and enforced in code review. Broader lesson: in any polyglot runtime (Pyodide, GraalVM, Jython), assume values crossing the language boundary are foreign objects until explicitly converted.

---

## References

- `worker/src/index.py` — fetch handler and route dispatcher
- `worker/src/agents.py` — ported agent logic
- `worker/src/llm.py` — Groq API client using `fetch`
- `worker/wrangler.toml` — Worker configuration and D1 binding
- [Cloudflare Workers Python documentation](https://developers.cloudflare.com/workers/languages/python/)
