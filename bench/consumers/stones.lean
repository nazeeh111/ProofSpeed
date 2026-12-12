open SteppingStones
example : Achievable 7 71 := witness_n7
example (n k : Nat) (h : Achievable n k) : k < 714 * n := linear_upper_explicit n k h
#print axioms SteppingStones.witness_n7
#print axioms SteppingStones.initial_prior
