quicksort([], []).
quicksort(Items, Sorted) :-
    Items = [Pivot|_],
    lower(Items, Pivot, Lower),
    equal(Items, Pivot, Equal),
    upper(Items, Pivot, Upper),
    quicksort(Lower, SortedLower),
    quicksort(Upper, SortedUpper),
    append(SortedLower, Equal, Left),
    append(Left, SortedUpper, Sorted).

lower(Items, Pivot, Lower) :- select_order('<', Items, Pivot, Lower).
equal(Items, Pivot, Equal) :- select_order('=', Items, Pivot, Equal).
upper(Items, Pivot, Upper) :- select_order('>', Items, Pivot, Upper).

select_order(_, [], _, []).
select_order(Wanted, [X|Xs], Pivot, Selected) :-
    compare(Actual, X, Pivot),
    select_order(Wanted, Xs, Pivot, Rest),
    keep_or_skip(Wanted, Actual, X, Rest, Selected).

keep_or_skip(Order, Order, X, Rest, [X|Rest]).
keep_or_skip(Wanted, Actual, _, Rest, Rest) :-
    Wanted \= Actual.
