parent(helen, frank).
parent(frank, alice).
parent(frank, bob).

grandparent(Older, Younger) :-
    parent(Older, Middle),
    parent(Middle, Younger).
