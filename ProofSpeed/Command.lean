import ProofSpeed

/-! A read-only diagnostic for theorems and safe definitions in a Lean session. -/
open Lean Elab Command

/-- Recheck a theorem or safe definition under a fresh diagnostic name and report the kernel's
    unfold counters. No declarations are added to the live environment. -/
elab "#proofspeed " id:ident : command => do
  let n ← liftCoreM <| realizeGlobalConstNoOverloadWithInfo id
  let env := (← getEnv).toKernelEnv
  let some ci := env.find? n | throwErrorAt id "unknown declaration {n}"
  let result ← liftIO <| ProofSpeed.diagnose env ci true
  if result.isNull then throwErrorAt id "expected a theorem or safe definition, got {n}"
  let nodes ← liftIO <| ci.value? true |>.get! |>.numObjs
  let graph ← liftIO <| ProofSpeed.closure env #[n]
  let pos := (← findDeclarationRanges? n).map fun r => r.selectionRange.pos.line
  let key := if ci.isTheorem then "proof_nodes" else "value_nodes"
  let summary := Json.mkObj [
    ("name", toJson n.toString), ("kind", toJson (ProofSpeed.kind ci)), ("line", toJson pos),
    (key, toJson nodes),
    ("axioms", ProofSpeed.namesJson (graph.axioms.getD n {})),
    ("closure_count", toJson graph.size), ("diagnostic", result)]
  logInfoAt id summary.compress
