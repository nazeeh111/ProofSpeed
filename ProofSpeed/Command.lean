import ProofSpeed

/-! A read-only diagnostic for a theorem in a user's Lean session. -/
open Lean Elab Command

/-- Recheck a theorem under a fresh diagnostic name and report the kernel's
    unfold counters. No declarations are added to the live environment. -/
elab "#proofspeed " id:ident : command => do
  let n ← liftCoreM <| realizeGlobalConstNoOverloadWithInfo id
  let env := (← getEnv).toKernelEnv
  let some ci := env.find? n | throwErrorAt id "unknown theorem {n}"
  unless ci.isTheorem do throwErrorAt id "{n} is not a theorem"
  let result ← liftIO <| ProofSpeed.diagnose env ci
  let nodes ← liftIO <| ci.value? true |>.get! |>.numObjs
  let graph ← liftIO <| ProofSpeed.closure env #[n]
  let summary := Json.mkObj [
    ("name", toJson n.toString), ("proof_nodes", toJson nodes),
    ("axioms", ProofSpeed.namesJson (graph.axioms.getD n {})),
    ("closure_count", toJson graph.size), ("diagnostic", result)]
  logInfoAt id summary.compress
