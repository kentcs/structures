# Chapter 99: Semester Summary

Structures, Fall 2026

## How We Got Here

When I have to learn a new tool, I put it in a sandbox. I try something small and see what happens. I watch it work, and I watch it fail. After a while I know a little more about what I can count on it to do.

When I was asked to teach Structures of Programming Languages, the materials felt like a museum tour. Here was COBOL in one glass case and Pascal in the next. We could look at both, but I wanted to get at the problems underneath them. What did the people who made these languages need to do? Why did they make different choices? What would happen if we tried one of those choices ourselves?

So I built a little arithmetic parser. It had to know that `2 + 3 * 4` means 14. We gave it names and ways to remember values. Then we added control flow, functions, objects, and closures. In time, building the language became most of the course. We called it Trinket. A trinket is something you take off the shelf and play with. That is what I wanted us to do with this language.

I think code has three jobs. It has to do the work. It has to show somebody how we did the work. It has to tell that person what problem we were trying to solve. An interpreter gives us a good place to practice all three. If we can find the rule that makes a program behave a certain way, we can explain it, change it, and tell what ought to happen next.

## What Is a Language?

Look at a traffic light. The red, yellow, and green lights are part of its vocabulary. The syntax tells us which displays are allowed. We don't show steady red and steady green to the same lane at the same time. The semantics tell us what a legal display asks the driver to do. Red means stop. Green means go if the way is clear. The controller makes those displays happen. Two different controllers can implement the same rules.

We can ask the same questions about a line of Trinket. The pieces of `2 + 3 * 4` are in our vocabulary. The grammar accepts that arrangement and rejects `2 + * 4`. We chose to multiply before adding, so the first expression gives 14. Another language could accept the same arrangement and group it left to right. That would give 20. Which behavior is correct depends on the rule we said we would follow.

## How the Processor Does the Work

First the tokenizer reads the text. In our Python teaching interpreter, it tries regular expressions at the current position. One recognizes numbers, others recognize `+` and `*`, and another recognizes whitespace. We don't need to give the parser the spaces in this example. We give it three number tokens and two operator tokens, in order. The tokenizer hasn't decided which arithmetic to do first. We could also write the scanner by hand or use a tool that generates one from patterns.

```mermaid
flowchart LR
    source["Source text"]
    tokens["Tokens"]
    tree["Syntax tree"]
    result["Result"]
    source -->|tokenize| tokens
    tokens -->|parse| tree
    tree -->|evaluate| result
```

The parser follows a grammar. Our recursive-descent parser has functions for rules such as expression, term, and factor. A term takes care of multiplication before returning to the expression that adds. The parentheses in `(2 + 3) * 4` make the addition part of a factor, so the tree comes out differently. Another parser might put the precedence numbers in a table next to the operators. A parser generator might take the grammar and produce the parser for us. In each case, look for the place where the rule lives.

Our interpreter walks the tree. For `2 + 3 * 4`, it needs a value for the thing on each side of `+`. It gets 2 on the left and 12 on the right, then adds. We could instead compile the tree into bytecode for a virtual machine to interpret, or compile it into instructions a processor executes directly. We could translate it into the source of another language and use that language's tools. That last approach is often called transpiling. Whichever route we take, we still owe the programmer 14.

```mermaid
flowchart LR
    tree["Syntax tree"]
    eval["Walk the tree"]
    byte["Emit bytecode"]
    native["Emit machine code"]
    source["Emit other source"]
    vm["Virtual machine"]
    cpu["Processor"]
    tools["Target language tools"]
    tree --> eval
    tree --> byte
    tree --> native
    tree --> source
    byte --> vm
    native --> cpu
    source --> tools
```

## What Are We Optimizing For?

Suppose we have to store a million image samples. At one byte apiece, the samples take 1 MB. As 64-bit floating-point numbers, they take 8 MB before we count any overhead. That can matter each time we move the data. We might store the image as bytes and use floating point for some of the arithmetic in between. If we were writing a graphics driver, we might have to use the exact representation expected by the hardware.

On machines where memory was scarce and floating-point arithmetic was slow or done in software, a short integer representation could buy us quite a lot. Floating-point hardware changes part of that calculation. It doesn't make every operation equally fast or make those extra bytes disappear.

In the Go implementation of Trinket, we use one numeric representation: 64-bit binary floating point. We have fewer rules about mixing numeric types, but we can't store every large integer exactly. The earlier Python teaching implementation distinguishes integers and floats, and Python can grow an integer as needed. Rust gives us choices such as `u8`, `i64`, `f32`, and `f64` and lets us ask for those conversions explicitly. For Trinket, we spent some of that control to make the rules easier to understand, the programs quicker to write, and the implementation easier to check. To decide what we should do in a different language, ask what we're trying to make better.

## Text, Types, and Objects

Even a string index asks us to make a choice. Take a string with a capital A followed by one grinning-face emoji. The Go implementation of Trinket counts two Unicode code points. Go's built-in string length counts five bytes for that text. JavaScript counts three UTF-16 units. All three answers follow from a different rule about what we are counting. A mark the reader sees as one character can have more than one code point, too.

We also choose when to check types and when to convert. Those are separate questions. Trinket checks values while the program runs. To add the number in the text `"2"` to 3, we can write `number("2") + 3`. JavaScript also checks values at runtime, but `"2" + 3` gives `"23"`. Go checks those operand types before the program runs. Leaving the type out of a Go declaration doesn't mean the variable can change its type later.

An object gives names to its fields. In Trinket a field can hold a function, just as it can hold a number. A Go struct names its fields in the type; when we need keys chosen at runtime, a map is another option. A JavaScript object can look up a property on its prototype. The question I want us to ask is what the reader and the implementation have to know before they can answer a simple field lookup.

Think about `a = [1, 2]; b = a; b[0] = 9;`. In Trinket, we can see the 9 through `a` because both names refer to the same list. Giving `b` a new list doesn't change what `a` refers to. Go copies the elements when we assign an array, but two slices can share an underlying array. Rust moves a `Vec` on assignment unless we ask for something else, such as borrowing it or cloning it. Saying that we assigned a value doesn't tell us whether we copied the data.

```mermaid
flowchart LR
    a["Name a"]
    b["Name b"]
    list["Shared list: [9, 2]"]
    a -->|refers to| list
    b -->|refers to| list
```

## What Gets Evaluated, and What Gets Remembered?

Look at `false and (1 / 0 > 0)`. The whole expression has to parse. The evaluator can stop after the left side, though. Here's where the Python teaching interpreter makes that choice, after evaluating and checking the left operand:

```python
if ast["tag"] == "and" and not left:
    return False, None
```

The right-side call is farther down. We never get there for this expression. `False` is the value; `None` means normal completion. A non-normal status has to get back to the part of the interpreter that can handle it. The loop handles a break, the function call handles a return, and the runner handles an exit. A Python exception travels until a handler catches it. A Go function can return an error as an ordinary value and leave the check to its caller. When we design one of these mechanisms, we have to say who handles the outcome and how it gets there.

Trinket requires a Boolean condition. Python lets a value such as `0` count as false and can return that `0` as the result of `and`. Go requires a Boolean condition and also short-circuits. Skipping the right operand and deciding what counts as true are two choices, not one.

A function can remember a binding from where it was defined. Make a counter that starts at zero and returns a function that uses `set` to increment the captured count. Make two counters. Calling `a()`, `a()`, and `b()` gives 1, 2, and 1. Each counter has its own count. Python also uses lexical scope and gives us `nonlocal` for a write to an enclosing function's binding. Common Lisp gives us lexical variables and also lets us declare a special variable whose binding can depend on which calls are active. The alternatives force us to say which name a function reads and which binding it can change.

```mermaid
flowchart LR
    a["Counter a"]
    b["Counter b"]
    ac["Its own count: 2"]
    bc["Its own count: 1"]
    a -->|retains| ac
    b -->|retains| bc
```

## What Can the Program Reach?

In Trinket, `import(path)` gives us an object through which we can use a module's bindings. In Go we import a package and refer to its exported names. JavaScript has static imports as well as a form that lets the program request a module while it runs. A native function is a different boundary: the host supplies an operation and chooses whether the Trinket program can call it.

We had a Python implementation and a faster one in Go. Changing the implementation doesn't give us permission to change what the programs mean. When comparing speed, say what we timed. Starting the program, parsing it, and producing output are all work, but a measurement can include some of those steps and omit others. Keep the expected answer fixed.

## Sort the List. Then Ask a Question.

We sorted a list by choosing its first item as a pivot and separating the lower, equal, and upper groups. The recursive version sorts the lower and upper groups and joins them around the equal group. For `[3, 1, 3, 2, 0]`, that group contains two 3s. `[0, 1, 2, 3]` is in order, but it is not the answer. We lost an occurrence. We chose to build a new list; Python makes both choices available through `sorted(...)` and `list.sort()`.

```mermaid
flowchart TB
    pivot["Pivot: 3"]
    lo["Lower: [1, 2, 0]"]
    eq["Equal: [3, 3]"]
    hi["Upper: []"]
    los["Sort lower"]
    eqs["Keep both"]
    his["Sort upper"]
    pivot --> lo
    pivot --> eq
    pivot --> hi
    lo --> los
    eq --> eqs
    hi --> his
```

Now suppose we know who is a parent of whom. Here are the relevant facts from our fictional family. A parent can be an adoptive parent.

```prolog
parent(june, alice).
parent(june, ben).
parent(june, carol).
parent(alice, sam).
parent(ben, sam).
parent(carol, ella).

grandparent_via(Grandparent, Child, Middle) :-
    parent(Grandparent, Middle),
    parent(Middle, Child).
```

Ask `grandparent_via(june, sam, Middle)`. Prolog looks for a person who satisfies both goals. Alice works. Ask for another answer and Prolog goes back to look for another match. Ben works too. Carol passes the first goal but not the second. We have two proofs of one claim. Keeping `Middle` in the query lets us see the difference. In Python we could write the loops that look for the two matching facts. In SQL we could join the parent table to itself on the middle person. All three can find the evidence. They ask the programmer to say different things about how to find it.

```mermaid
flowchart LR
    june["June"]
    alice["Alice"]
    ben["Ben"]
    sam["Sam"]
    june -->|parent| alice
    june -->|parent| ben
    alice -->|parent| sam
    ben -->|parent| sam
```

## One Last Design Question

Pick a feature from your final project. Write one sentence that says what a program using it should do. Point to where that rule belongs. Trace one ordinary case, one boundary case, and one that ought to fail or leave something untouched. If you can explain why each case goes that way, you can explain the feature. That's what I wanted us to learn by building Trinket.

## References

The accompanying Fall 2026 deck is in `lectures/semester-summary.html`. The opening draws on my dictated introduction from December 2, 2026. The rest follows the Fall lecture materials listed below.

1. Gregory DeLozier, "Simple Expressions in Trinket," Fall 2026
   lecture, slides on tokens, grammar, and evaluation:
   https://github.com/gregdelozier/structures/tree/5f2964b/current/chapter-01-simple-expressions/lectures
2. Gregory DeLozier, "Lists and Indexing" and "Objects," Fall 2026
   lectures, slides on aliasing and shared values:
   https://github.com/gregdelozier/structures/tree/5f2964b/current/chapter-09-lists-and-indexing/lectures
   and https://github.com/gregdelozier/structures/tree/5f2964b/current/chapter-10-objects/lectures
3. Gregory DeLozier, "Logical Operators," "Returning Status," and
   "Loops," Fall 2026 lectures, slides on skipped operands and
   propagation:
   https://github.com/gregdelozier/structures/tree/5f2964b/current/chapter-05-logical-operators/lectures
   and https://github.com/gregdelozier/structures/tree/5f2964b/current/chapter-06-returning-status/lectures
   and https://github.com/gregdelozier/structures/tree/5f2964b/current/chapter-08-loops/lectures
4. Gregory DeLozier, "Scope and Closures" and "Closure Objects and
   set," Fall 2026 lectures, slides on defining environments and
   captured bindings:
   https://github.com/gregdelozier/structures/tree/5f2964b/current/chapter-12-scope-and-closures/lectures
5. Gregory DeLozier, "Native Functions," "Modules Are Programs,"
   and "A Faster Implementation," Fall 2026 lectures:
   https://github.com/gregdelozier/structures/tree/5f2964b/current/chapter-13-native-functions-and-modules/lectures
   and https://github.com/gregdelozier/structures/tree/5f2964b/current/chapter-14-a-faster-implementation/lectures
6. Gregory DeLozier, "Functional Style," "Prolog," and "Recursive
   Lists and Quicksort," Fall 2026 lectures:
   https://github.com/gregdelozier/structures/tree/5f2964b/current/chapter-15-functional-programming/lectures
   and https://github.com/gregdelozier/structures/tree/5f2964b/current/chapter-16-logic-programming/lectures
