# CrewAI agents: QA automation, SQLite, web search

| Agent | Tools |
|---|---|
| QA Automation Engineer | inspect_web_page, save_manual_testcases, save_automation_script, run_automation_tests |
| SQLite DBA | describe_database, create_table, insert_rows, update_rows, select_rows, truncate_table |
| Web Researcher | duckduckgo_search, duckduckgo_news |

Model: `gemini-3.5-flash-lite` (change `MODEL` in `.env`).

## Setup
Needs Python 3.10-3.13 and a Gemini API key from https://aistudio.google.com/apikey

```bash
cd crewai_agents
python -m venv .venv
source .venv/bin/activate          # Windows PowerShell: .venv\Scripts\Activate.ps1
pip install -r requirements.txt
playwright install chromium        # Linux: playwright install --with-deps chromium
cp .env.example .env               # Windows: copy .env.example .env
```
Then put your key in `.env`.

## Usage

### 1. QA agent
```bash
python main.py qa --url https://www.saucedemo.com
python main.py qa --url https://www.saucedemo.com \
  --instructions "Test login. Valid user standard_user, password secret_sauce"
python main.py qa --url https://gh-users-search.netlify.app/ --no-run
python main.py run-tests
python main.py run-tests --file test_login.py
```
(On PowerShell, write the command on one line.)

Outputs: `output/manual_testcases.csv` and `.md`, `tests/test_*.py`,
`output/report.html`, and failure screenshots in `output/artifacts/`.
Each run overwrites the manual test case files and report.

### 2. SQLite agent
```bash
python main.py db "Create a users table with id, name, email unique and age"
python main.py db "Insert Asha (asha@x.com, 29) and Ravi (ravi@x.com, 34) into users"
python main.py db "Set Ravi's age to 35"
python main.py db "Show all users"
python main.py db "Truncate the users table"     # asks you to type yes
```
The database is `data/app.db`. SQLite has no TRUNCATE statement, so the tool uses
`DELETE FROM` (AUTOINCREMENT counters are not reset). `AUTO_APPROVE=true` skips
the confirmation.

### 3. Web search agent
```bash
python main.py search "What's new in the latest Playwright for Python release?"
```

## Safety
- Test only applications you are authorized to test, preferably a test environment.
- Generated scripts are real code run on your machine. The import filter and
  removal of secret environment variables reduce risk but are **not a sandbox**.
  For untrusted sites, use `--no-run` and review, or run inside a container/VM.
- Page text and credentials you pass in `--instructions` are sent to Gemini.
  Use test accounts only.

## Troubleshooting
- `429`: Gemini rate limit; wait or raise your quota.
- `Executable doesn't exist`: run `playwright install chromium`.
- DuckDuckGo errors: it rate-limits automated queries; retry later.
- Browser visible: set `HEADLESS=false`.
- Generated tests can be wrong. Review failures before reporting them as bugs.

## Layout
`main.py` (CLI), `crews.py` (tasks), `agents.py`, `config.py`, `tools/`, `tests/`.
