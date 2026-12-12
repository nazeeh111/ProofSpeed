open PhysProofSoC.LandauerTile
example (x y : BitVec 64) : bitErasures x y ≤ 64 := bitErasures_le_64 x y
example (x y : BitVec 64) : bitToggles x y = bitToggles y x := bitToggles_symm x y
#print axioms PhysProofSoC.LandauerTile.bitErasures_le_64
