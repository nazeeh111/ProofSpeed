open OEIS_A000224
example {p : Nat} (hp : IsPrime p) (h : p % 2 = 1) : a p * (a p - 1) ∣ p ^ 2 - 1 :=
  ordowski_of_odd_prime hp h
#print axioms OEIS_A000224.ordowski_of_odd_prime
