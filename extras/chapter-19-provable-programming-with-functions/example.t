function lower(t, n) {
    if (t == []) { return [] };
    if (head(t) < n) {
        return [head(t)] + lower(tail(t), n)
    };
    return lower(tail(t), n)
};

function equal(t, n) {
    if (t == []) { return [] };
    if (head(t) == n) {
        return [head(t)] + equal(tail(t), n)
    };
    return equal(tail(t), n)
};

function upper(t, n) {
    if (t == []) { return [] };
    if (head(t) > n) {
        return [head(t)] + upper(tail(t), n)
    };
    return upper(tail(t), n)
};

function sort(s) {
    if (s == []) { return [] };
    n = head(s);
    return sort(lower(s, n)) + equal(s, n) + sort(upper(s, n))
};

original = [3, 1, 3, 2, 0];
print(sort(original));
print(original);
