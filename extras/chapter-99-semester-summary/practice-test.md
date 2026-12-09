# Structures: Semester Practice Test

Fall 2026

Answer each question in two short paragraphs. In the first, make a prediction, give an example, or state a choice. In the second, explain why, using the rule, code, or example we worked on in class. Use Chapter 99 and your class notes. Trace by hand; no code needs to run.


## What is a language?

1. The first version of Trinket was a little arithmetic parser. If our goal had only been to get `2 + 3 * 4` right, we could have used somebody else's calculator. Pick one later feature we built and explain what we learned by adding it ourselves. Point to a behavior the calculator would not have helped us explain.

2. Imagine two traffic-light controllers display exactly the same signals, but one uses a timer and the other uses a table of transitions. In class we also had Python and Go implementations of Trinket. Pick a Trinket behavior from the recap. Say what must agree between the two implementations and name an internal detail that can differ without changing that behavior.

3. Suppose we keep the same arithmetic vocabulary and still accept `2 + 3 * 4`, but make every operator group from left to right unless there are parentheses. Explain what changes in the result and in the tree. Give a second expression that would help distinguish the two rules, and predict both results.

4. Someone proposes adding `**` for exponentiation. Show what the current tokenizer might do with `2 ** 3`, then say what you would change so the intended operator reaches the parser. Give one example that would tell you whether multiplication still works as before.

## Read and run a program

5. Classify `2 + * 4` and `2 / (3 - 3)` using the stages we worked on. Say the earliest stage that should reject or fail on each and why. For one of them, explain what information an error message from that stage can report.

6. Our grammar gives a term the job of grouping multiplications. Suppose a teammate moves multiplication into the same rule as addition and has that rule build left to right. Pick an expression that would still work and another that would stop working as intended. Explain why a test set containing only one operator at a time could miss the change.

7. Take the tree interpreter from class and imagine replacing it with a translator to another language whose truth rules differ. Use `false and (1 / 0 > 0)` to explain one source-language behavior the translation must preserve. Describe a second example that would catch a translation that accidentally used the target's rules.

8. A timing comparison says the Go implementation is faster, but it includes process startup and printing. Pick one ordinary Trinket program from class. Explain how you would split the measurements to learn where the improvement came from, and say what result or effect both implementations must agree on before the comparison means anything.

## Values, types, and representation

9. Suppose our string is a capital A followed by one grinning-face emoji. Compare a loop that indexes it as Trinket does with a loop that indexes UTF-8 bytes as Go does. Say what each loop visits and which behavior you would choose for a message editor that moves a cursor.

10. A text file holds an account number larger than some integers our 64-bit floating-point representation can store exactly. Another field holds a quantity we need to add and compare. Choose how to represent each field in Trinket and explain why. Give an example of what can go wrong if you use the same representation for both.

11. Suppose a class project keeps records with `name` and `score`, and some records can acquire a `note` while the program runs. Compare our named-field objects with a Go struct or map. Say which you would choose for this particular project and what that choice lets you check earlier or makes you check later.

## Names, control, and scope

12. A teammate changes Trinket so a condition can treat `0` as false. Compare `0 and (1 / 0 > 0)` under our rule and under the rule the teammate proposes. Explain why accepting `0` and deciding to skip the right operand are separate decisions. State what the teammate still needs to decide about the result's type.

13. Imagine a loop calls a function, and the function executes `return` on the first call. The implementation then skips the rest of the loop body and terminates the loop. Explain where the return should be handled and what should happen when control comes back to the loop. Give one small observation that would expose the bug.

## Functions, modules, and quicksort

14. A function refers to a name that was bound where the function was defined. A caller happens to have a different binding with the same name. Sketch the two bindings using an example from our closure discussion. Explain what Trinket would see and how a dynamic lookup rule would change the result.

15. We used `import(path)` to get an object holding a module's bindings. Imagine a program decides which of two modules to use after reading a choice from the user. Explain how you'd organize that in Trinket and how the design would differ in Go, where imports aren't values. State one benefit of each approach for this program.

16. You want student programs to get the current time but not read arbitrary files. Describe which native operation you would expose through the host registry and which you would leave out. Explain why merely naming a Trinket function `clock` can't by itself give it access to the system clock.

17. A sort returns `[0, 1, 2, 3]` for `[3, 1, 3, 2, 0]`. Explain why a check for ascending order passes and why that isn't enough. Propose a check that catches the fault and give a case on which this particular fault could escape notice.

## Prolog and design decisions

18. A classmate says the query should return June only once because June is one person. Compare asking which grandparent Sam has with asking how that claim is established. Explain what the `Middle` argument lets us see, and describe one situation where keeping both proofs is more useful than keeping one name.

19. Add the fact that Carol is also a parent of Sam to the family example. Predict what new evidence the same Prolog query can return and which old answers remain. Then describe how a Python loop or a SQL self-join would have to keep the middle person to show the same evidence.

20. Suppose we change the recursive quicksort to put items equal to the pivot into its lower group instead of a separate equal group, and we partition the whole input as in class. Pick a list that exposes the problem. Explain what must get smaller for a recursive call to finish, and show one change that would restore that guarantee.

21. Design a small language with an expression operator and a control structure. Give regular expressions for vocabulary and a grammar for syntax. Show a program and explain its semantics. Pick a task. For example, read two numbers, print their sum, and say "They add up to zero" only if the sum is zero.
