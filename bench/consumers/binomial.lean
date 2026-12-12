open Tautology.Nat

example (n : Nat) : binom n n = 1 := binom_self n
example (n : Nat) : binom n 0 = 1 := binom_zero n
example (k n : Nat) (h : k ≤ n) :
    (k + 1) * binom (n + 1) (k + 1) = (n + 1) * binom n k := succ_mul_binom_succ h

#print axioms Tautology.Nat.binom_zero
#print axioms Tautology.Nat.succ_mul_binom_succ
