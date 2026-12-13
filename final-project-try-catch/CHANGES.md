# Vertex Try/Catch

I added try, catch, finally, and throw to Vertex. The code starts from a copy of the Chapter 13 interpreter.

## What I changed

- `tokenizer.py`: added the try, catch, finally, and throw keywords
- `parser.py`: added parse_try_statement and parse_throw_statement
- `evaluator.py`: added the try and throw cases and the VertexError exception
- `runner.py`: an uncaught error prints its name and message and exits with status 1
- `test_try_catch.py`: new tests for the feature
- `try-catch.v`: new demo program
- `test_file_io.py`: two tests now read files as UTF-8 so they pass on Windows

## What I did not change

- The rest of the Chapter 13 code
- Failed asserts still end the program and cannot be caught
- Errors use `name` instead of `type`, because type is already a Vertex keyword

## Removed

- Three test files that need chapter files not in the repo
- The chapter web page (`index.html`)

## Running

```
cd code
python -m unittest discover
python runner.py try-catch.v
```
