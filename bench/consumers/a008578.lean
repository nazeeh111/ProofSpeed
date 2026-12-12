open OEIS_A008578
example (k : Nat) (h : 1 ≤ k) : sigma k > k * bigOmega k ↔ k = 1 ∨ IsPrime k :=
  gerasimova_conjecture_A008578 k h
#print axioms OEIS_A008578.gerasimova_conjecture_A008578
