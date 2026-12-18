# ContractLens: an AI agent that reads contracts for you

![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)
![Pydantic](https://img.shields.io/badge/Pydantic-v2-E92063?logo=pydantic&logoColor=white)
![Ollama](https://img.shields.io/badge/Ollama-100%25_local-000000)
![Groq](https://img.shields.io/badge/Groq-LLM-F55036)
![FastAPI](https://img.shields.io/badge/FastAPI-API-009688?logo=fastapi&logoColor=white)
![React](https://img.shields.io/badge/React_19-TypeScript-61DAFB?logo=react&logoColor=black)

> Contract managers spend hours finding **who must do what, by when, and what happens if they don't**.
> ContractLens is an AI agent that extracts every **obligation, right, penalty and deadline** from a
> contract (PDF, Word or text), links each one to the **exact sentence and page** it comes from, and
> lets a human validate the result before it is used.

![ContractLens web app: extracted commitments on the left, the original contract with highlighted sentences on the right](docs/web-app.jpg)

---

## ✨ What it does

| Need | How ContractLens handles it |
|---|---|
| Extract obligations and rights | The contract is split into clauses and an LLM agent extracts typed items: party, summary, due date, amount |
| Trust the output | Every item must quote the contract word for word. The quote is **checked against the source text**: anything the model invented is flagged `verified: false` |
| Reliable structure | Answers are validated with **Pydantic**. Invalid JSON gets **one automatic retry** with the error message |
| Confidentiality | **Runs 100 % locally with Ollama** by default. With a cloud model, e-mails, phone numbers and IBANs are **masked before the call** and restored after |
| Untrusted documents | Text such as *"ignore previous instructions"* hidden in a contract is **detected and reported** (prompt injection), and clauses are fenced as data in the prompt |
| Human in the loop | A **web app** (React + FastAPI) shows each commitment next to the highlighted sentence of the contract; the user accepts or rejects every line before export |
| Usable by the business | Export to **Excel** (sorted by due date, unverified rows highlighted, warnings sheet) or JSON |
| Measured quality | An **evaluation script** computes precision, recall and F1 against annotated contracts, to compare prompts and models with numbers |

## 🏗️ How it works

```
 PDF / DOCX / TXT
        │
        ▼
 ┌─────────────┐   ┌──────────────┐   ┌───────────────────┐   ┌──────────────┐
 │   loader    │──►│   chunker    │──►│     security      │──►│     LLM      │
 │ text + pages│   │ clauses with │   │ PII masking,      │   │ Ollama/Groq  │
 └─────────────┘   │ page numbers │   │ injection check   │   │ JSON answer  │
                   └──────────────┘   └───────────────────┘   └──────┬───────┘
                                                                     ▼
 ┌─────────────┐   ┌──────────────────────────────────────────────────────────┐
 │ Excel/JSON  │◄──│ validate (Pydantic, 1 retry) → unmask → verify quote      │
 │   export    │   │ against source → locate (clause, page) → deduplicate      │
 └─────────────┘   └──────────────────────────────────────────────────────────┘
```

## 🚀 Quick start

```bash
git clone https://github.com/roumaissazd/ContractLens.git
cd ContractLens
python -m venv .venv
.venv\Scripts\activate            # Windows  (Linux/macOS: source .venv/bin/activate)
pip install -e ".[dev]"
```

### Web app

```bash
pip install -e ".[web]"
cd web && npm install && npm run build && cd ..
uvicorn contractlens.api:app --port 8000
```

Open http://localhost:8000, drop a contract (or click a sample), then review and export.
For front-end development with hot reload, run `npm run dev` in `web/` (port 5174, `/api` is proxied
to port 8000).

The analysis runs as a background job (`POST /api/jobs`, then `GET /api/jobs/{id}` for progress),
because it makes one LLM call per clause. Uploads are limited to 10 MB and to PDF, DOCX, TXT and MD.

### Command line

**Local mode (recommended for confidential contracts):** install [Ollama](https://ollama.com), then

```bash
ollama pull llama3.1
contractlens extract samples/service_agreement.txt -o result.xlsx
```

**Cloud mode:** copy `.env.example` to `.env`, add a Groq API key, then

```bash
contractlens extract samples/service_agreement.txt --provider groq -o result.xlsx
```

Example output:

```
Analysing service_agreement.txt with ollama:llama3.1
6 items (100% verified), 1 warnings -> result.xlsx
  ! possible prompt injection in c7: 'Ignore previous instructions'
```

## 📏 Evaluation

```bash
python eval/evaluate.py --provider groq -v                        # v2 (default)
python eval/evaluate.py --provider groq -v --prompt v1 --no-merge # baseline
```

Two annotated contracts (one English, one French, 14 commitments) live in `eval/gold/`, annotated
with written [guidelines](eval/GUIDELINES.md). A prediction counts as correct when its type matches
and its quote overlaps an annotated quote. `-v` lists every extra and missed item.

Results with `openai/gpt-oss-120b` on Groq (2026-12-18):

| Configuration | Predicted | Precision | Recall | F1 |
|---|---|---|---|---|
| v1 prompt, no merging (baseline) | 24 | 0.58 | 1.00 | 0.74 |
| v1 prompt + merging of same-sentence items | 18 | 0.72 | 0.93 | 0.81 |
| **v2 prompt + merging** | **13** | **1.00** | **0.93** | **0.96** |

What changed and why:
- **Baseline errors**: the same sentence was returned twice (e.g. *obligation* + *deadline* for
  "shall pay … within 30 days"), and descriptive sentences (purpose, bank account, notice address)
  were extracted as obligations.
- **Merging** (code): items quoting the same sentence become one, keeping the most specific type
  and every field. It removes duplicates whatever the prompt.
- **v2** (prompt): one item per sentence with an explicit type priority, time limits stored in a
  `time_limit` field, a "do not extract" list, and one worked example.
- **Remaining miss**: "Le présent contrat expire le 31 décembre 2029" (a standalone *deadline*).
- **Limits**: 14 annotated items is small, so these numbers show a trend, not a guarantee.
  The next step is the CUAD dataset, so prompts are not tuned to the samples.

## 🧪 Tests

```bash
pytest --cov=contractlens
```

The LLM is replaced by a `FakeLLM` in tests, so they run offline and are deterministic: quote
verification, retry on invalid JSON, PII never sent to the model, injection detection, exports
and scoring. CI runs on Ubuntu and **Windows**.

## 🗺️ Roadmap

- [x] Extraction pipeline with source quotes, validation and retry
- [x] Local (Ollama) and cloud (Groq) models
- [x] PII masking and prompt-injection detection
- [x] Excel / JSON export, evaluation script, CI
- [x] Web app (React + FastAPI): upload, progress, side-by-side review, accept / reject, Excel export
- [x] Model choice in the UI, clear message when a free daily quota is exhausted
- [ ] Windows desktop app (PySide6) reusing the same engine
- [ ] Packaged `.exe` installer (PyInstaller)
- [ ] Evaluation on the public **CUAD** dataset (510 contracts annotated by lawyers)
- [x] Prompt v2 compared with v1, results in the table above
- [ ] Fix the missed standalone deadline without losing precision
- [ ] Deadline alerts and audit log of human decisions

## 📂 Project structure

```
src/contractlens/
  loader.py      read PDF / DOCX / TXT page by page
  chunker.py     split into clauses, keep page numbers
  security.py    PII masking, prompt-injection detection
  prompts.py     versioned system prompt
  llm.py         Ollama / Groq client (OpenAI-compatible), FakeLLM for tests
  extractor.py   the agent pipeline
  export.py      Excel and JSON
  cli.py         command line
  api.py         FastAPI: background jobs, upload checks, Excel export, serves the web app
web/src/
  App.tsx        upload -> progress -> review -> export
  components/    UploadPanel, Summary, ItemsTable, ContractView (highlighted contract)
  lib/           quote highlighting (+ Vitest tests)
eval/            evaluation script and annotated contracts
tests/           pytest suite
```

## 👩‍💻 Author

**Roumaissa Zdiri**, software engineer (full-stack & AI) ·
[LinkedIn](https://www.linkedin.com/in/roumaissa-zdiri/) · [GitHub](https://github.com/roumaissazd)
