# Vertex Try/Catch Error System

This project starts from a copy of the Chapter 13 interpreter (`chapter-13-native-functions-and-modules/code`) and adds `try`, `catch`, `finally`, and `throw`.

## What I added

| File | Change |
|------|--------|
| `tokenizer.py` | New keywords: `try`, `catch`, `finally`, `throw` |
| `parser.py` | Grammar rules plus `parse_try_statement` and `parse_throw_statement`, both reusing `parse_block` |
| `evaluator.py` | `VertexError` class, the list of catchable error types, `error_value`, `uncaught_message`, and the `try` and `throw` cases in `evaluate` |
| `runner.py` | Prints an uncaught error as `Name: message` and exits with status 1 |
| `test_try_catch.py` | New: 39 tests for tokens, parsing, throwing, built-in errors, rethrowing, nesting, functions and closures, native functions, `finally`, and the runner |
| `try-catch.v` | New: demo program |
| `run-tests.sh` | Removed the line that ran `../chapter-test-suite.t` (that file does not exist) |

## How it behaves

- `throw` accepts any Vertex value, and the catch block receives it unchanged.
- Built-in errors arrive as objects: `{"name": "TypeError", "message": "..."}`.
- Catchable built-in errors: TypeError, ValueError, IndexError, NameError, ZeroDivisionError, IOError (file errors), and ImportError.
- `finally` always runs, even when the try or catch block returns, breaks, continues, or throws.
- A `return`, `break`, `continue`, or `throw` inside `finally` replaces the earlier result.
- `exit` ends the program right away and skips `finally`, the same as `System.exit` in Java.
- The catch variable is bound in the surrounding scope, because blocks have no scope of their own in Vertex.

## What I did not change

- Every other interpreter file and test is the same as in Chapter 13.
- Failed `assert` statements still end the program; `catch` cannot intercept them.
- Interpreter bugs such as RecursionError, KeyError, and SyntaxError are not catchable.
- The error field is `name`, not `type`, because `type` is a reserved word and `e.type` would not parse.

## Removed from the copy

- `test_chapter_examples.py`, `test_practice_answers.py`, and `test_vertex_suite.py`: these read chapter files that are not in the repo, so they fail even in Chapter 13.
- `index.html`: the chapter web page, not part of the interpreter.

## Running

```
cd code
python -m unittest discover
python runner.py try-catch.v
```

On Windows, set `PYTHONUTF8=1` first, or two `test_file_io` tests fail. Those tests fail in Chapter 13 too.
