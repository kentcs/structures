// Final Project - Try/Catch Demo
// Shows try, catch, finally, and throw in Vertex
// 12/13/2026
// Austin Sternberg

// Built-in errors arrive as objects with a name and a message
try {
    x = [1, 2, 3][10]
} catch (error) {
    print(error.name + ": " + error.message)
};

// Any value can be thrown, and it arrives unchanged
try {
    throw "a plain string"
} catch (error) {
    print("caught " + error)
};

// Errors pass through function calls until something catches them
function withdraw(balance, amount) {
    if (amount > balance) {
        throw {"name": "BalanceError", "message": "not enough money"}
    };
    return balance - amount
};

function safeWithdraw(balance, amount) {
    try {
        return withdraw(balance, amount)
    } catch (error) {
        print(error.name + ": " + error.message);
        return balance
    } finally {
        print("receipt printed")
    }
};

print(safeWithdraw(100, 30));
print(safeWithdraw(100, 500));

// A catch block can rethrow to an outer try
try {
    try {
        x = 1 / 0
    } catch (error) {
        throw "rethrown " + error.name
    }
} catch (error) {
    print(error)
};

// Native function errors are catchable too
read = native("io.read", ["path"]);
try {
    read("no-such-file.txt")
} catch (error) {
    print("read failed: " + error.name)
};

// finally runs on every loop pass, including continue and break
i = 0;
while (true) {
    i = i + 1;
    try {
        if (i < 3) { continue };
        break
    } finally {
        print("pass " + string(i))
    }
};

// An uncaught error ends the program with its name, message, and exit status 1
throw {"name": "DemoError", "message": "this one is not caught"};
print("never printed")
