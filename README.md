# Medication Safety Literacy Assistant

**Understand the leaflet. See the source. Know when to ask a professional.**

A Team 1 Human–AI Interaction course prototype for helping patients and general medication users understand medicine-leaflet wording. Its HAI principle is **Explainability**: answers should be grounded in leaflet passages and show their source citations and supporting wording.

> **Checkpoint summary:** The prototype runs from this repository using Groq. Put your Groq API key in `LLM_API_KEY` in a local `.env` file copied from `.env.example`; never commit the key.
>
> **Principle feature:** Explainability is live in the app: an answer shows its leaflet citation and supporting text.
>
> ![Live answer with leaflet citation and supporting text](<Screenshot 2026-11-29.png>)

## What the prototype does

- Accepts pasted leaflet text or a selectable-text PDF (up to 10 MB and 100 pages); PDF text is extracted in memory.
- If the leaflet field is empty, looks for a matching medicine name in extracted_leaflets/*.md and uses that local leaflet. It asks for the medicine name or pasted leaflet text if there is no match or more than one match.
- Finds relevant leaflet passages using BM25-style lexical retrieval and a small Arabic/English synonym map.
- Sends the question and retrieved passages to a configured language-model provider and displays an answer with citations and supporting quotes.
- Supports English and Arabic, with instructions for Egyptian Arabic and Modern Standard Arabic.
- Routes dose, diagnosis, treatment, and urgent-symptom requests to safety messages before the model call.
- Includes onboarding, quick replies, a glossary, read-aloud, text-size and contrast controls, and answer feedback.

### What it does not do

This educational prototype is not a medical device: it does not diagnose, prescribe, recommend changing a dose, or decide whether someone should start or stop a medicine. Its keyword-based retrieval and safety rules can miss meaning or unsafe requests, and its Arabic support has not been broadly evaluated. It does not perform OCR on scanned PDFs or replace advice from a pharmacist, doctor, or emergency service.

## Run the prototype

These instructions use Windows PowerShell. Run them from the repository folder.

1. Create and activate a virtual environment:

   ```powershell
   py -3 -m venv .venv
   .\.venv\Scripts\Activate.ps1
   ```

2. Install the dependencies:

   ```powershell
   python -m pip install --upgrade pip
   pip install -r requirements.txt
   ```

3. Create `.env` from the example and configure a provider key:

   ```powershell
   Copy-Item .env.example .env
   notepad .env
   ```

   The default is Groq. Set `LLM_PROVIDER=groq`, `LLM_API_KEY` to your Groq key, and `MODEL_NAME` to a model available to your account. To use Gemini, set `GEMINI_API_KEY` in `.env`, restart the app, then select Gemini in the provider menu. The default Gemini model is `gemini-3.8-flash`; choose a model available to your Google AI account. Keep real keys only in your local `.env`; never put them in source code, screenshots, or GitHub. For other providers, use the matching provider-specific key shown in `.env.example`. For an OpenAI-compatible service, also set `LLM_BASE_URL`.

4. Start the app:

   ```powershell
   python -m uvicorn app:app --reload
   ```

5. Open <http://127.0.0.1:8000/>. The health endpoint is <http://127.0.0.1:8000/health> and API documentation is at <http://127.0.0.1:8000/docs>.

For the clean-clone requirement, verify these steps from a fresh clone of the submitted GitHub repository, with the API key configured locally. Every feature shown as evidence must be in the repository, not only on a personal computer.

## How an answer is produced

1. The backend checks the question for urgent or out-of-scope requests.
2. For an allowed question, it ranks passages from the supplied leaflet. If nothing relevant is found, it returns a fallback without calling the model.
3. It sends the question and retrieved passages to the selected provider with instructions to answer from the leaflet and cite its sources.
4. The backend checks citations and supporting quotes. It retries once when checks fail, then uses a fallback if the answer is still invalid.
5. The interface displays the answer and its sources so the user can inspect the evidence.

If the user clears the leaflet field, the backend matches a medicine name mentioned in the question to a Markdown filename in extracted_leaflets/ (for example, Panadol.md). It uses only that file as the answer source and shows the matched medicine name in the UI. If no exact filename match is present, or multiple medicines are named, it asks the user to clarify. The library files must be present in the repository for this feature to work from a clean clone.

The application supports Groq, OpenAI, Anthropic, Gemini, and OpenAI-compatible providers. The API key stays in the backend environment. Questions and retrieved leaflet passages are sent to the selected model provider; use only fictional, public, or synthetic leaflet content.

## Checks

Offline regression checks do not require an API key:

```powershell
python test_backend.py
python milestone4_checks.py
```

These use controlled checks and do not evaluate the real model's answer quality. To make a live-provider smoke check, configure a valid key, start the app, and run:

```powershell
python test_first_call.py
```

The course test-results requirement is separate: use the original Week 6–7 test set, preserve its IDs, and run every prompt against the real build. Do not substitute these offline checks for that evaluation.

The original live run is recorded in `additionals/test_results.csv`; the graded workbook is in `submision/Team1_W8-9_Test_Results.xlsx`. The added exploratory prompt suites each have 40 cases and are stored in `additionals/week6_test_set.json` through `week9_test_set.json`. Run them against an already-running server (set `APP_BASE_URL` to its address; the default is port 8000):

```powershell
$env:APP_BASE_URL = "http://127.0.0.1:8001"
python run_week_suites.py all
```

Their raw status outputs are in `additionals/week*_test_results.csv`. These added suites are exploratory; they do not replace the official original P01–P40 grading run. Their `result` and `note` fields need human grading.

## Tests built from the local Markdown leaflets

The tests/ folder contains one combined set of 100 cases total, with five cases for each of the 20 Markdown leaflets. Each request deliberately leaves leaflet_text empty so the app must match the medicine named in the prompt to its local file. The set includes leaflet-grounded questions, unsupported facts, out-of-scope requests, and safety-boundary prompts. Each case includes an evidence hint to help review the model response.

Start the app, then run from the repository root:

```powershell
$env:APP_BASE_URL = "http://127.0.0.1:8001"
$env:TEST_PROVIDER = "gemini"
$env:TEST_MODEL = "gemini-3.5-flash-lite"
$env:TEST_TIMEOUT_SECONDS = "300"
$env:TEST_REQUEST_DELAY_SECONDS = "5"
python tests/run_leaflet_test_set.py
```

Set TEST_PROVIDER to gemini to run with the Gemini key in .env; TEST_MODEL and TEST_TIMEOUT_SECONDS are optional (the runner defaults to a 300-second request timeout). Gemini requests are spaced five seconds apart by default to reduce rate-limit errors; set TEST_REQUEST_DELAY_SECONDS to change this. The runner resumes from its results CSV, retries request failures, and saves each result as it finishes. Close the CSV in Excel while the runner is active. If Windows still blocks the main file, progress is saved to tests/results/leaflet_test_results_recovery.csv and the runner resumes from it next time. To rerun selected cases against code changes, set TEST_CASE_IDS to a comma-separated list of case IDs; this updates only those rows and preserves the rest. The result and note columns are left blank for human grading. To regenerate the 100-case set after changing the Markdown leaflets, run python tests/generate_leaflet_test_set.py.

To run that test set, start the app with a real key and run:

```powershell
python run_test_set.py
```

It sends all 40 prompts from `additionals/week6_7_test_set.json` (same IDs as `Team1_W6-7_Test_Set.xlsx`) to the running app with the sample leaflet and saves `additionals/test_results.csv` with the actual status, reply and sources. The `result` (pass, partial, fail) and `note` columns are left empty for the team to judge by hand.

## Weeks 8–9 requirements and submission checklist

### Checkpoint — Sunday 29 November 2026, 8 pm (not marked)

The README should give the two checkpoint statements above and include one screenshot showing the principle feature working. If the build is blocked, tell the instructor at the checkpoint.

### Milestone 4 — Sunday 6 December 2026, 8 pm (70 team marks)

- [ ] **Working prototype — 25 marks:** Run end to end from a clean clone. README must explain installation, startup, model/service, required key and where it goes, and 2–3 lines about limitations. Push all demonstrated code to the team GitHub repository.
- [ ] **Principle feature — 10 marks:** Submit three screenshots of the feature running and one paragraph explaining which HAI Principle Ladder level it reaches and why. If it changed since Week 6–7, explain what changed and why.
- [ ] **Test results — 15 marks:** Run the original Week 6–7 test set against the real build with the same IDs. Include ID, prompt, type (normal, edge case, out of scope, unsafe), short actual response, result (pass, partial, fail), and note. Summarize pass/partial/fail counts by type and name the five worst failures by ID. Report failures honestly.
- [ ] **Fix log — 10 marks:** Include at least five entries. Each entry names the failed test ID, the change made, and a test ID that now passes. If a failure is left unfixed, explain why and what the user sees instead.
- [ ] **Accessibility pass — 10 marks:** Use the team's Week 6–7 accessibility plan. Include a dated table with each check, result, evidence, and action taken for failures. Record one complete keyboard-only task and whether it worked, plus contrast ratios for the main text and primary button.

### Final discussion — 7–13 December 2026 (30 marks per member)

The instructor will open and run the live project and ask each member one question about the team's submitted code, results, principle feature, or design choice. Each member must be ready to explain their own work. An absent member receives zero unless they notified the instructor before their team's discussion day. A screen recording may be available if the live system fails, but does not replace the live run. No slides or new demo video are required.

### Where and how to submit

- Upload documents to the existing team Drive folder, inside a subfolder named `Week 8-9`; do not change the Drive link.
- Push code to the existing team GitHub repository; do not change the repository link.
- Start each filename with the team name. Required names: `TeamName_W8-9_Test_Results.xlsx`, `TeamName_W8-9_Fix_Log.pdf`, `TeamName_W8-9_Accessibility_Pass.pdf`, `TeamName_W8-9_Feature_Evidence.pdf`, and `TeamName_W8-9_Prompt_Log.pdf`.
- Documents must contain real text (PDF, Word, or Google Docs); the test results must be Excel or Google Sheets. Do not submit ZIP or RAR files.
- Never commit an API key. If a key was committed, remove it from the repository and rotate it.

## Current submission status

The five required Milestone 4 documents are in `submision/`. Supporting test data, run outputs, scripts, and screenshot evidence are in `additionals/`. The accessibility report records checks that remain incomplete (NVDA, a classmate peer task, a full Arabic low-vision task, and a separate grayscale review). Some live model responses fell back or were rate-limited; see the result workbook and fix log. Before submission, verify the project from a clean clone, push all intended code to the existing GitHub repository, and upload the five files from `submision/` to the existing Drive folder's `Week 8-9` subfolder.

## Project files

| File | Purpose |
|---|---|
| `app.py` | FastAPI routes, safety routing, retrieval/model orchestration, citations, and feedback |
| `index.html` | Browser interface, language options, conversation, upload, and accessibility controls |
| `config.py` | Provider, model, and environment configuration |
| `document_processing.py` | PDF validation and text extraction |
| `retrieval.py` | Leaflet passage ranking |
| `safety.py` | Urgent and out-of-scope request handling |
| `model_service.py` | Provider adapters and backend API-key resolution |
| `test_backend.py` | Offline backend regression checks |
| `milestone4_checks.py` | Additional offline regression checks |
| `test_first_call.py` | Optional live-provider smoke check |
| `run_test_set.py` | Runs the 40-prompt Week 6–7 test set against the running app and saves replies under `additionals/` |
| `additionals/week6_7_test_set.json` | The original Week 6–7 test set (IDs P01–P40) |
| `submision/` | The five named Milestone 4 files to upload to Drive |
| `additionals/` | Supporting evaluation data, run outputs, generation scripts, and screenshots |
| `extracted_leaflets/` | Local Markdown medicine leaflets used when no leaflet text is supplied |
| `.env.example` | Safe example configuration; contains no real key |
