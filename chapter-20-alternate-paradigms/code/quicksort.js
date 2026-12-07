function sort(items) {
    if (items.length === 0) return [];

    const pivot = items[0];
    const lower = items.filter(value => value < pivot);
    const equal = items.filter(value => value === pivot);
    const upper = items.filter(value => value > pivot);

    return [...sort(lower), ...equal, ...sort(upper)];
}

const original = [3, 1, 3, 2, 0];
console.log(JSON.stringify(sort(original)));
console.log(JSON.stringify(original));
