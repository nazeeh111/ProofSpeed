import Bench.Counts

example : Counts.pairs 768 = 294528 := Counts.handshakes
example : Counts.pairs 768 + 1 = 294529 := Counts.downstream
example : 294528 = Counts.pairs 768 := Counts.reversed
#print axioms Counts.handshakes
#print axioms Counts.reversed
#print axioms Counts.downstream
