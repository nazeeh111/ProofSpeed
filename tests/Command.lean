import ProofSpeed.Command

def checksum (a : Nat) := a + 17
theorem checked : checksum 32 = 49 := by decide
#proofspeed checked
#print axioms checked
example : checksum 32 = 49 := checked
