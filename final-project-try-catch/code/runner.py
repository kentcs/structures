import sys

from evaluator import CATCHABLE_ERRORS, evaluate_source, uncaught_message


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print("Usage: python runner.py <program>")
        sys.exit(1)

    program = sys.argv[1]
    source_path = None
    if program.endswith((".t", ".v")):
        source_path = program
        with open(program, "r", encoding="utf-8") as source_file:
            program = source_file.read().strip()

    # Report an uncaught error with its name and message, then exit with status 1
    try:
        (value, status), _ = evaluate_source(program, source_path=source_path)
    except CATCHABLE_ERRORS as error:
        print(uncaught_message(error), file=sys.stderr)
        sys.exit(1)
    if status == "exit":
        # Keep process termination outside the recursive evaluator.
        sys.exit(value)
    if status is not None:
        raise ValueError(f"Unhandled evaluation status: {status}")
