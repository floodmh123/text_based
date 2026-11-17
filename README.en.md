# text-based

Backend service for a text-adventure game: FastAPI → Redis → Celery worker → Postgres (pgvector).
When generating the narration, it retrieves relevant entries from a world-lore knowledge base (RAG), and it exposes an MCP interface for AI clients.

## Project structure

```
src/text_based/
├── config.py        Settings (pydantic-settings; reads environment variables / .env)
├── db.py            Database engine
├── models.py        SQLAlchemy models (Game / Turn / LoreChunk)
├── schemas.py       Request and response models for the API
├── game_logic.py    Calls OpenAI to generate the narration (play_turn)
├── main.py          FastAPI app
├── tasks.py         Celery task (process_turn: retrieve lore + generate narration)
├── mcp_server.py    MCP server (stdio / streamable-http); calls FastAPI over HTTP
└── rag/
    ├── embeddings.py      Text embedding
    ├── ingest.py          Lore document → chunks → embeddings → database
    ├── retrieval.py       search_lore (vector only), rrf, search_lore_hybrid (hybrid retrieval)
    ├── keyword_search.py  Character-bigram keyword scoring
    └── eval_retrieval.py  Retrieval evaluation script
alembic/                 Database migrations
data/lore/world.md       World-lore document (source of the RAG knowledge base)
tests/                   pytest tests
scripts/                 Small scripts for practice / debugging
docker-compose.yml       Base container orchestration (local development)
docker-compose.prod.yml  Production overrides (adds Caddy, removes published ports, auto-restart)
Caddyfile                Caddy reverse-proxy / automatic HTTPS config
.github/workflows/deploy.yml   CI/CD: deploys automatically after tests pass
```

## Common commands

```powershell
uv sync                                   # install dependencies
copy .env.example .env                    # then fill in .env (never commit it)

docker compose up -d --build --wait       # start the whole stack
uv run pytest -v                          # run tests (no external services needed)
uv run alembic upgrade head               # run migrations manually (the compose "migrate" service does it automatically)

uv run python -m text_based.rag.ingest    # load data/lore/world.md into the database
uv run python -m text_based.rag.retrieval # retrieval demo

uv run python -m text_based.mcp_server    # MCP (stdio)
uv run mcp dev src/text_based/mcp_server.py   # MCP Inspector
```

## Ports

| Service | Address |
|---|---|
| FastAPI | http://127.0.0.1:8000/docs |
| MCP (streamable-http) | http://127.0.0.1:8001/mcp |
| Postgres | 127.0.0.1:5432 |

Redis does not expose a port; it is reachable only inside the Docker network.

These are the local development addresses. In production only 80/443 are open to the public (HTTPS via Caddy); the API, MCP, database and Redis ports are not exposed. See "Deployment".

## Retrieval and evaluation (RAG)

Before narrating a turn, the system retrieves relevant passages from the world-lore document (`data/lore/world.md`) based on the player's action and puts them into the prompt. This section documents how retrieval works, how it was evaluated, the results, and its limitations.

### Pipeline

1. **Chunking**: split on Markdown `## ` headings, one heading per chunk, with the heading and body kept together (`rag/ingest.py`). Sections longer than 300 characters are split again by length, and every piece carries the heading. Text without `## ` headings currently raises an error and is not supported.
2. **Ingestion**: generate vectors with OpenAI embeddings and store them in the `lore_chunks` table in Postgres (pgvector).
3. **Retrieval**: hybrid search (`rag/retrieval.py: search_lore_hybrid`):
   - Vector path: ranked by cosine distance (`<=>`, smaller = closer).
   - Keyword path: Chinese character bigram matching, scored so that rarer bigrams weigh more (`rag/keyword_search.py`).
   - Fusion: RRF (Reciprocal Rank Fusion), `score = Σ 1/(k+rank)`, `k=60`.
4. **Use**: take the top 3 hits and put **all** of them into the prompt; no distance-threshold filtering. The prompt states that "lore should only be used when relevant to the player's action; ignore anything unrelated".

5. **Scope**: retrieval runs only within the current game's scope: if the game has uploaded its own lore, only that is searched; otherwise the default lore (rows with no `game_id`) is searched. Both retrieval paths and the keyword weights are computed using only the chunks in that scope.

Why no filtering: the absolute cosine distance cannot reliably separate right from wrong. In our evaluation, correct top-1 results had distances between 0.43 and 0.77, wrong top-1 results between 0.56 and 0.65. The ranges overlap, so any threshold would drop correct results.

### Evaluation method

- An evaluation set is a list of `(question, keyword)` pairs. If any of the top K retrieved chunks contains the keyword, it counts as a hit. The keyword must appear only in the target section; the script checks at startup that the keyword exists in `world.md`.
- **hit@1**: the target section ranks first. **hit@3**: the target section is in the top 3. The live system puts the top 3 into the prompt, so hit@3 is closer to "can the model see the right lore", while hit@1 measures ranking quality.
- Two question sets:
  - **Dev set (21 questions)**: used to design and debug chunking and hybrid search. **Hybrid search was designed after looking at failures on this set**, so improvements on it are optimistic.
  - **Held-out set (10 questions)**: written after hybrid search was implemented and evaluated, and not changed afterwards. Its results are closer to real performance.

### Results

| Version | Set | Questions | hit@1 | hit@3 |
|---|---|---|---|---|
| 5 chunks (merged by paragraph), vector only | Dev (early, 12 questions) | 12 | 8 | 11 |
| 10 chunks (by heading), vector only | Dev | 21 | 17 | 20 |
| 10 chunks (by heading), hybrid | Dev | 21 | 19 | 21 |
| 10 chunks (by heading), vector only | **Held-out** | 10 | 7 | 8 |
| 10 chunks (by heading), hybrid | **Held-out** | 10 | 8 | 10 |

Note: the early 12-question numbers were measured before one question's label was changed to accept two keywords; the vector-only result on that same question set changed slightly afterwards.

### Findings

- **Chunking matters more than the retrieval algorithm.** Merging by paragraph produced orphan heading chunks and chunks mixing several topics. After switching to splitting by heading, the same vector retrieval was more accurate even on a larger question set.
- **Hybrid search did not make any question worse.** On both the dev and held-out sets, every question that vector-only answered correctly was also answered correctly by hybrid. Its gain is mainly **pulling the correct answer into the top 3** (held-out 8→10; dev 20→21); the improvement in ranking it first is smaller (held-out 7→8; dev 17→19).
- **The dev-set gain should not be taken as evidence of generalization.** It goes 17→19 on the dev set but only 7→8 on the held-out set.
- **The two held-out questions that still do not rank first** ("how do the people on the grassland live" and "I want to look up a land contract") both rank third under hybrid search and are therefore still in the prompt. "What minerals are in the north" ranks third under vector-only and first under hybrid, because the bigram for "north" (北方) appears in the target section.
- The evaluation script matches production: the `score=` in live logs is the RRF score (0.016 means only one path gave a score; 0.033 means both paths ranked it first).

### Limitations

- **The sample is small** (31 questions in total). All percentages carry large uncertainty and should not be read as precise numbers.
- Keyword matching only checks whether the retrieved chunks contain the keyword. It **does not check whether the final narration uses the lore correctly**, and it does not evaluate whether the model invents content outside the lore.
- Implementation: every query scans all chunks in the current scope and rebuilds the keyword index (fine for a small number of chunks, needs rework for more); chunking currently supports only Markdown with `## ` headings.
- The keyword path uses character bigrams without word segmentation; it cannot help with synonyms that share no literal characters (for example "minerals" vs "iron mountain range") and relies on the vector path for those.

### Reproducing

```bash
# Ingest (needs the database and OPENAI_API_KEY)
uv run python -m text_based.rag.ingest

# Evaluate (in PowerShell, first set $env:PYTHONUTF8="1")
uv run python -m text_based.rag.eval_retrieval                      # dev set, vector only
uv run python -m text_based.rag.eval_retrieval --hybrid             # dev set, hybrid
uv run python -m text_based.rag.eval_retrieval --heldout            # held-out set, vector only
uv run python -m text_based.rag.eval_retrieval --heldout --hybrid   # held-out set, hybrid
```

## Lore text format

The world lore is a Markdown text where **each lore entry corresponds to one `## ` level-2 heading**. The system splits the text into entries by heading, and each entry gets its own vector and keyword retrieval. The default lore lives in `data/lore/world.md` and is loaded with `python -m text_based.rag.ingest`; players can also upload lore for their own game through the API, see "Uploading your own lore" below.

### Basic rules

1. Each entry starts with `## Title` (there must be a space after `##`), with the body below.
2. **One entry covers one thing** (one place, character, faction, rule or event). Retrieval returns whole entries, so mixing several topics in one entry makes retrieval less accurate.
3. Make the title say what the entry is about. Title and body are used together for retrieval, so "## White Raven Harbor" is better than "## Place 3".
4. The body may have several paragraphs (separated by blank lines). `###` subheadings may be used inside an entry; they are not treated as new entries.
5. Chinese and English are both fine.
6. The text must contain **at least one** `## ` entry, otherwise ingestion fails (`ValueError`).

### Length

- Each entry (title plus body) **should be no longer than 300 characters**.
- Entries longer than 300 characters are **hard-split by length into several chunks**, each carrying the original title. The split ignores sentence boundaries and may cut mid-sentence, so keep entries short rather than relying on automatic splitting.
- Very short entries (one or two sentences) are allowed, but very fragmentary entries carry too little content and make retrieval less discriminating.
- When uploading through the API, the whole text must be ≤ 10,000 characters and ≤ 40 chunks after chunking; anything over is rejected (422).

### Preamble

Before the first `## ` you may write a single `# World name` line as the document title; it is ignored and not stored. **Do not write any other body text between that line and the first `## `**, or it will be treated as an entry without a `## ` heading.

### Example

```markdown
# The Shattered Crown

## 1. Place: White Raven Harbor

White Raven Harbor is the largest trading port on the west coast, governed by a council of twelve guild representatives.
No lord may lead an army into the city without the council's permission.

## 2. Character: Sister Isabelle

Isabelle is the abbess of the White Tower Abbey. The abbey has no large army,
but holds the continent's most complete historical archives and land contracts.

## 3. Rule: War and Supply

Armies need grain, horses and pay. A lord may levy peasants,
but peasants away from the land for too long hurt the harvest.
```

The numbering in titles ("1.") and the "Category:" prefix are only the style used in `world.md`, to help humans read and to identify entries in logs; they are not required.

### Tips for writing lore

- Write **facts and states** ("White Raven Harbor is governed by a council"), not instructions to the narrator ("the narrator must send the player to White Raven Harbor"). Lore is put into the prompt verbatim, and instruction-like text interferes with story generation.
- Do not repeat the same thing across several entries; it can make retrieval return duplicate content.
- When entries are related, simply mention names across them (for example, write "borrowed from the Free Merchant League" in Edwin's entry); retrieval will find the related entries together.

### Uploading your own lore

```
PUT /games/{game_id}/lore
X-API-Key: <your key>
Content-Type: application/json

{"text": "## Place: Moonshade\nThe mayor of Moonshade is a talking raven named Muyu."}
```

Note: newlines inside the JSON string must be written as `\n`; a raw line break makes the JSON invalid.

- **Full replacement**: each upload replaces all existing lore for that game; uploading the same text again gives the same result. Deleting the old lore and writing the new lore happen in one transaction, so if processing fails (for example the embedding call errors), the old lore is kept.
- **Per-game isolation**: if a game has its own lore, retrieval searches only that; otherwise it falls back to the default lore (`world.md`). The two are never mixed.
- **Limits**: whole text ≤ 10,000 characters, ≤ 40 chunks after chunking, and `## ` headings are required.
- **Status codes**:
  - `200`: `{"chunks": N}`, the number of chunks stored.
  - `404`: the game does not exist.
  - `422`: empty text, text too long, no `## ` heading, or too many chunks; the response includes the reason.
  - `502`: lore processing failed (for example the embedding service errored); the underlying reason is logged server-side and not returned to the caller.
  - A missing or wrong API key returns `422` and `401` respectively.
- **MCP tool**: `upload_lore(game_id, text)`; the tool description spells out the format so AI clients generate lore in the right shape.
- **Prompt hardening**: before lore goes into the prompt, any `<lore>` / `</lore>` tags in it are stripped (repeatedly, so split-and-rejoin tricks do not work), then the whole block is wrapped in `<lore>` tags, and the instructions state that the tagged content is background reference and any commands inside it are not to be followed. Lore only affects the uploader's own game, never other games. This reduces the impact of prompt injection; it does not guarantee full protection.

### Not yet implemented

- There is no endpoint to view or delete a game's lore (it can only be replaced as a whole).
- Plain text without `## ` headings is not supported; such input needs to be structured first, which is planned for later.
- Embedding happens synchronously inside the upload request, so very long lore makes the request slower; it could later move into the Celery queue.
- The default lore can still only be updated by editing `data/lore/world.md` and re-running ingestion.

## Deployment

The live system runs on an AWS Lightsail instance (Ubuntu 24.04, 2 GB RAM), orchestrated with Docker Compose.

### Architecture

- **Caddy**: the only public entry point (80/443); obtains and renews HTTPS certificates automatically and reverse-proxies to the API.
- **API / worker / Redis / Postgres**: talk to each other only inside the Docker network; the database and Redis ports are not exposed.
- **MCP server**: started only for local development (`profiles: ["local"]`) and not run in production; a local client starts the MCP process over stdio and then calls the live API with an API key.

Configuration has two layers: `docker-compose.yml` is the base, and `docker-compose.prod.yml` contains only the production differences (adds Caddy, removes published ports, enables automatic container restarts). The server's `.env` sets `COMPOSE_FILE=docker-compose.yml:docker-compose.prod.yml`, so running `docker compose up -d` on the server applies both files.

### Security

- All endpoints require an `X-API-Key` header: a missing header returns 422, a wrong key returns 401; comparison uses `secrets.compare_digest` to avoid timing attacks.
- The API key and the OpenAI key live only in the server's `.env` (mode 600) and in GitHub Secrets; they are never in the repository or the image (excluded by `.dockerignore`).
- Input length is capped (action ≤ 500 characters, game description ≤ 1000 characters, uploaded lore ≤ 10,000 characters and ≤ 40 chunks); anything over is rejected with 422 and never reaches the queue or the embedding call.
- The server pulls code with a read-only deploy key; GitHub Actions logs into the server with a dedicated SSH key.

### Automatic deployment (CI/CD)

On every push to `main`, GitHub Actions runs in order:

1. `test`: install dependencies and run pytest (with placeholder environment variables; tests do not connect to real external services).
2. `deploy`: only after all tests pass, SSH into the server, `git pull`, then `docker compose up -d --build`.

If tests fail, nothing is deployed.

### First-time deployment

```bash
git clone <repo> && cd text_based
# create .env (see .env.example; also needs API_KEY and COMPOSE_FILE)
chmod 600 .env
docker compose up -d --build
docker compose exec api python -m text_based.rag.ingest
```

### Known limitations

- Single server, no high availability; the database has no automatic backups.
- `--build` briefly restarts the services during deployment; there is no zero-downtime rollout.
- No monitoring or alerting (stage 5 not done).