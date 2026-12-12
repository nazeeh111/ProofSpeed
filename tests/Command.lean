import ProofSpeed.Command

def checksum (a : Nat) := a + 17
theorem checked : checksum 32 = 49 := by decide
#proofspeed checksum
#proofspeed checked
-- The diagnostic must not install either temporary declaration.
run_cmd do
  let env ← Lean.getEnv
  if env.contains `checksum._proofSpeedProbe || env.contains `checked._proofSpeedProbe then
    throwError "diagnostic declaration leaked into the live environment"
#print axioms checked
example : checksum 32 = 49 := checked
