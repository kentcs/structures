# Final Project - Try/Catch Error System Tests
# Tests the tokenizer, parser, evaluator, and runner changes for try, catch, finally, and throw
# 12/13/2026
# Austin Sternberg

import io
from contextlib import redirect_stdout
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from evaluator import VertexError, evaluate_source
from parser import parse
from tokenizer import tokenize

RUNNER = Path(__file__).with_name("runner.py")


# Function to run Vertex source and return its result, environment, and printed lines
def run(source):
    output = io.StringIO()
    with redirect_stdout(output):
        result, environment = evaluate_source(source)
    return result, environment, output.getvalue().splitlines()


class TokenizerTests(unittest.TestCase):
    def test_keywords(self):
        tags = [token["tag"] for token in tokenize("try catch finally throw")]
        self.assertEqual(tags, ["try", "catch", "finally", "throw", None])

    def test_keyword_boundaries(self):
        tags = [token["tag"] for token in tokenize("trying catcher finallyx thrown")]
        self.assertEqual(tags, ["identifier"] * 4 + [None])


class ParserTests(unittest.TestCase):
    def statement(self, source):
        return parse(tokenize(source))["statements"]["statements"][0]

    def test_full_try(self):
        node = self.statement("try { x = 1 } catch (e) { y = 2 } finally { z = 3 }")
        self.assertEqual(node["tag"], "try")
        self.assertEqual(node["catch_name"], "e")
        self.assertEqual(node["body"]["statements"][0]["tag"], "assign")
        self.assertEqual(node["catch"]["statements"][0]["tag"], "assign")
        self.assertEqual(node["finally"]["statements"][0]["tag"], "assign")

    def test_catch_only_and_finally_only(self):
        catch_only = self.statement("try { } catch (e) { }")
        self.assertIsNone(catch_only["finally"])
        finally_only = self.statement("try { } finally { }")
        self.assertIsNone(finally_only["catch"])
        self.assertIsNone(finally_only["catch_name"])

    def test_throw(self):
        node = self.statement('throw "bad"')
        self.assertEqual(node, {"tag": "throw", "expression": {"tag": "string", "value": "bad"}})

    def test_syntax_errors(self):
        for source, message in [
            ("try { }", "Expected 'catch' or 'finally'"),
            ("try x = 1 catch (e) { }", "Expected '{'"),
            ("try { } catch { }", "Expected '('"),
            ("try { } catch (1) { }", "Expected a name"),
            ("try { } catch (e { }", "Expected ')'"),
            ("throw", "Expected factor"),
        ]:
            with self.subTest(source=source):
                with self.assertRaises(SyntaxError) as context:
                    parse(tokenize(source))
                self.assertIn(message, str(context.exception))


class ThrowTests(unittest.TestCase):
    def test_any_value_is_caught_unchanged(self):
        for literal, expected in [('"text"', "text"), ("42", 42), ("null", None),
                                  ("[1, 2]", [1, 2]), ('{"code": 7}', {"code": 7})]:
            with self.subTest(value=literal):
                _, env, _ = run(f"try {{ throw {literal} }} catch (e) {{ caught = e }}")
                self.assertEqual(env["caught"], expected)

    def test_throw_stops_the_rest_of_the_block(self):
        _, env, _ = run('reached = false; try { throw 1; reached = true } catch (e) { }')
        self.assertFalse(env["reached"])

    def test_uncaught_throw_raises_vertex_error(self):
        with self.assertRaises(VertexError) as context:
            evaluate_source('throw "loose"')
        self.assertEqual(context.exception.value, "loose")

    def test_exit_in_throw_expression_still_exits(self):
        result, _, _ = run("function f() { exit(3) }; try { throw f() } catch (e) { }")
        self.assertEqual(result, (3, "exit"))


class BuiltInErrorTests(unittest.TestCase):
    def test_each_error_type(self):
        for source, error_name, message in [
            ('x = "a" + true', "TypeError", None),
            ("x = missing", "ValueError", "Unknown identifier: missing"),
            ("x = [1][5]", "IndexError", "Index out of range"),
            ("set missing = 1", "NameError", "Cannot set undefined variable: missing"),
            ("x = 1 / 0", "ZeroDivisionError", "division by zero"),
            ('x = number("abc")', "ValueError", "Invalid number: 'abc'"),
        ]:
            with self.subTest(source=source):
                _, env, _ = run(f"try {{ {source} }} catch (e) {{ caught = e }}")
                self.assertEqual(env["caught"]["name"], error_name)
                if message is not None:
                    self.assertEqual(env["caught"]["message"], message)

    def test_error_is_a_vertex_object(self):
        _, env, _ = run('try { x = 1 / 0 } catch (e) { kind = type(e); text = e.name + ": " + e.message }')
        self.assertEqual(env["kind"], "object")
        self.assertEqual(env["text"], "ZeroDivisionError: division by zero")

    def test_native_math_error(self):
        _, env, _ = run('sqrt = native("math.sqrt", ["x"]); try { sqrt(-1) } catch (e) { caught = e }')
        self.assertEqual(env["caught"]["name"], "ValueError")

    def test_native_file_read_error(self):
        with tempfile.TemporaryDirectory() as directory:
            missing = (Path(directory) / "missing.txt").as_posix()
            _, env, _ = run(f'read = native("io.read", ["path"]); try {{ read("{missing}") }} catch (e) {{ caught = e }}')
        self.assertEqual(env["caught"]["name"], "IOError")
        self.assertIn("missing.txt", env["caught"]["message"])

    def test_missing_import_is_catchable(self):
        _, env, _ = run('try { import("no-such-module.v") } catch (e) { caught = e.name }')
        self.assertEqual(env["caught"], "IOError")

    def test_failed_assert_is_not_catchable(self):
        result, env, _ = run('try { assert false, "stop" } catch (e) { caught = true }')
        self.assertEqual(result, (1, "exit"))
        self.assertNotIn("caught", env)


class PropagationTests(unittest.TestCase):
    def test_rethrow_reaches_outer_try(self):
        _, env, _ = run('''
            try {
                try { throw "inner" } catch (e) { throw e + " again" }
            } catch (outer) { caught = outer }
        ''')
        self.assertEqual(env["caught"], "inner again")

    def test_nested_try_catches_at_nearest(self):
        _, env, _ = run('''
            log = [];
            try {
                try { throw 1 } catch (e) { log = log + ["inner"] };
                log = log + ["after inner"]
            } catch (e) { log = log + ["outer"] }
        ''')
        self.assertEqual(env["log"], ["inner", "after inner"])

    def test_error_passes_through_function_calls(self):
        _, env, _ = run('''
            function check(n) { if (n < 0) { throw {"name": "RangeError", "message": "negative"} }; return n };
            function middle(n) { return check(n) * 2 };
            try { middle(-1) } catch (e) { caught = e.name }
        ''')
        self.assertEqual(env["caught"], "RangeError")

    def test_error_passes_through_closure(self):
        _, env, _ = run('''
            function make() { limit = 3; return function(n) { if (n > limit) { throw "too big" }; return n } };
            f = make();
            try { f(10) } catch (e) { caught = e }
        ''')
        self.assertEqual(env["caught"], "too big")

    def test_catch_inside_function_returns_value(self):
        _, env, _ = run('''
            function safeDivide(a, b) { try { return a / b } catch (e) { return null } };
            good = safeDivide(6, 3); bad = safeDivide(1, 0)
        ''')
        self.assertEqual((env["good"], env["bad"]), (2, None))

    def test_catch_name_is_visible_to_closures(self):
        _, env, _ = run('''
            try { throw "saved" } catch (e) { getter = function() { return e } };
            caught = getter()
        ''')
        self.assertEqual(env["caught"], "saved")

    def test_loop_keeps_going_after_caught_error(self):
        _, env, _ = run('''
            i = 0; errors = 0;
            while (i < 4) { i = i + 1; try { if (i == 2) { throw i } } catch (e) { errors = errors + 1 } }
        ''')
        self.assertEqual((env["i"], env["errors"]), (4, 1))


class FinallyTests(unittest.TestCase):
    def test_runs_after_normal_body(self):
        _, _, lines = run('try { print("body") } finally { print("finally") }')
        self.assertEqual(lines, ["body", "finally"])

    def test_runs_after_caught_error(self):
        _, _, lines = run('try { throw 1 } catch (e) { print("catch") } finally { print("finally") }')
        self.assertEqual(lines, ["catch", "finally"])

    def test_runs_before_uncaught_error_continues(self):
        output = io.StringIO()
        with redirect_stdout(output), self.assertRaises(VertexError):
            evaluate_source('try { throw "out" } finally { print("finally") }')
        self.assertEqual(output.getvalue(), "finally\n")

    def test_runs_when_catch_rethrows(self):
        _, env, lines = run('''
            try { try { throw 1 } catch (e) { throw 2 } finally { print("finally") } }
            catch (e) { caught = e }
        ''')
        self.assertEqual((lines, env["caught"]), (["finally"], 2))

    def test_runs_on_return(self):
        _, env, lines = run('function f() { try { return 1 } finally { print("finally") } }; x = f()')
        self.assertEqual((lines, env["x"]), (["finally"], 1))

    def test_runs_on_break_and_continue(self):
        _, env, lines = run('''
            i = 0;
            while (true) {
                i = i + 1;
                try { if (i < 3) { continue }; break } finally { print(i) }
            }
        ''')
        self.assertEqual((lines, env["i"]), (["1", "2", "3"], 3))

    def test_finally_return_replaces_return(self):
        _, env, _ = run('function f() { try { return 1 } finally { return 2 } }; x = f()')
        self.assertEqual(env["x"], 2)

    def test_finally_return_replaces_error(self):
        _, env, _ = run('function f() { try { throw "lost" } finally { return "kept" } }; x = f()')
        self.assertEqual(env["x"], "kept")

    def test_finally_throw_replaces_error(self):
        _, env, _ = run('try { try { throw "first" } finally { throw "second" } } catch (e) { caught = e }')
        self.assertEqual(env["caught"], "second")

    def test_exit_skips_finally(self):
        result, _, lines = run('try { exit(4) } finally { print("finally") }')
        self.assertEqual((result, lines), ((4, "exit"), []))

    def test_exit_in_finally_ends_program(self):
        result, _, _ = run('try { throw "x" } finally { exit(5) }')
        self.assertEqual(result, (5, "exit"))


class RunnerTests(unittest.TestCase):
    def run_program(self, source):
        return subprocess.run([sys.executable, str(RUNNER), source], capture_output=True,
                              text=True, stdin=subprocess.DEVNULL, timeout=30)

    def test_uncaught_built_in_error(self):
        result = self.run_program('print("before"); x = [1][9]; print("after")')
        self.assertEqual(result.returncode, 1)
        self.assertEqual(result.stdout, "before\n")
        self.assertEqual(result.stderr, "IndexError: Index out of range\n")

    def test_uncaught_error_object(self):
        result = self.run_program('throw {"name": "ConfigError", "message": "missing key"}')
        self.assertEqual((result.returncode, result.stderr), (1, "ConfigError: missing key\n"))

    def test_uncaught_plain_value(self):
        result = self.run_program('throw "plain"')
        self.assertEqual((result.returncode, result.stderr), (1, 'Uncaught error: "plain"\n'))

    def test_demo_program(self):
        result = self.run_program(str(Path(__file__).with_name("try-catch.v")))
        self.assertEqual(result.returncode, 1)
        self.assertEqual(result.stderr, "DemoError: this one is not caught\n")
        self.assertEqual(result.stdout.splitlines(), [
            "IndexError: Index out of range", "caught a plain string",
            "receipt printed", "70", "BalanceError: not enough money", "receipt printed", "100",
            "rethrown ZeroDivisionError", "read failed: IOError", "pass 1", "pass 2", "pass 3",
        ])

    def test_caught_error_exits_cleanly(self):
        result = self.run_program('try { throw 1 } catch (e) { print("handled") }')
        self.assertEqual((result.returncode, result.stdout, result.stderr), (0, "handled\n", ""))


if __name__ == "__main__":
    unittest.main()
