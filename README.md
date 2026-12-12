# Recipe Book API
**Live API:** https://recipe-book-api-kcs7.onrender.com/docs


A RESTful API (FastAPI + SQLite) for managing **ingredients**, **recipes** and **meal plans**, with full CRUD, filtering, pagination, a shopping-list generator, tests and OpenAPI documentation.

```bash
python -m venv .venv
.venv\Scripts\activate             # Mac/Linux: source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload      # then open http://127.0.0.1:8000/docs
pytest -v                          # run the tests (61)
```

| Method | URL | Purpose |
|--------|-----|---------|
| POST | `/api/v1/recipes` | Create a recipe (with its ingredient lines) |
| GET | `/api/v1/recipes` | List recipes (filter: `difficulty`, `search`, `ingredient_id`, `max_minutes`; page: `limit`, `offset`) |
| GET | `/api/v1/recipes/{id}` | Get one recipe |
| PUT | `/api/v1/recipes/{id}` | Replace a recipe |
| DELETE | `/api/v1/recipes/{id}` | Delete a recipe |
| POST | `/api/v1/ingredients` | Create an ingredient |
| GET | `/api/v1/ingredients` | List ingredients (filter: `category`, `search`; page: `limit`, `offset`) |
| GET | `/api/v1/ingredients/{id}` | Get one ingredient |
| PUT | `/api/v1/ingredients/{id}` | Replace an ingredient |
| DELETE | `/api/v1/ingredients/{id}` | Delete an ingredient |
| POST | `/api/v1/meal-plans` | Schedule a recipe on a date |
| GET | `/api/v1/meal-plans` | List meal plans (filter: `date_from`, `date_to`, `meal_type`; page: `limit`, `offset`) |
| GET | `/api/v1/meal-plans/shopping-list` | Shopping list for a date range (`date_from`, `date_to`) |
| GET | `/api/v1/meal-plans/{id}` | Get one meal plan entry |
| PUT | `/api/v1/meal-plans/{id}` | Replace a meal plan entry |
| DELETE | `/api/v1/meal-plans/{id}` | Delete a meal plan entry |

Documentation
- [User Guide](USER_GUIDE.md): overview, architecture diagram, setup, design choices
- [OpenAPI spec](docs/openapi.json): the API contract (also live at `/docs` and `/openapi.json`)

---

## CI/CD Pipeline

**Tools:** GitHub Actions (CI/CD) · Docker (artifact) · GitHub Container Registry (image storage) · Render (deployment target).
Pipeline file: [`.github/workflows/ci-cd.yml`](.github/workflows/ci-cd.yml)

### What the pipeline does

```
Push to main → Test (pytest) → Build Docker image + smoke test
            → Push image to GHCR → Deploy to Render → Health check /health
```

| Stage | Job | What happens | Stops the pipeline if... |
|-------|-----|--------------|--------------------------|
| **CI** | `test` | Installs dependencies and runs all 61 unit/integration tests with `pytest` | any test fails |
| **CI** | `build` | Builds the Docker image, starts it and calls `/health`; on `main`, pushes it to GHCR tagged with the commit SHA and `latest` | build fails or container is unhealthy |
| **CD** | `deploy` | **Gate:** runs only on `main`. Calls the Render deploy hook with the exact image just built | hook call fails |
| **CD** | `deploy` | **Verification:** polls `<APP_URL>/health` for up to 5 minutes until it returns HTTP 200 | API never becomes healthy |

Pushes to `feature/**` branches and pull requests run **test + build only**; they never deploy.

### One-time setup
1. Push this repo to GitHub.
2. On [Render](https://render.com): **New → Web Service → Existing image** → `ghcr.io/<your-github-user>/<repo>:latest`. (Make the GHCR package public after the first push: GitHub → Packages → package settings → visibility.)
3. In the Render service: **Settings → Deploy Hook**, copy the URL. Set the health check path to `/health`.
4. In GitHub: **Settings → Secrets and variables → Actions**, add:
   - `RENDER_DEPLOY_HOOK_URL` – the hook URL from step 3
   - `APP_URL` – e.g. `https://recipe-book-api.onrender.com` (no trailing slash)

### How to manually trigger the pipeline
- **GitHub UI:** Actions tab → **CI/CD** → **Run workflow** → choose `main` → Run.
- **Command line:** `gh workflow run ci-cd.yml --ref main`
- Or push any commit to `main`.

### Run the same steps locally
```bash
pytest -v                                   # CI test step
docker build -t recipe-book-api .           # CI build step
docker run -p 8000:8000 recipe-book-api     # then open http://localhost:8000/health
```

> Note: SQLite lives inside the container, so data resets on each deploy (fine for this activity; use a Render disk or Postgres for persistence).

### Demo script
1. Edit something small (e.g. bump `VERSION` in `app/main.py`).
2. `git commit -am "Demo change" && git push origin main`
3. Watch the Actions tab go green through test → build → deploy → health check.
4. Open `<APP_URL>/health` and show the new version.
5. (Bonus) Break a test on a `feature/demo` branch to show the pipeline stopping at the Test job.
