import argparse


def main():
    parser = argparse.ArgumentParser(description="CrewAI agents: QA, SQLite and web search")
    sub = parser.add_subparsers(dest="command", required=True)

    qa = sub.add_parser("qa", help="generate test cases and scripts for a URL, then run them")
    qa.add_argument("--url", required=True)
    qa.add_argument("--instructions", default="", help="focus areas, test accounts, etc.")
    qa.add_argument("--no-run", action="store_true", help="generate only, so you can review")

    run = sub.add_parser("run-tests", help="run saved scripts (no LLM needed)")
    run.add_argument("--file", default="")

    sub.add_parser("db", help="natural-language SQLite request").add_argument("request")
    sub.add_parser("search", help="research with DuckDuckGo").add_argument("query")
    args = parser.parse_args()

    if args.command == "run-tests":
        from tools.testing_tools import run_pytest
        print(run_pytest(args.file))
        return

    from crews import run_db, run_qa, run_search
    if args.command == "qa":
        result = run_qa(args.url, args.instructions, execute=not args.no_run)
    elif args.command == "db":
        result = run_db(args.request)
    else:
        result = run_search(args.query)
    print("\n=== RESULT ===\n", result)


if __name__ == "__main__":
    main()
