# Jarvis

A personal AI agent for one person on one Windows machine, built on the Anthropic Messages API.
It runs a tool-use agent loop that can read the system, manage files in allowed folders, open apps and remember facts. Every risky action goes through a human confirmation step first.

> Code identifiers, docs and the UI are in Brazilian Portuguese. This README is in English.

## Highlights

- **Agent loop with tool use** (`jarvis/laco.py`, `jarvis/cerebro/`). A main Claude model handles reasoning and a cheaper model writes summaries. Cost is tracked per call, including prompt caching, with a daily cap and a per-task cap (`jarvis/gasto.py`).
- **Human in the loop** (`jarvis/portao.py`). Tools are classified by risk. Yellow and red actions wait for an explicit yes, and pending confirmations expire.
- **Kill switch.** The Stop button, the Esc key or typing "para tudo" interrupts the response, the agent loop and the running tool. Stop also voids open confirmations and cancels a scheduled restart.
- **Secrets stay out of reach.** The API key lives in the Windows Credential Manager (`jarvis/cofre.py`). Secrets are masked before anything is logged (`jarvis/mascara.py`). Every action leaves an audit trail (`jarvis/auditoria.py`).
- **Local only.** The HTTP server binds to `127.0.0.1` and requires an access code that changes on every launch (`jarvis/servidor.py`). The UI opens in a separate browser profile with no extensions.
- **Long-term memory** (`jarvis/memoria.py`). Facts are stored in SQLite and only the relevant ones are added to the context.
- **Optional bridge to a coding-agent canvas** (`jarvis/maestro/`). It pairs over a local TLS channel with a pinned key fingerprint. An outbound filter checks every message and refuses unsafe ones instead of rewriting them.
- **Simulation mode and a test brain.** You can try the whole flow without an API key and without real side effects.

## Stack

Python 3.13. The official `anthropic` SDK is the only third-party dependency, and the rest is the standard library. The front end is vanilla HTML, CSS and JavaScript (`jarvis/web/`). Windows integration uses `ctypes` (`jarvis/ferramentas/win32.py`).

## Running

```powershell
uv venv --python 3.13 .venv
.venv\Scripts\python -m pip install -r requirements.lock
.venv\Scripts\python -m jarvis conferir                  # environment check
.venv\Scripts\python -m jarvis iniciar --cerebro-teste   # no API key, no network
.venv\Scripts\python -m jarvis                           # real mode (key in Credential Manager)
```

Settings: see `config.exemplo.json` and `docs/ENTREGA.md`.

## Tests

```powershell
.venv\Scripts\python -m unittest discover -s tests -t . -v
```

There are 1,031 tests. They use fakes for the Win32 layer, the model and the canvas channel (`tests/falso.py`, `tests/win_falso.py`, `tests/wire_falso.py`).

## Docs

- `docs/ENTREGA.md`: user guide, including how to stop the agent and how to remove it completely.
- `docs/superpowers/`: specs and plans written before implementation.
- `pesquisa/`: research notes with independent verification passes.

## License

MIT. See [LICENSE](LICENSE).
