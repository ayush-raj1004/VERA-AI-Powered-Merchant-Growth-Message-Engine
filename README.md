# Magicpin AI Challenge — VERA

A deterministic, context-grounded AI messaging engine built for the Magicpin AI Challenge.

The system uses category, merchant, customer, and trigger context to generate relevant merchant/customer communication. The core engine is deterministic Python logic. Local LLM evaluation uses Ollama with `llama3.2:3b`, so an OpenAI API key is not required for the current setup.

## 1. Technology Stack

- Python 3.11+
- FastAPI
- Uvicorn
- Ollama
- Llama 3.2 3B
- Python-based canonical tests
- Local LLM judge simulator

## 2. Project Structure

```text
magicpin-ai-challenge/
├── app/
│   ├── __init__.py
│   ├── main.py
│   ├── state.py
│   ├── engine.py
│   └── composer.py
├── dataset/
│   ├── categories/
│   ├── merchants_seed.json
│   ├── customers_seed.json
│   └── triggers_seed.json
├── tests/
│   └── run_pairs.py
├── judge_simulator.py
├── test_category_context.json
├── requirements.txt
└── README.md
```

## 3. Requirements

Recommended:

```text
Windows 10 / Windows 11
Python 3.11+
Ollama
```

## 4. Installation

Open PowerShell:

```powershell
cd F:\magicpin-ai-challenge
```

Create a virtual environment:

```powershell
python -m venv .venv
```

Activate it:

```powershell
.\.venv\Scripts\Activate.ps1
```

If PowerShell blocks activation:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\.venv\Scripts\Activate.ps1
```

Install dependencies:

```powershell
python -m pip install --upgrade pip
pip install -r requirements.txt
```

## 5. Configure Ollama

Check Ollama:

```powershell
ollama --version
```

If PowerShell cannot find it:

```powershell
Test-Path "$env:LOCALAPPDATA\Programs\Ollama\ollama.exe"
```

If the result is `True`:

```powershell
$env:Path += ";$env:LOCALAPPDATA\Programs\Ollama"
```

Check again:

```powershell
ollama --version
```

## 6. Download the Local LLM

Pull the required model:

```powershell
ollama pull llama3.2:3b
```

Verify:

```powershell
ollama list
```

You should see:

```text
llama3.2:3b
```

Test Ollama:

```powershell
Invoke-RestMethod http://localhost:11434/api/tags
```

Optional manual test:

```powershell
ollama run llama3.2:3b
```

Type:

```text
say READY
```

Expected:

```text
READY
```

Exit with:

```text
/bye
```

## 7. Start the Backend

Open PowerShell:

```powershell
cd F:\magicpin-ai-challenge
```

Start FastAPI:

```powershell
python -m uvicorn app.main:app --host 127.0.0.1 --port 8080
```

Keep this terminal running.

Backend:

```text
http://127.0.0.1:8080
```

## 8. Check Backend Health

Open a second PowerShell terminal:

```powershell
cd F:\magicpin-ai-challenge
```

Run:

```powershell
Invoke-RestMethod http://127.0.0.1:8080/v1/healthz
```

Expected:

```text
status
------
ok
```

A fresh server may show zero loaded contexts. This is normal; the judge pushes contexts during evaluation.

## 9. Check Metadata

```powershell
Invoke-RestMethod http://127.0.0.1:8080/v1/metadata | ConvertTo-Json -Depth 10
```

## 10. Test Context API

The project includes:

```text
test_category_context.json
```

Do not execute the JSON file directly.

Use:

```powershell
$body = Get-Content ".\test_category_context.json" -Raw
```

Then:

```powershell
Invoke-RestMethod `
    -Uri "http://127.0.0.1:8080/v1/context" `
    -Method Post `
    -ContentType "application/json; charset=utf-8" `
    -Body $body | ConvertTo-Json -Depth 10
```

A successful response contains:

```json
{
  "accepted": true,
  "ack_id": "ack_dentists_v1",
  "stored_at": "..."
}
```

If an equal or older version was already stored, `stale_version` is expected behavior.

## 11. Run Canonical Tests

Run:

```powershell
python tests\run_pairs.py
```

Expected:

```text
PASSED : 30/30
FAILED : 0/30
```

The current implementation passes all 30 canonical tests.

## 12. Run the LLM Judge

Make sure:

1. FastAPI is running on port `8080`.
2. Ollama is installed.
3. `llama3.2:3b` is available.

Run:

```powershell
python judge_simulator.py
```

The judge checks:

- Ollama server
- Model availability
- LLM connection
- Backend health
- Metadata
- Context loading
- Generated messages

Expected context push:

```text
[PASS] category/dentists
[PASS] category/gyms
[PASS] category/pharmacies
[PASS] category/restaurants
[PASS] category/salons

[PASS] merchant/m_001_drmeera_dentist_delhi
[PASS] merchant/m_002_bharat_dentist_mumbai
[PASS] merchant/m_003_studio11_salon_hyderabad
[PASS] merchant/m_004_glamour_salon_pune
[PASS] merchant/m_005_pizzajunction_restaurant_delhi
```

Then:

```text
[PASS] All contexts pushed
```

## 13. Evaluation Criteria

The local LLM judge scores messages on:

```text
Specificity
Category Fit
Merchant Fit
Decision Quality
Engagement
```

Each category is scored from 0–10, for a maximum of 50.

## 14. Current Validation

Canonical tests:

```text
PASSED : 30/30
FAILED : 0/30
```

LLM judge:

```text
Messages scored: 24

Avg Specificity        7/10
Avg Category Fit       9/10
Avg Merchant Fit       9/10
Avg Decision Quality   8/10
Avg Engagement         8/10

AVERAGE SCORE: 41/50 (82%)

EXCELLENT
```

## 15. API Endpoints

### `GET /v1/healthz`

Checks backend health.

### `GET /v1/metadata`

Returns project metadata.

### `POST /v1/context`

Stores a versioned category, merchant, customer, or trigger context.

Example:

```json
{
  "scope": "category",
  "context_id": "dentists",
  "version": 1,
  "delivered_at": "2026-08-23T14:00:00Z",
  "payload": {
    "slug": "dentists",
    "display_name": "Dentists"
  }
}
```

### `POST /v1/tick`

Processes available triggers.

Example:

```json
{
  "available_triggers": [
    "trigger_id"
  ]
}
```

### `POST /v1/reply`

Processes a merchant reply.

Example:

```json
{
  "message": "Ok lets do it. Whats next?"
}
```

## 16. Behaviour

### Positive intent

Examples:

```text
yes
okay
ok
sure
let's do it
go ahead
please do
```

### Opt-out

Examples:

```text
stop
not interested
don't message
do not message
unsubscribe
```

The bot ends the conversation.

### Auto-replies

Repeated automated replies trigger progressively longer waits and eventually end the conversation.

Example sequence:

```text
1st auto-reply → WAIT 14400 seconds
2nd auto-reply → WAIT 86400 seconds
repeated auto-reply → END
```

## 17. Troubleshooting

### `ollama` is not recognized

```powershell
Test-Path "$env:LOCALAPPDATA\Programs\Ollama\ollama.exe"
```

If `True`:

```powershell
$env:Path += ";$env:LOCALAPPDATA\Programs\Ollama"
```

### Model missing

```powershell
ollama list
ollama pull llama3.2:3b
```

### Ollama connection failure

```powershell
Invoke-RestMethod http://localhost:11434/api/tags
```

### Backend connection failure

```powershell
Invoke-RestMethod http://127.0.0.1:8080/v1/healthz
```

Start it if necessary:

```powershell
python -m uvicorn app.main:app --host 127.0.0.1 --port 8080
```

### Port 8080 already in use

```powershell
netstat -ano | findstr :8080
```

Then, if needed:

```powershell
taskkill /PID <PID> /F
```

### `stale_version`

This means an equal or newer context version is already stored. Restarting the FastAPI server resets the in-memory state.

## 18. Recommended Final Test

### Terminal 1

```powershell
cd F:\magicpin-ai-challenge
$env:Path += ";$env:LOCALAPPDATA\Programs\Ollama"
python -m uvicorn app.main:app --host 127.0.0.1 --port 8080
```

Keep it running.

### Terminal 2

```powershell
cd F:\magicpin-ai-challenge
$env:Path += ";$env:LOCALAPPDATA\Programs\Ollama"

ollama list

Invoke-RestMethod http://localhost:11434/api/tags

Invoke-RestMethod http://127.0.0.1:8080/v1/healthz

python tests\run_pairs.py

python judge_simulator.py
```

Expected:

```text
PASSED : 30/30
FAILED : 0/30

AVERAGE SCORE: 41/50 (82%)

EXCELLENT
```

## 19. Security

Do not commit API keys, passwords, or secrets.

Never commit:

```text
OPENAI_API_KEY=sk-...
```

The current Ollama setup does not require an OpenAI API key.

If an API key was previously exposed, revoke it before submission.

## 20. Final Submission Checklist

- [ ] Python environment works
- [ ] Dependencies installed
- [ ] FastAPI starts
- [ ] `/v1/healthz` returns `ok`
- [ ] `/v1/metadata` works
- [ ] Ollama is installed
- [ ] `llama3.2:3b` is installed
- [ ] Ollama API responds
- [ ] Canonical tests pass `30/30`
- [ ] LLM judge connects
- [ ] Context push succeeds
- [ ] Full evaluation completes
- [ ] No API keys are committed
- [ ] No secrets are included

## 21. Architecture

```text
                 ┌──────────────────────┐
                 │   Dataset / Context  │
                 └──────────┬───────────┘
                            │
                            ▼
                 ┌──────────────────────┐
                 │    FastAPI API       │
                 │ /context /tick       │
                 │ /reply /healthz      │
                 └──────────┬───────────┘
                            │
                            ▼
                 ┌──────────────────────┐
                 │    VeraState         │
                 │ Context + Conversation│
                 │ + Suppression State  │
                 └──────────┬───────────┘
                            │
                            ▼
                 ┌──────────────────────┐
                 │ Deterministic Engine │
                 │      + Composer      │
                 └──────────┬───────────┘
                            │
                            ▼
                 ┌──────────────────────┐
                 │ Generated Actions    │
                 └──────────┬───────────┘
                            │
                 LLM Evaluation only
                            │
                            ▼
                 ┌──────────────────────┐
                 │       Ollama         │
                 │    llama3.2:3b       │
                 └──────────────────────┘
```

## 22. Conclusion

VERA provides:

- Context-aware composition
- Merchant-specific messaging
- Customer-aware recall
- Trigger-based actions
- Intent detection
- Auto-reply handling
- Opt-out protection
- Suppression support
- Versioned context management
- Local LLM evaluation

Current validation:

```text
Canonical Tests: 30/30
LLM Judge:       41/50 (82%)
Rating:          EXCELLENT
```
