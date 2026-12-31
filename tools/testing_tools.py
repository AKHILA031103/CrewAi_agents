"""Tools for the QA agent: inspect a page, save test cases and scripts, run tests."""
import ast
import csv
import json
import os
import re
import subprocess
import sys

from crewai.tools import tool
from playwright.sync_api import sync_playwright

from config import HEADLESS, OUTPUT_DIR, ROOT, TESTS_DIR

ALLOWED_IMPORTS = {"re", "pytest", "playwright", "datetime", "time", "uuid", "random", "string"}
BLOCKED_NAMES = {"eval", "exec", "open", "__import__", "compile", "globals", "getattr"}
FIELDS = ["id", "title", "type", "priority", "preconditions", "steps", "test_data", "expected_result"]

ELEMENTS_JS = """() => [...document.querySelectorAll(
  'a[href],button,input,select,textarea,[role=button],h1,h2,form')].slice(0, 120).map(e => ({
  tag: e.tagName.toLowerCase(), type: e.getAttribute('type'), id: e.id || null,
  name: e.getAttribute('name'), testid: e.getAttribute('data-testid') || e.getAttribute('data-test'),
  label: e.labels?.[0]?.innerText?.trim() || e.getAttribute('aria-label'),
  placeholder: e.getAttribute('placeholder'), href: e.getAttribute('href'),
  required: e.required || null,
  text: e.tagName === 'FORM' ? null : (e.innerText || '').trim().slice(0, 80),
  visible: !!(e.offsetWidth || e.offsetHeight)
}))"""


@tool("inspect_web_page")
def inspect_web_page(url: str) -> str:
    """Open a URL in a real browser and return its title, final URL, visible text and
    elements (inputs, buttons, links, headings) with attributes usable as locators."""
    if not url.startswith(("http://", "https://")):
        return "ERROR: URL must start with http:// or https://"
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=HEADLESS)
            try:
                page = browser.new_page()
                page.goto(url, wait_until="domcontentloaded", timeout=45000)
                page.wait_for_timeout(2000)
                elements = [{k: v for k, v in e.items() if v not in (None, "")}
                            for e in page.evaluate(ELEMENTS_JS)]
                return json.dumps({"title": page.title(), "url": page.url,
                                   "text": page.inner_text("body")[:2000],
                                   "elements": elements})
            finally:
                browser.close()
    except Exception as exc:
        return f"ERROR: could not inspect page: {exc}"


@tool("save_manual_testcases")
def save_manual_testcases(testcases_json: str) -> str:
    """Save manual test cases to CSV and Markdown. testcases_json is a JSON array of
    objects with keys: id, title, type, priority, preconditions, steps, test_data,
    expected_result."""
    try:
        cases = json.loads(testcases_json)
        assert isinstance(cases, list) and cases
        rows = []
        for case in cases:
            row = {}
            for field in FIELDS:
                value = case.get(field, "")
                row[field] = "\n".join(map(str, value)) if isinstance(value, list) else str(value)
            rows.append(row)
    except Exception as exc:
        return f"ERROR: expected a non-empty JSON array of objects ({exc})"

    OUTPUT_DIR.mkdir(exist_ok=True)
    with open(OUTPUT_DIR / "manual_testcases.csv", "w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDS)
        writer.writeheader()
        for row in rows:
            # stop spreadsheet apps from treating a cell as a formula
            writer.writerow({k: "'" + v if v.startswith(("=", "+", "-", "@")) else v
                             for k, v in row.items()})
    md = ["# Manual test cases", ""]
    for row in rows:
        md += [f"## {row['id']}: {row['title']}"]
        md += [f"**{k.replace('_', ' ').title()}:**\n{row[k]}\n" for k in FIELDS[2:]]
    (OUTPUT_DIR / "manual_testcases.md").write_text("\n".join(md), encoding="utf-8")
    return f"Saved {len(rows)} test cases to output/manual_testcases.csv and .md"


def check_code(code: str) -> str | None:
    """Basic guard for generated code. This is NOT a sandbox."""
    try:
        tree = ast.parse(code)
    except SyntaxError as exc:
        return f"syntax error: {exc}"
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            names = [a.name for a in node.names]
        elif isinstance(node, ast.ImportFrom):
            names = [node.module or "."]
        else:
            names = []
        for name in names:
            if name.split(".")[0] not in ALLOWED_IMPORTS:
                return f"import not allowed: {name}"
        if isinstance(node, ast.Name) and node.id in BLOCKED_NAMES:
            return f"use of '{node.id}' is not allowed"
        if isinstance(node, ast.Attribute) and node.attr.startswith("__"):
            return "dunder attribute access is not allowed"
    return None


@tool("save_automation_script")
def save_automation_script(filename: str, code: str) -> str:
    """Save a pytest-playwright Python script to the tests folder.
    filename must look like test_login.py. code is the complete file content."""
    if not re.fullmatch(r"test_[A-Za-z0-9_]+\.py", filename):
        return "ERROR: filename must match test_<name>.py"
    problem = check_code(code)
    if problem:
        return f"ERROR: script rejected, {problem}. Fix it and save again."
    TESTS_DIR.mkdir(exist_ok=True)
    (TESTS_DIR / filename).write_text(code, encoding="utf-8")
    return f"Saved tests/{filename}"


def run_pytest(filename: str = "") -> str:
    if filename and not re.fullmatch(r"test_[A-Za-z0-9_]+\.py", filename):
        return "ERROR: filename must match test_<name>.py"
    target = TESTS_DIR / filename
    if not target.exists() or not list(TESTS_DIR.glob("test_*.py")):
        return "ERROR: no test scripts found"
    OUTPUT_DIR.mkdir(exist_ok=True)
    cmd = [sys.executable, "-m", "pytest", str(target), "-q", "--tb=short",
           "--browser", "chromium", "--screenshot", "only-on-failure",
           "--output", str(OUTPUT_DIR / "artifacts"),
           f"--html={OUTPUT_DIR / 'report.html'}", "--self-contained-html"]
    if not HEADLESS:
        cmd.append("--headed")
    # keep API keys and other secrets away from generated code
    env = {k: v for k, v in os.environ.items()
           if not re.search(r"KEY|TOKEN|SECRET|PASSWORD", k, re.I)}
    try:
        result = subprocess.run(cmd, cwd=ROOT, env=env, capture_output=True,
                                text=True, timeout=600)
    except subprocess.TimeoutExpired:
        return "ERROR: test run exceeded 10 minutes"
    return (f"exit_code={result.returncode}\n{(result.stdout + result.stderr)[-5000:]}\n"
            f"HTML report: output/report.html")


@tool("run_automation_tests")
def run_automation_tests(filename: str = "") -> str:
    """Run Playwright tests with pytest. Pass a file name such as test_login.py,
    or an empty string to run all tests. Returns the real pytest output."""
    return run_pytest(filename)


# never serve a cached test result
run_automation_tests.cache_function = lambda *args, **kwargs: False
