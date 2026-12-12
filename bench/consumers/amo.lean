open Amo

example (n : Nat) (x : Nat → Bool) :
    AMO n x ↔ ∃ y, CNF.eval (comb n x y) (chen n).cls = true := chen_amo n x

example : (seqCounter 5 (by decide)).cls.length = 11 := seqCounter_len 5 (by decide)
#print axioms Amo.chen_amo
#print axioms Amo.chen_len_eq
