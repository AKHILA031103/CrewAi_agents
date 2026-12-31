from datetime import date

from crewai import Crew, Process, Task

from agents import db_agent, qa_agent, search_agent



def run_qa(url: str, instructions: str = "", execute: bool = True):
    agent = qa_agent()
    manual = Task(
        description="Inspect {url} with inspect_web_page (also inspect up to 3 key linked "
                    "pages of the same site). Write 8-15 manual test cases covering "
                    "positive, negative, boundary and UI scenarios, then save them with "
                    "save_manual_testcases. Extra instructions: {instructions}",
        expected_output="Confirmation of saved test cases and a short list of their titles",
        agent=agent)
    automate = Task(
        description="Automate the reliable, non-destructive test cases for {url} as one "
                    "pytest-playwright file and save it with save_automation_script. Rules: "
                    "sync API; use the `page` fixture; `from playwright.sync_api import Page, "
                    "expect`; navigate with full URLs; prefer data-testid, role and label "
                    "locators; assert with expect(); no sleeps; include the test case id in "
                    "each function name. Only use imports: re, pytest, playwright, datetime, "
                    "time, uuid, random, string. Do not invent elements or credentials that "
                    "are not on the page or in: {instructions}",
        expected_output="The saved script file name and the test case ids it covers",
        agent=agent, context=[manual])
    tasks = [manual, automate]
    if execute:
        tasks.append(Task(
            description="Run the saved script with run_automation_tests. If failures are "
                        "caused by wrong locators or script mistakes, inspect again, fix, "
                        "save and rerun, at most twice. Never weaken an assertion just to "
                        "pass; report likely application defects as failures.",
            expected_output="Pass and fail counts, failure reasons and the report path",
            agent=agent, context=[automate]))
    return Crew(agents=[agent], tasks=tasks, process=Process.sequential, verbose=True).kickoff(
        inputs={"url": url, "instructions": instructions or "none"})


def run_db(request: str):
    agent = db_agent()
    task = Task(description="Database request: {request}",
                expected_output="What was done, with row counts or data from the tools",
                agent=agent)
    return Crew(agents=[agent], tasks=[task], verbose=True).kickoff(inputs={"request": request})


def run_search(query: str):
    agent = search_agent()
    task = Task(description="Today is {today}. Research and answer: {query}",
                expected_output="A concise answer followed by source URLs",
                agent=agent)
    return Crew(agents=[agent], tasks=[task], verbose=True).kickoff(
        inputs={"query": query, "today": date.today().isoformat()})
