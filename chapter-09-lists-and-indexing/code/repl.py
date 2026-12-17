"""Interactive REPL for the Chapter 9 language.

Usage:
    python repl.py              # interactive mode (reads from stdin)
    python repl.py file.lang    # evaluate a source file
"""

import sys

from tokenizer import tokenize
from parser import parse
from evaluator import evaluate_source


def repl():
    """Run an interactive read-eval-print loop."""
    environment = {}
    print("Chapter 9 REPL - type 'exit' to quit.")
    while True:
        try:
            line = input(">>> ")
        except (EOFError, KeyboardInterrupt):
            print()
            break

        if not line.strip():
            continue
        if line.strip().lower() in ("exit", "quit"):
            break

        try:
            result, environment = evaluate_source(line, environment)
            if result is not None and result != 0:
                print(result)
        except Exception as e:
            print(f"Error: {e}", file=sys.stderr)


def run_file(path):
    """Evaluate a source file in the global environment."""
    with open(path, "r") as f:
        source = f.read()
    result, _ = evaluate_source(source)
    if result is not None and result != 0:
        print(result)


def main():
    if len(sys.argv) > 1:
        run_file(sys.argv[1])
    else:
        repl()


if __name__ == "__main__":
    main()
