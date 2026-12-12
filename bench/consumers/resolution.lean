open Resolution

example {cert : Cert} (h : checkProof cert = true) :
    ¬ ∃ a : Assign, ∀ c ∈ cert.base, Sat a c := checkProof_sound h

example {a b : Clause} {l : Lit} (h : SameSet a b = true) : l ∈ a ↔ l ∈ b :=
  ⟨sameSet_mem h, sameSet_mem' h⟩

#print axioms Resolution.checkProof_sound
#print axioms Resolution.sameSet_mem
