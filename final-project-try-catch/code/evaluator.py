import builtins
import io
import re
import sys
from contextvars import ContextVar
from pathlib import Path
from contextlib import redirect_stdout
from unittest.mock import patch

import parser
import tokenizer
from native_functions import NATIVE_FUNCTIONS

# Ordinary call frames link to enclosing environments through "$PARENT".
# Object fields with that spelling remain data. Chapter 13 deliberately
# exposes a module's root environment as an object; ModuleEnvironment is
# an explicit lookup boundary, so a public "$PARENT" field cannot turn
# that root into a link to another environment. Host metadata stays in
# attributes rather than in the dictionary's public binding entries.
PARENT_KEY = "$PARENT"


# ===== CHAPTER 13 =====
class ModuleEnvironment(dict):
    """The actual module globals, with host bookkeeping outside its fields."""
    def __init__(self, source_path):
        super().__init__()
        self.source_path = source_path
        self.io = {"__input": "", "__output": ""}


def is_object(value):
    return type(value) in (dict, ModuleEnvironment)


# ===== FINAL PROJECT: exceptions =====
class VertexError(Exception):
    """Exception that carries a thrown Vertex value up through Python's stack"""
    def __init__(self, value):
        super().__init__(value)
        self.value = value


# Python errors a Vertex catch block can see, and the name Vertex shows for each
# Anything not listed (RecursionError, KeyError, etc.) is an interpreter bug and stays uncaught
ERROR_TYPES = {
    TypeError: "TypeError",
    ValueError: "ValueError",
    IndexError: "IndexError",
    NameError: "NameError",
    ZeroDivisionError: "ZeroDivisionError",
    OSError: "IOError",
    ImportError: "ImportError",
}
CATCHABLE_ERRORS = (VertexError, *ERROR_TYPES)


def error_value(error):
    """Turn a Python exception into the value a catch block receives"""
    if isinstance(error, VertexError): return error.value # Thrown values pass through unchanged

    # Built-in errors become a Vertex object with a name and message
    error_name = next(name for kind, name in ERROR_TYPES.items() if isinstance(error, kind))
    return {"name": error_name, "message": str(error)}


def uncaught_message(error):
    """Describe an error that escaped every try block"""
    value = error_value(error)
    if is_object(value) and type(value.get("name")) is str and type(value.get("message")) is str:
        return f"{value['name']}: {value['message']}"
    return f"Uncaught error: {vertex_repr(value)}"


SOURCE_PATH = ContextVar("vertex_source_path", default=None)
IMPORT_STACK = ContextVar("vertex_import_stack", default=())


def global_environment(environment):
    # Follow call-frame links to the program root. A module root is also
    # a public object and must terminate the search even with a $PARENT field.
    while PARENT_KEY in environment and not isinstance(environment, ModuleEnvironment):
        environment = environment[PARENT_KEY]
    return environment


def io_environment(environment):
    root = global_environment(environment)
    return root.io if isinstance(root, ModuleEnvironment) else root


def import_program(filename, environment):
    if type(filename) is not str:
        raise TypeError("import path must be a string")
    if not filename:
        raise ValueError("import path must not be empty")
    root = global_environment(environment)
    source = root.source_path if isinstance(root, ModuleEnvironment) else SOURCE_PATH.get()
    path = Path(filename)
    if not path.is_absolute():
        path = (Path(source).parent if source else Path.cwd()) / path
    path = path.resolve()
    stack = IMPORT_STACK.get()
    if path in stack:
        chain = " -> ".join(str(p) for p in (*stack, path))
        raise ImportError(f"Circular import: {chain}")
    text = path.read_text(encoding="utf-8")
    module = ModuleEnvironment(path)
    token = IMPORT_STACK.set((*stack, path))
    try:
        result, _ = evaluate_source(text, module, source_path=path)
    finally:
        IMPORT_STACK.reset(token)
    value, status = result
    if status is not None:
        return value, status
    return module, None


# ===== CHAPTER 12 =====
# A closure retains the environment active when its function is created.
# Calls use that environment as their parent, giving lexical scoping.
# Retain the dictionary itself, not a copy: bindings remain shared and
# recursive definitions become visible after the function is assigned.
#
# A function value is still just a dict, same as a Vertex object --
# {FUNCTION_KEY: 1, "parameters": [...], "body": ...}. The evaluator
# already requires every object key to be a string (see the "object"
# case below); FUNCTION_KEY is the Python value None, which is hashable
# but is never a string, so no Vertex program can ever construct a dict
# containing it -- the key check rejects the attempt before such a dict
# could exist. is_function() is the one place that reads this marker to
# answer "is this a function at all"; nowhere else needs to know the
# trick is a non-string key.
#
# FUNCTION_KEY's own value is not True or any other constant -- it is a
# number that counts up by one each time a function literal is
# evaluated, so no two function values, however identical their
# parameters and body, ever share one. That is what lets vertex_equal's
# existing structural dict comparison, below, tell two functions apart
# correctly with no function-specific case of its own: two different
# functions always disagree on this one field before anything else is
# compared, and the only way for left[FUNCTION_KEY] to equal
# right[FUNCTION_KEY] is for left and right to be the same dict, already
# caught by the identity check above that.
FUNCTION_KEY = None
function_count = 0


def is_function(value):
    return type(value) is dict and FUNCTION_KEY in value


def make_native_function(name, parameters, implementation):
    # ===== CHAPTER 13 =====
    # Native functions share the identity/type/copy/display rules of closures.
    global function_count
    function_count += 1
    return {FUNCTION_KEY: function_count, "parameters": parameters.copy(),
            "native": implementation, "name": name}


def native(name, parameters):
    """Return a function value connected to a registered host implementation."""
    if type(name) is not str:
        raise TypeError("native name must be a string")
    if type(parameters) is not list:
        raise TypeError("native parameters must be a list of names")
    for parameter in parameters:
        if (type(parameter) is not str or
                re.fullmatch(r"[a-zA-Z_][\w]*", parameter) is None or
                tokenizer.tokenize(parameter)[0]["tag"] != "identifier"):
            raise ValueError("native parameters must be valid identifier names")
    if len(set(parameters)) != len(parameters):
        raise ValueError("native parameter names must be unique")
    if name not in NATIVE_FUNCTIONS:
        raise ValueError(f"Unknown native function: {name}")
    implementation = NATIVE_FUNCTIONS[name]
    if not callable(implementation):
        raise TypeError(f"Native implementation is not callable: {name}")
    return make_native_function(name, parameters, implementation)


def require_vertex_value(value, seen=None):
    # Host wrappers return language values, not Python-specific objects.
    # Preserve aliases and cycles instead of converting/copying collections.
    if value is None or type(value) in (bool, int, float, str) or is_function(value):
        return
    if not (type(value) is list or is_object(value)):
        raise TypeError("Native result must be a Vertex value")
    if seen is None:
        seen = set()
    if id(value) in seen:
        return
    seen.add(id(value))
    if is_object(value):
        if any(type(key) is not str for key in value):
            raise TypeError("Native result object keys must be strings")
        values = value.values()
    else:
        values = value
    for item in values:
        require_vertex_value(item, seen)


# native itself is an ordinary function value, found after lexical lookup.
# No tokenizer keyword or parser production is needed.
NATIVE_CONSTRUCTOR = make_native_function("native", ["name", "parameters"], native)
IMPORT_FUNCTION = make_native_function("import", ["path"], import_program)


def require_index(index, base):
    # ===== CHAPTER 9 =====
    # An index must be an integer, or a float with no fractional part:
    # 3.0 is accepted, 3.5 is not. Python treats bool as a subtype of int,
    # so it is excluded explicitly rather than by accident. No negative
    # indices, and no silent growth on assignment: both directions of
    # out-of-range access raise the same error. The same rules apply to a
    # list and to a string.
    if type(index) is bool or type(index) not in (int, float):
        raise TypeError("Index must be an integer")
    if type(index) is float and not index.is_integer():
        raise TypeError("Index must be an integer")
    index = int(index)
    if not (0 <= index < len(base)):
        raise IndexError("Index out of range")
    return index


def require_slice_bound(bound, sequence):
    # ===== CHAPTER 9 =====
    # A slice bound is an integer, or a float with no fractional part, as for
    # indexing. Unlike an index, a bound may equal the length: slice(t, 0,
    # length(t)) is the whole sequence, and the end position of a slice is
    # not an element. No negatives and no clamping: an out-of-range bound
    # raises the same error as an out-of-range index.
    if type(bound) is bool or type(bound) not in (int, float):
        raise TypeError("Slice bounds must be integers")
    if type(bound) is float and not bound.is_integer():
        raise TypeError("Slice bounds must be integers")
    bound = int(bound)
    if not (0 <= bound <= len(sequence)):
        raise IndexError("Slice bound out of range")
    return bound


def vertex_equal(left, right, comparing=None):
    # ===== CHAPTER 9 =====
    # Lists and objects compare structurally, applying this same rule to
    # every element or field, rather than Python's own ==, which would let a
    # nested true and 1 compare equal and break the Chapter 4 rule that
    # they never do.
    #
    # Two extra mechanisms guard against indexed assignment making a list
    # contain itself (a[0] = a). The identity check is the common case
    # and the cheap one: two names for the same list are equal without
    # looking at a single element. It is not enough on its own, though:
    # two separately built cyclic lists (a=[0]; a[0]=a; b=[0]; b[0]=b)
    # are never identical, so comparing them would still recurse forever
    # without comparing is tracking which pairs are already being
    # compared on the path from the outermost call to here. Reaching the
    # same pair again means nothing left to compare could ever disagree,
    # so it counts as equal and the recursion stops. comparing is a
    # plain set, mutated with add before recursing and discard after, so
    # each list pair costs one O(1) membership test, not a copy of the
    # whole set at every level.
    if left is right:
        return True
    # ===== CHAPTER 11 =====
    # A function value needs no special case here, even though it is a
    # dict like an object: FUNCTION_KEY's ever-increasing counter value
    # (see its definition above) means two different functions always
    # disagree on that one field, so the generic structural comparison
    # below already returns False for them on its own, without ever
    # needing to look past that first field into parameters or body.
    if ((type(left) is list and type(right) is list) or (is_object(left) and is_object(right))):
        if comparing is None:
            comparing = set()
        pair = (id(left), id(right))
        if pair in comparing:
            return True
        if len(left) != len(right):
            return False
        comparing.add(pair)
        try:
            if is_object(left):
                return (left.keys() == right.keys() and
                        all(vertex_equal(left[key], right[key], comparing) for key in left))
            return all(vertex_equal(l, r, comparing) for l, r in zip(left, right))
        finally:
            comparing.discard(pair)
    numeric = type(left) in (int, float) and type(right) in (int, float)
    return (numeric or type(left) is type(right)) and left == right


def vertex_repr(value, ancestors=None):
    # ===== CHAPTER 9 =====
    # The display form used inside a list, where a bare string needs
    # quotes to stay distinguishable from everything around it. print()
    # and string() use this for collections; a string or number printed on its
    # own still uses its plain, unquoted form.
    #
    # Identity alone cannot stop a cyclic list the way it does in
    # vertex_equal: printing one still has to describe an element that
    # is the list itself. ancestors tracks which lists are currently
    # being printed, on the path from the outermost call down to here,
    # the same add-before/discard-after pattern vertex_equal uses:
    # reaching one again prints "..." instead of recursing into it
    # again, and discarding on the way back out means two separate,
    # non-cyclic appearances of the same list still both print in full.
    if type(value) is bool:
        return "true" if value else "false"
    # ===== CHAPTER 11 =====
    # Neither has a Python str() worth trusting: str(None) is "None", and
    # a function value is itself a dict, so letting it fall through to the
    # generic dict case below would print its FUNCTION_KEY marker and raw
    # AST body. Both get their own named form here instead, checked before
    # the generic dict case, the same reason true/false do not just fall
    # through to Python's True/False above.
    if value is None:
        return "null"
    if is_function(value):
        return "<function>"
    if (type(value) is list or is_object(value)):
        if ancestors is None:
            ancestors = set()
        if id(value) in ancestors:
            return "[...]" if type(value) is list else "{...}"
        ancestors.add(id(value))
        try:
            if is_object(value):
                return "{" + ", ".join(vertex_repr(key, ancestors) + ": " +
                                       vertex_repr(item, ancestors)
                                       for key, item in value.items()) + "}"
            return "[" + ", ".join(vertex_repr(item, ancestors) for item in value) + "]"
        finally:
            ancestors.discard(id(value))
    if type(value) is str:
        escaped = (value.replace("\\", "\\\\").replace('"', '\\"')
                   .replace("\n", "\\n").replace("\t", "\\t").replace("\r", "\\r"))
        return '"' + escaped + '"'
    return str(value)


def vertex_copy(value, memo=None):
    # ===== CHAPTER 10 =====
    # x == copy(x) for every x. Lists and objects are copied deep: each collection
    # is new, all the way down, not just the outermost one the
    # way slice and tail are. A scalar has no aliasing to worry about and
    # is returned as is.
    #
    # memo maps the id() of an original list already being copied to its
    # copy, the same identity-tracking approach vertex_equal and vertex_repr
    # use for cycles, applied to construction instead of a read-only walk:
    # the new list is registered before its elements are copied, so a
    # list that refers back to itself, directly or through another list,
    # copies into a new list with the same self-reference, not infinite
    # recursion.
    # ===== CHAPTER 11 =====
    # A function value is a dict, but it is not Vertex data: copying one
    # would recurse into its AST body as though it were a list or object,
    # and -- now that two distinct function dicts never compare equal --
    # would break the x == copy(x) guarantee above by handing back a
    # different dict than the one passed in. Treated as a scalar instead,
    # same as every other value this function does not know how to copy:
    # returned as is, identical to the original.
    if is_function(value):
        return value
    if not (type(value) is list or is_object(value)):
        return value
    if memo is None:
        memo = {}
    if id(value) in memo:
        return memo[id(value)]
    result = {} if is_object(value) else []
    memo[id(value)] = result
    if is_object(value):
        for key, item in value.items():
            result[key] = vertex_copy(item, memo)
    else:
        for item in value:
            result.append(vertex_copy(item, memo))
    return result


def evaluate(ast, environment):
    """Return (value, status); None means evaluation completed normally.

    A special status is propagated before any remaining computation or effect.
    Only the structure responsible for that status may consume it. For now,
    exit travels through the program to the runner, as in the old interpreter.

    The status check after each child evaluation is repeated on purpose: evaluate
    a child, and if its status is not None, return that pair before doing more.
    """
    if ast["tag"] == "assert":
        # An exit during the condition takes precedence over assertion handling.
        value, status = evaluate(ast["expression"], environment)
        if status is not None:
            return value, status
        if type(value) is not bool:
            raise TypeError("assert requires a boolean expression")
        if value:
            return None, None
        message = "Assertion failed: " + ast["explanation"]
        # Report here, then request ordinary program exit. A failed assert is
        # an exit status, not an error, so no catch block can intercept it.
        print(message, file=sys.stderr)
        return 1, "exit"

    if ast["tag"] == "exit":
        value = 0
        if ast["expression"] is not None:
            value, status = evaluate(ast["expression"], environment)
            if status is not None:
                return value, status
        if type(value) is not int:
            raise TypeError("exit code must be an integer")
        return value, "exit"

    if ast["tag"] == "boolean":
        return ast["value"], None

    # ===== CHAPTER 11 =====
    # Python's own None already means "no value" everywhere in this
    # function; reusing it as Vertex's null costs nothing extra; a
    # function that falls off the end of its body returns this same value,
    # for free, with no special-casing in the call logic below.
    if ast["tag"] == "null":
        return None, None

    if ast["tag"] == "not":
        # Do not let Python coerce numbers or strings to truth values for Vertex.
        value, status = evaluate(ast["operand"], environment)
        if status is not None:
            return value, status
        if type(value) is not bool:
            raise TypeError("not requires a boolean operand")
        return not value, None

    if ast["tag"] in ("and", "or"):
        # Evaluate and validate the left operand before considering the right.
        # An eager evaluation of both children would consume input even when
        # that input cannot affect the result.
        left, status = evaluate(ast["left"], environment)
        if status is not None:
            return left, status
        if type(left) is not bool:
            raise TypeError(f"{ast['tag']} requires boolean operands")
        # Do not evaluate the right side when the left already decides the result.
        if ast["tag"] == "and" and not left:
            return False, None
        if ast["tag"] == "or" and left:
            return True, None
        right, status = evaluate(ast["right"], environment)
        if status is not None:
            return right, status
        if type(right) is not bool:
            raise TypeError(f"{ast['tag']} requires boolean operands")
        # Only true-and-right and false-or-right reach here. In both cases the
        # validated right boolean is also the result of the whole expression.
        return right, None

    if ast["tag"] == "number":
        return ast["value"], None

    # ===== CHAPTER 3: strings are values =====
    if ast["tag"] == "string":
        return ast["value"], None

    if ast["tag"] == "identifier":
        identifier = ast["value"]
        if identifier in ("__input", "__output"):
            root = global_environment(environment)
            if isinstance(root, ModuleEnvironment):
                return root.io[identifier], None
        env = environment
        while True:
            if identifier in env:
                return env[identifier], None
            if PARENT_KEY in env and not isinstance(env, ModuleEnvironment):
                env = env[PARENT_KEY]
                continue
            if identifier == "native":
                return NATIVE_CONSTRUCTOR, None
            if identifier == "import":
                return IMPORT_FUNCTION, None
            raise ValueError(f"Unknown identifier: {identifier}")

    # ===== CHAPTER 11 =====
    # A function literal evaluates to a function value immediately, the
    # same as a list or object literal evaluates to a list or dict: no
    # parameter is bound and no statement in the body runs until the
    # function is actually called.
    if ast["tag"] == "function":
        global function_count
        function_count += 1
        return {FUNCTION_KEY: function_count,
                "parameters": ast["parameters"],
                "body": ast["body"],
                "environment": environment}, None

    if ast["tag"] == "return":
        # A bare return and falling off the end of a body both leave the
        # call's result null: evaluating no expression here reuses
        # the same None that represents it everywhere else.
        value = None
        if ast["expression"] is not None:
            value, status = evaluate(ast["expression"], environment)
            if status is not None:
                return value, status
        return value, "return"

    # ===== CHAPTER 9: list literals, indexing, and length =====
    if ast["tag"] == "object":
        result = {}
        for key_ast, value_ast in ast["fields"]:
            key, status = evaluate(key_ast, environment)
            if status is not None:
                return key, status
            if type(key) is not str:
                raise TypeError("Object key must be a string")
            if key in result:
                raise ValueError(f"Duplicate object key: {key!r}")
            value, status = evaluate(value_ast, environment)
            if status is not None:
                return value, status
            result[key] = value
        return result, None

    if ast["tag"] == "list":
        items = []
        for element in ast["items"]:
            value, status = evaluate(element, environment)
            if status is not None:
                return value, status
            items.append(value)
        return items, None

    if ast["tag"] == "complex":
        # Reading: base and index are both evaluated and checked for status
        # before the access happens. Assignment to the same node form is
        # handled separately, under "assign", where this same read logic
        # is what resolves every level except the last.
        base, status = evaluate(ast["base"], environment)
        if status is not None:
            return base, status
        index, status = evaluate(ast["index"], environment)
        if status is not None:
            return index, status
        # ===== CHAPTER 9: a string can be read by index, not assigned =====
        # Reading a string yields a one-character string; Vertex has no
        # separate character type. Objects use string-valued keys.
        #
        # ===== CHAPTER 11 =====
        # A function value is a dict, but is_function() is checked first:
        # a function's internal parameters/body are not Vertex fields a
        # program can read by indexing, any more than they were reachable
        # when a function had its own Python type. f["parameters"] falls
        # through to the same "requires a list or string" error below
        # that it always raised.
        if is_function(base):
            raise TypeError("Indexing requires a list or string")
        if is_object(base):
            if type(index) is not str:
                raise TypeError("Object key must be a string")
            # Field access is direct; it never walks an environment.
            return base[index], None
        if type(base) not in (list, str):
            raise TypeError("Indexing requires a list or string")
        return base[require_index(index, base)], None

    if ast["tag"] == "call":
        # ===== CHAPTER 11 =====
        # callee and every argument are evaluated in the *caller's*
        # environment, left to right, each checked for status before the
        # next -- the same order every other multi-child node already
        # uses. Arguments are fully evaluated before arity is even
        # checked, so a status an argument produces still escapes the
        # call, exactly as it would if the call were never made.
        callee, status = evaluate(ast["callee"], environment)
        if status is not None:
            return callee, status
        if not is_function(callee):
            raise TypeError("Called value is not a function")
        arguments = []
        for argument_ast in ast["arguments"]:
            value, status = evaluate(argument_ast, environment)
            if status is not None:
                return value, status
            arguments.append(value)
        if len(arguments) != len(callee["parameters"]):
            raise TypeError(
                f"Function expects {len(callee['parameters'])} argument(s), "
                f"got {len(arguments)}"
            )
        # ===== CHAPTER 13 =====
        # The constructor only connects a callable. This is where its host
        # implementation actually runs, using evaluated positional values.
        if callee is IMPORT_FUNCTION:
            return import_program(arguments[0], environment)
        if "native" in callee:
            value = callee["native"](*arguments)
            require_vertex_value(value)
            return value, None
        # ===== Lexical scoping =====
        # Arguments still use the caller; the body uses the defining scope.
        call_environment = {PARENT_KEY: callee["environment"]}
        for name, value in zip(callee["parameters"], arguments):
            call_environment[name] = value
        value, status = evaluate(callee["body"], call_environment)
        if status == "return":
            return value, None
        # break and continue are only meaningful inside the loop they
        # belong to. A loop never reaches here with one still attached,
        # but a function body can: the loop that was supposed to catch it
        # was never actually there.
        if status in ("break", "continue"):
            raise ValueError(f"'{status}' used outside a loop")
        # Falling off the end (status is None) and an explicit return
        # both already leave value as the right result: None, Vertex's
        # own null, needs nothing further here. Anything else --
        # only exit, for now -- passes outward through the call
        # unconsumed, the same as it passes outward through a loop.
        return value, status

    if ast["tag"] == "length":
        value, status = evaluate(ast["expression"], environment)
        if status is not None:
            return value, status
        # Lists count elements; strings count characters.
        if type(value) not in (list, str):
            raise TypeError("length argument must be a list or string")
        return len(value), None

    # ===== CHAPTER 9: head, tail, and slice work on lists and strings =====
    if ast["tag"] in ("head", "tail"):
        value, status = evaluate(ast["expression"], environment)
        if status is not None:
            return value, status
        if type(value) not in (list, str):
            raise TypeError(f"{ast['tag']} argument must be a list or string")
        if ast["tag"] == "head":
            if len(value) == 0:
                # There is no first element to return, and Vertex has no
                # null to stand in for one. A guard on length is the
                # caller's job.
                kind = "list" if type(value) is list else "string"
                raise IndexError(f"head of an empty {kind}")
            return value[0], None
        # tail: a new list or string, even when the argument is empty --
        # value[1:] already agrees with Python's own slicing here, so no
        # extra guard is added. The elements of a list are shared with
        # the original: a shallow copy, like slice and concatenation.
        # copy(), below, is the deep alternative.
        return value[1:], None

    if ast["tag"] == "copy":
        value, status = evaluate(ast["expression"], environment)
        if status is not None:
            return value, status
        return vertex_copy(value), None

    if ast["tag"] == "slice":
        # Evaluate the sequence, then start, then end, checking status after
        # each, before any type or range check.
        value, status = evaluate(ast["expression"], environment)
        if status is not None:
            return value, status
        start, status = evaluate(ast["start"], environment)
        if status is not None:
            return start, status
        end, status = evaluate(ast["end"], environment)
        if status is not None:
            return end, status
        if type(value) not in (list, str):
            raise TypeError("slice argument must be a list or string")
        start = require_slice_bound(start, value)
        end = require_slice_bound(end, value)
        if start > end:
            raise IndexError("Slice start must not be greater than end")
        return value[start:end], None

    # ===== CHAPTER 3: dedicated input expression =====
    if ast["tag"] == "input":
        prompt_ast = ast["prompt"]
        prompt = None
        if prompt_ast is not None:
            prompt, status = evaluate(prompt_ast, environment)
            if status is not None:
                return prompt, status
        if prompt_ast is not None and not isinstance(prompt, str):
            raise TypeError("input prompt must be a string")
        supplied = io_environment(environment).get("__input", "")
        if not isinstance(supplied, str):
            raise TypeError("__input must be a string")
        if supplied != "":
            # Clear before returning so a later input expression cannot reuse it.
            io_environment(environment)["__input"] = ""
            return supplied, None
        if prompt_ast is None:
            return builtins.input(), None
        return builtins.input(prompt), None

    if ast["tag"] == "type_query":
        # Evaluate exactly once: type(input()) still consumes input. Report
        # Vertex types, not Python's distinction between int and float.
        value, status = evaluate(ast["expression"], environment)
        if status is not None:
            return value, status
        if type(value) is bool:
            return "boolean", None
        if type(value) in (int, float):
            return "number", None
        if type(value) is str:
            return "string", None
        if type(value) is list:
            # ===== CHAPTER 9 =====
            return "list", None
        # ===== CHAPTER 11 =====
        # Checked before the generic dict case below: a function value is
        # a dict, and would otherwise report as "object".
        if is_function(value):
            return "function", None
        if is_object(value):
            return "object", None
        if value is None:
            return "null", None
        raise TypeError("type argument must be a Vertex value")

    if ast["tag"] == "string_conversion":
        value, status = evaluate(ast["expression"], environment)
        if status is not None:
            return value, status
        if type(value) is bool:
            if value:
                return "true", None
            return "false", None
        if type(value) in (int, float, str):
            return str(value), None
        # ===== CHAPTER 11: null and function both display, not error =====
        if value is None:
            return "null", None
        if is_function(value):
            return vertex_repr(value), None
        if (type(value) is list or is_object(value)):
            return vertex_repr(value), None
        raise TypeError("string argument must be a Vertex value")

    if ast["tag"] == "number_conversion":
        value, status = evaluate(ast["expression"], environment)
        if status is not None:
            return value, status
        # Explicit conversion permits booleans as 1/0 without making them
        # implicit arithmetic operands. Existing numbers retain their type.
        if type(value) is bool:
            if value:
                return 1, None
            return 0, None
        if type(value) in (int, float):
            return value, None
        if type(value) is not str:
            raise TypeError("number argument must be a number, string, or boolean")
        text = value.strip()
        if not re.fullmatch(r"[+-]?(?:\d*\.\d+|\d+\.\d*|\d+)", text):
            raise ValueError(f"Invalid number: {value!r}")
        if "." in text:
            return float(text), None
        return int(text), None

    if ast["tag"] == "boolean_conversion":
        value, status = evaluate(ast["expression"], environment)
        if status is not None:
            return value, status
        if type(value) is bool:
            return value, None
        if type(value) in (int, float):
            return value != 0, None
        if type(value) is str:
            # Do not use Python's bool(text): even "false" would become true.
            text = value.strip().lower()
            if text in ("true", "false"):
                return text == "true", None
            raise ValueError(f"Invalid boolean: {value!r}")
        raise TypeError("boolean argument must be a number, string, or boolean")

    # ===== CHAPTER 12 =====
    if ast["tag"] == "set":
        # Resolve the nearest existing binding before evaluating the RHS.
        # Unlike ordinary assignment, set never creates a local binding.
        name = ast["name"]
        destination = environment
        if name in ("__input", "__output") and isinstance(global_environment(environment), ModuleEnvironment):
            destination = io_environment(environment)
        while name not in destination:
            if PARENT_KEY not in destination or isinstance(destination, ModuleEnvironment):
                raise NameError(f"Cannot set undefined variable: {name}")
            destination = destination[PARENT_KEY]
        value, status = evaluate(ast["expression"], environment)
        if status is not None:
            return value, status
        destination[name] = value
        return value, None

    if ast["tag"] == "assign":
        # ===== CHAPTER 9 =====
        # The target's own subexpressions, if it has any, are resolved before
        # the right-hand value. For an identifier target that resolves
        # nothing (just a name), so this is the same order as before. For an
        # indexed target, the base and the index are both evaluated, and
        # checked for status, ahead of the value.
        #
        # ===== CHAPTER 11: the parser no longer restricts what can appear
        # to the left of "=" =====
        # 1 = 2, f() = 5, and (x + 1) = 5 all parse without complaint; this
        # dispatch on target["tag"] is what actually decides assignability,
        # by tag alone, before anything is evaluated. A bare call's target
        # has tag "call", not "identifier" or "complex", so it falls to the
        # same rejection below with no call-specific check needed.
        target = ast["target"]
        if target["tag"] == "identifier":
            name = target["value"]
            destination = environment
            if name in ("__input", "__output"):
                destination = io_environment(environment)
            key = name
        elif target["tag"] == "complex":
            base, status = evaluate(target["base"], environment)
            if status is not None:
                return base, status
            index, status = evaluate(target["index"], environment)
            if status is not None:
                return index, status
            # A function value is a dict too, but is_function() is checked
            # first: writing through f["parameters"] would otherwise
            # silently mutate a function's own internals, something no
            # Vertex program could ever do back when a function had its
            # own Python type with no __setitem__ at all.
            if is_function(base):
                raise TypeError("Indexed assignment requires a list or object")
            elif is_object(base):
                if type(index) is not str:
                    raise TypeError("Object key must be a string")
                key = index
            elif type(base) is list:
                key = require_index(index, base)
            else:
                raise TypeError("Indexed assignment requires a list or object")
            destination = base
        else:
            raise ValueError(f"Cannot assign to a {target['tag']} expression")
        value, status = evaluate(ast["expression"], environment)
        if status is not None:
            return value, status
        destination[key] = value
        # An assignment evaluates to the value it assigned, not None, so
        # chained assignment (x = y = 1) and an assignment used anywhere an
        # expression is -- including inside a larger expression -- both
        # work without a special case: x = y = 1 assigns 1 to y, that
        # assignment evaluates to 1, and x is assigned that same 1.
        return value, None

    if ast["tag"] == "unary-":
        value, status = evaluate(ast["operand"], environment)
        if status is not None:
            return value, status
        if type(value) is bool:
            raise TypeError("Unary minus requires a number")
        return -value, None

    if ast["tag"] in ("==", "!=", "<", "<=", ">", ">="):
        # Comparisons evaluate both operands, left to right. Unlike logical
        # operators they have no short-circuit case.
        left, status = evaluate(ast["left"], environment)
        if status is not None:
            return left, status
        right, status = evaluate(ast["right"], environment)
        if status is not None:
            return right, status
        numeric = type(left) in (int, float) and type(right) in (int, float)
        if ast["tag"] in ("==", "!="):
            # Integers and floats share numeric equality. Other types must
            # match: true is not 1, and the string "1" is not the number 1.
            # ===== CHAPTER 9: lists compare structurally, recursively =====
            equal = vertex_equal(left, right)
            if ast["tag"] == "==":
                return equal, None
            return not equal, None
        strings = type(left) is str and type(right) is str
        if not (numeric or strings):
            raise TypeError("Ordering comparisons require two numbers or two strings")
        # Python string ordering is lexicographic by Unicode code point:
        # the first unequal character decides; a matching shorter prefix wins.
        if ast["tag"] == "<":
            return left < right, None
        if ast["tag"] == "<=":
            return left <= right, None
        if ast["tag"] == ">":
            return left > right, None
        return left >= right, None

    # Python's operators deliberately provide the Chapter 3 behavior:
    # string + string concatenates, string * integer repeats, and integer *
    # string repeats in the opposite order. Numeric behavior is unchanged.
    if ast["tag"] in ("+", "-", "*", "/"):
        left, status = evaluate(ast["left"], environment)
        if status is not None:
            return left, status
        right, status = evaluate(ast["right"], environment)
        if status is not None:
            return right, status
        # Python treats bool as an integer; Vertex keeps truth values distinct.
        if type(left) is bool or type(right) is bool:
            raise TypeError("Arithmetic does not accept boolean operands")
        # ===== CHAPTER 11 =====
        if left is None or right is None or is_function(left) or is_function(right):
            raise TypeError("Arithmetic does not accept null or function operands")
        # ===== CHAPTER 9: + concatenates two lists into a new list =====
        # Python's own + already builds a fresh list rather than sharing
        # either operand's identity, which is exactly the copy behavior
        # concatenation needs. No other operator accepts a list operand.
        if type(left) is list or type(right) is list:
            if ast["tag"] != "+" or type(left) is not list or type(right) is not list:
                raise TypeError("Lists only support + with another list")
            return left + right, None
        if ast["tag"] == "+":
            return left + right, None
        if ast["tag"] == "-":
            return left - right, None
        if ast["tag"] == "*":
            return left * right, None
        return left / right, None

    if ast["tag"] == "print":
        result, status = evaluate(ast["expression"], environment)
        if status is not None:
            return result, status
        # Use Vertex's lowercase boolean spellings instead of Python's True/False.
        # The terminal and __output must receive the same text.
        if type(result) is bool:
            if result:
                text = "true"
            else:
                text = "false"
        elif result is None or is_function(result):
            # ===== CHAPTER 11 =====
            text = vertex_repr(result)
        elif (type(result) is list or is_object(result)):
            # ===== CHAPTER 9 =====
            text = vertex_repr(result)
        else:
            text = str(result)
        print(text)
        io_environment(environment)["__output"] = text
        return None, None

    if ast["tag"] == "statement_list":
        for statement in ast["statements"]:
            value, status = evaluate(statement, environment)
            if status is not None:
                return value, status
        return None, None

    # ===== CHAPTER 7: conditionals =====
    if ast["tag"] == "if":
        condition, status = evaluate(ast["condition"], environment)
        if status is not None:
            return condition, status
        if type(condition) is not bool:
            raise TypeError("if condition must be a boolean expression")
        # The branch not taken is never evaluated: it cannot read input,
        # exit, or fail an assertion. Both branches share this environment;
        # a block introduces no scope of its own.
        if condition:
            return evaluate(ast["then"], environment)
        if ast["else"] is not None:
            return evaluate(ast["else"], environment)
        return None, None

    # ===== CHAPTER 8: loops =====
    if ast["tag"] == "break":
        return None, "break"

    if ast["tag"] == "continue":
        return None, "continue"

    if ast["tag"] == "while":
        while True:
            condition, status = evaluate(ast["condition"], environment)
            if status is not None:
                return condition, status
            if type(condition) is not bool:
                raise TypeError("while condition must be a boolean expression")
            if not condition:
                return None, None
            value, status = evaluate(ast["body"], environment)
            if status == "break":
                return None, None
            if status is not None and status != "continue":
                # exit, a failed assertion, or anything else this loop does
                # not own: pass it outward without finishing the loop.
                return value, status
            # Normal completion and "continue" both return to the condition.

    # ===== FINAL PROJECT: exceptions =====
    if ast["tag"] == "throw":
        value, status = evaluate(ast["expression"], environment)
        if status is not None: return value, status # An exit while building the value still wins
        raise VertexError(value)

    if ast["tag"] == "try":
        pending_error = None # Error to rethrow once finally has run

        # Run the try block, then the catch block if an error happened
        try:
            value, status = evaluate(ast["body"], environment)
        except CATCHABLE_ERRORS as error:
            if ast["catch"] is None:
                pending_error = error
            else:
                environment[ast["catch_name"]] = error_value(error) # Blocks have no scope, so bind it here
                try:
                    value, status = evaluate(ast["catch"], environment)
                except CATCHABLE_ERRORS as rethrown:
                    pending_error = rethrown

        # Exit ends the program right away and skips finally, like System.exit in Java
        if pending_error is None and status == "exit": return value, status

        # Run finally, and let its own return, break, continue, exit, or throw replace the earlier result
        if ast["finally"] is not None:
            finally_value, finally_status = evaluate(ast["finally"], environment)
            if finally_status is not None: return finally_value, finally_status

        if pending_error is not None: raise pending_error
        return value, status

    if ast["tag"] == "program":
        globals_ = io_environment(environment)
        globals_.setdefault("__input", "")
        globals_.setdefault("__output", "")
        value, status = evaluate(ast["statements"], environment)
        # ===== CHAPTER 11 =====
        # The program itself is a boundary a break, continue, or return can
        # reach with nothing left to catch it, the same as a function call
        # catches break/continue -- there is no outer loop or function here
        # either.
        if status in ("break", "continue"):
            raise ValueError(f"'{status}' used outside a loop")
        if status == "return":
            raise ValueError("'return' used outside a function")
        if status is not None:
            return value, status
        return None, None

    raise ValueError(f"Unknown AST node: {ast}")


def evaluate_source(source, environment=None, source_path=None):
    """Return ((value, status), environment), retaining both result components."""
    if environment is None:
        environment = {}
    ast = parser.parse(tokenizer.tokenize(source))
    token = SOURCE_PATH.set(Path(source_path).resolve()) if source_path else None
    try:
        result = evaluate(ast, environment)
    finally:
        if token is not None:
            SOURCE_PATH.reset(token)
    return result, environment


def test_evaluate_numbers():
    print("test evaluate numbers")
    ast, rest = parser.parse_expression(tokenizer.tokenize("3*(4+5)"))
    assert rest[0]["tag"] is None
    assert evaluate(ast, {}) == (27, None)

    ast, rest = parser.parse_expression(tokenizer.tokenize("-1.5+2"))
    assert rest[0]["tag"] is None
    assert evaluate(ast, {}) == (0.5, None)


def test_evaluate_strings():
    # ===== CHAPTER 3 TESTS =====
    print("test evaluate strings")
    cases = [
        ('"dog" + "cat"', "dogcat"),
        ('"dog" * 2', "dogdog"),
        ('2 * "dog"', "dogdog"),
        ('("ha" * 3) + "!"', "hahaha!"),
    ]
    for source, expected in cases:
        ast, rest = parser.parse_expression(tokenizer.tokenize(source))
        assert rest[0]["tag"] is None
        assert evaluate(ast, {}) == (expected, None)


def test_evaluate_environments():
    print("test evaluate environments")
    result, environment = evaluate_source('name="Ada";greeting="Hello, "+name')
    assert result == (None, None)
    assert environment == {"name": "Ada", "greeting": "Hello, Ada", "__input": "", "__output": ""}


def test_evaluate_input():
    # ===== CHAPTER 3 TESTS =====
    print("test evaluate input")

    ast, rest = parser.parse_expression(tokenizer.tokenize("input()"))
    assert rest[0]["tag"] is None
    with patch("builtins.input", return_value="one line") as fake_input:
        assert evaluate(ast, {}) == ("one line", None)
        fake_input.assert_called_once_with()

    ast, rest = parser.parse_expression(
        tokenizer.tokenize('input("Your " + "name? ")')
    )
    assert rest[0]["tag"] is None
    with patch("builtins.input", return_value="Ada") as fake_input:
        assert evaluate(ast, {}) == ("Ada", None)
        fake_input.assert_called_once_with("Your name? ")

    ast, rest = parser.parse_expression(tokenizer.tokenize("input(42)"))
    assert rest[0]["tag"] is None
    with patch("builtins.input") as fake_input:
        try:
            evaluate(ast, {})
        except TypeError as error:
            assert str(error) == "input prompt must be a string"
        else:
            raise Exception("Expected TypeError for non-string input prompt")
        fake_input.assert_not_called()


def test_evaluate_print():
    # ===== CHAPTER 3 TEST: parser accepts only print(expression) =====
    print("test evaluate print")
    output = io.StringIO()
    with redirect_stdout(output):
        result, environment = evaluate_source('x="ha"*3;print(x)')
    assert result == (None, None)
    assert environment == {"x": "hahaha", "__input": "", "__output": "hahaha"}
    assert output.getvalue() == "hahaha\n"


def test_evaluate_chapter_3_program():
    # ===== CHAPTER 3 INTEGRATION TEST =====
    print("test evaluate Chapter 3 program")
    source = """
        name = input("What is your name? ");
        greeting = "Hello, " + name + "!";
        print(greeting);
        line = input();
        print("You entered: " + line)
    """

    output = io.StringIO()
    with patch("builtins.input", side_effect=["Ada", "testing"] ) as fake_input:
        with redirect_stdout(output):
            result, environment = evaluate_source(source)

    assert result == (None, None)
    assert environment == {
        "name": "Ada",
        "greeting": "Hello, Ada!",
        "line": "testing",
        "__input": "",
        "__output": "You entered: testing",
    }
    assert output.getvalue() == "Hello, Ada!\nYou entered: testing\n"
    assert fake_input.call_count == 2
    assert fake_input.call_args_list[0].args == ("What is your name? ",)
    assert fake_input.call_args_list[1].args == ()


def test_evaluate_if():
    # ===== CHAPTER 7 TEST =====
    print("test evaluate if")
    result, environment = evaluate_source('if (true) { x=1 }')
    assert result == (None, None)
    assert environment["x"] == 1

    result, environment = evaluate_source('if (false) { x=1 }')
    assert result == (None, None)
    assert "x" not in environment

    result, environment = evaluate_source('if (false) { x=1 } else { x=2 }')
    assert environment["x"] == 2

    result, environment = evaluate_source('x=1; if (true) { }; x=2')
    assert result == (None, None)
    assert environment["x"] == 2


def test_evaluate_while():
    # ===== CHAPTER 8 TEST =====
    print("test evaluate while")
    result, environment = evaluate_source('i=0; while (i < 3) { i=i+1 }')
    assert result == (None, None)
    assert environment["i"] == 3

    # A false initial condition means the body never runs.
    result, environment = evaluate_source('i=0; while (false) { i=99 }')
    assert environment["i"] == 0

    # break stops the loop and completes normally.
    result, environment = evaluate_source(
        'i=0; while (true) { i=i+1; if (i == 3) { break } }')
    assert result == (None, None)
    assert environment["i"] == 3

    # continue skips the rest of the body and reevaluates the condition.
    result, environment = evaluate_source(
        'i=0; total=0; while (i < 5) { i=i+1; if (i == 3) { continue }; total=total+i }')
    assert environment["total"] == 12  # 1+2+4+5, 3 skipped

    # exit propagates outward instead of being consumed like break.
    result, environment = evaluate_source('while (true) { exit(7) }')
    assert result == (7, "exit")


if __name__ == "__main__":
    test_evaluate_numbers()
    test_evaluate_strings()
    test_evaluate_environments()
    test_evaluate_input()
    test_evaluate_print()
    test_evaluate_chapter_3_program()
    test_evaluate_if()
    test_evaluate_while()
    print("done.")
