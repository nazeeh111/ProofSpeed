open Cantor
example (f : Nat → Seq) : ∃ s : Seq, ∀ n, f n ≠ s := not_surjective f
example {α : Type u} (f : α → α → Prop) : ∃ s : α → Prop, ∀ a, f a ≠ s := cantor f
#print axioms Cantor.diagonal_differs
#print axioms Cantor.uncountable
