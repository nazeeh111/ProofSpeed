import FVSquad.IsContinuousEnts
open FVSquad.IsContinuousEnts
example (a b : Nat) (h : a + 1 < b) : isContinuousEnts [a] [b] = false := ICE4_gap_false a b h
example (a b : Nat) (h : b ≤ a) : isContinuousEnts [a] [b] = false := ICE5_overlap_false a b h
#print axioms FVSquad.IsContinuousEnts.ICE4_gap_false
#print axioms FVSquad.IsContinuousEnts.ICE5_overlap_false
