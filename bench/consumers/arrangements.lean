open FORM20619

example {K : Type} [LinearOrderedField K] (A : Arrangement K) (hk : 3 ≤ A.points.length) :
    A.lines.length ≤ A.points.length + 1 := haridis_conjecture_1 A hk

example {K : Type} [LinearOrderedField K] (A : Arrangement K) (hk : 3 ≤ A.points.length)
    (hls : IsLinearSpace A) :
    IsNearPencil A ∨ (A.points.length = 5 ∧ A.lines.length = 6) :=
  haridis_linear_space_classification A hk hls

#print axioms FORM20619.add_right_cancel
#print axioms FORM20619.mul_div_cancel
#print axioms FORM20619.haridis_conjecture_1
#print axioms FORM20619.haridis_linear_space_classification
