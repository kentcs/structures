join([], Right, Right).
join([Head|Tail], Right, [Head|Rest]) :-
    join(Tail, Right, Rest).
