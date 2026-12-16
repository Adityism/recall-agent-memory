# Set up Recall

This public edition includes the application, archived aggregate results and first-trial replay views; it omits raw original trial logs. The full archive audit (`make audit` and `scripts/verify_results.py`) requires those original logs. You can generate fresh deterministic results using the commands below.

Choose the first route that fits what you want to do. Run terminal commands from the folder that contains `demo.py`, `pyproject.toml` and `web/`.

| Goal | Requirements | Start |
|---|---|---|
| See the app without installing anything | A recent desktop browser | Download and open `START_HERE.html` locally. Drive previews may disable scripts. |
| Read a printable walkthrough | A PDF reader | [Research explorer](index.html) (print from the browser) |
| Send new questions, edit memory and compare runs | [uv](https://docs.astral.sh/uv/getting-started/installation/) and the unzipped release | Use the launcher below. |
| Develop the React frontend or run from source | Add Node 22.12+ with npm | The launcher builds a missing frontend. Use `--rebuild` after edits. |
| Run a persistent server | Docker Engine, Compose v2 and local persistent disk | Follow the separate [deployment guide](deploy.md). |

## First launch

1. Extract **all** files. Do not run from the ZIP viewer. On macOS or Linux, use Terminal. On Windows, open the extracted folder and choose **Open in Terminal**. If uv is missing, follow its installer link, open a new terminal and run `uv --version`.
2. Run this command in the folder containing `demo.py`.

```sh
uv run --frozen --python 3.12 python demo.py
```

3. Wait for the server to start. The first run needs network access to download locked dependencies and possibly Python. A fresh clone also downloads frontend dependencies. Offline mode makes no inference API calls.
4. Open [http://127.0.0.1:3100](http://127.0.0.1:3100) on this same computer. Paste only the key shown after **Local demo access key**. Do not share it or include your terminal in screenshots. The demo opens Priya Shah’s fictional account at Northstar Labs.
5. Click **Guide** near the top right. Pick **Compare dates**, then press **Enter**. Click **1** to inspect the March policy. Click **Compare** to see the static retrieval baseline. On narrow screens use the menu for navigation and **View trace** to reveal the inspector.
6. Stop the server with **Ctrl+C**. Restart with the same command and key. The launcher binds only to loopback. The data and key stay in the ignored `.demo/` directory. Keep that directory private.

The standalone HTML replays recorded trials. The server is required to save changes or ask new questions. You do not need a vendor API key unless you explicitly switch to [live mode](MODELS.md).

## Try these questions

| Action | Expected behavior in a fresh demo |
|---|---|
| Ask “Who approves spend now? Who approved it on February 20?” | Three bullets, Ravi now, Maya then, plus an explanation of the March 10 forward. |
| Change General to Finance review and ask “Who approves spend?” | A detailed answer includes when the evidence was recorded. |
| Append “Just this time use a paragraph.” to a question | That turn uses prose. Subsequent questions use the saved style. |
| Send “Maybe concise replies would help.” | A suggestion appears in Memory. Confirm it to apply it. |
| Ask “Who approves hiring on February 20?” | Ada. A correction learned March 7 applies back to February 15. |
| Ask “Who approves hiring as of February 20?” | Jon. The knowledge cutoff also moves back to February 20. |
| Ask “Who approves access?” | Two signed policies conflict. The app asks for clarification. |
| Ask “Who approves travel on 2025-12-31?” | No supported version. The app withholds a name. |
| Use the sliders → Tool simulation → Pause at checkpoint. Ask “Who approves travel?” | Choose **Resume run**. The reply names Elena. Expand the trace to see the transient failure and recovery. |

The sliders also accept separate dates for effective time and knowledge. Use English month names or ISO dates. Attach one or two dates to one approval topic. The fixed clock is March 12, 2026. **Revoke** deactivates a preference. **Delete** removes its source message, edit chain and affected turns, including comparisons and checkpoints. Try destructive exercises in a separate copy.

## Troubleshooting

| Symptom | What to do |
|---|---|
| A link is unavailable, or the HTML shows text | Download the ZIP, extract it and open `START_HERE.html` in a browser with JavaScript enabled. Use the setup instructions below if local scripts are blocked. |
| Server cannot bind port 3100 | Append `--port 3101` to the command and use [the matching port](http://127.0.0.1:3101). |
| No login page | Keep the terminal running. Check [readiness](http://127.0.0.1:3100/readyz). An HTML file opened directly cannot serve the API. |
| Access key is rejected | Use the key from the currently running copy and the matching URL. Sign out before switching demo copies. The browser shares cookies between ports on one host. |
| The key file is gone | Stop the server. Keep a private backup of the entire `.demo/` directory. Restore the matching key from backup, or extract a separate clean copy for a new workspace. Do not seed over an existing database. |
| Frontend missing or stale | Install a supported Node release, confirm `node --version` and `npm --version`, then append `--rebuild`. Refresh the browser. |
| A dependency download fails | Use an authorized network and trusted CA. Do not disable TLS checks. Use managed Python 3.12 if system SQLite lacks FTS5. |
| A comparison looks different | **Compare runs** uses current preferences and fresh execution. **Benchmark** shows the frozen synthetic experiment. An individual case may have different names from the interactive demo. |
| The trace shows a provider error | Relaunch without `--live` for offline use. For intentional live use check [the provider contract](MODELS.md). |

## Developer checks

These commands target a Bash environment with Make, curl, OpenSSL, Git, uv, Python 3.12 and Node.js. Linux is the verified platform. Use WSL for the shell-based suites on Windows. A source build uses `npm ci` and the exact locked Python dependencies. The local launcher can also run separately from the suites.

```sh
make install
# On a fresh test host without Chromium
uv run --frozen playwright install --with-deps chromium
make lint
make verify
make review
uv run --frozen python scripts/check_guide.py
uv run --frozen bash verifier/run.sh
```

- `make verify` runs Python tests, the 120-trial development smoke suite, a production build and the disposable browser journey on port 4173. A failed baseline grade is expected. The smoke suite exits with an error for an S1 regression or infrastructure failure.
- `make audit` builds the standalone page, checks it offline and regrades archived results. The verifier uses port 4191. The container test uses port 3194. See [deployment](deploy.md).
- For explicit server management, set `MEMORY_DB` to a fresh local path and `MEMORY_KEY` to a private random value with at least 32 characters. Run `make build`, `make demo` once, then `make serve`. These targets use a separate database from `demo.py`. For credential rotation, see [deployment](deploy.md).

## Reproduce the study

The 120-case manifest fixes the 24 development and 96 test cases. Each run needs a fresh directory. The following reproduces the full offline test schedule and generates fresh aggregate results.

```sh
uv run --frozen python -m bench.corpus --out results/fixtures
uv run --frozen python -m bench.cli run --config all --split test --repeats 3 --out results/rerun
uv run --frozen python -m bench.cli compare --runs results/rerun/cases.jsonl --out results/regraded
```

For the original two-batch ordering, use `--config primary` and `--config ablations` in separate invocations with different folders. For one strategy, use its ID. The all-system rerun shuffles the combined schedule. IDs, timestamps, latencies and random keys differ. Inputs and expected behaviors stay fixed.

To regrade saved results **without inference**, run the following.

```sh
uv run --frozen python -m bench.cli compare --runs experiments/primary/cases.jsonl experiments/ablations/cases.jsonl --out results/regraded
```

The CSVs include denominators, all terminal failures, cost when measurable and grouped paired intervals. Keep mode, model, version and split consistent. [Data and scoring](data.md) explains how to interpret each field.

## Refresh the release

```sh
uv run --frozen python -m bench.view
make build
uv run --frozen bash tests/journey.sh --screens docs/images
make review
uv run --frozen python scripts/check_guide.py --pdf
```

The first command rebuilds public fictional views from the archived cases. Use it only for the matching corpus. Review the rendered pages and commit your intended changes. From a clean Git checkout with fresh standard build outputs, run `uv run --frozen python scripts/package.py ../agent-memory.zip`. Choose a new filename if an archive already exists. It includes tracked files, the standalone tour and the prebuilt interface. Git history, dependencies, databases and credentials are excluded.
