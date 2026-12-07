grandparent(Older, Younger) :-
    parent(Older, Middle),
    parent(Middle, Younger).
