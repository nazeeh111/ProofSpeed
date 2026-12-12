import ProofSpeed

/-!
Replay the compiled local import graph in one fresh process. External
imports are loaded once. The graph comes from the module headers, so no
source scanner or precomputed list determines which proofs get replayed.
-/

open Lean
namespace ProofSpeed
namespace Tree

private structure Index where
  seen : NameSet := {}
  pending : NameSet := {}
  localFiles : Array (Name × Input) := #[]
  external : Array Import := #[]

private partial def visit (home : System.FilePath) (entry : Import) (idx : Index) : IO Index := do
  let name := entry.module
  if idx.pending.contains name then throw (IO.userError s!"import cycle at {name}")
  if idx.seen.contains name then return idx
  let idx := {idx with seen := idx.seen.insert name}
  let file := modToFilePath home name "olean"
  if !(← file.pathExists) then
    return {idx with external := idx.external.push entry}
  if (← IO.FS.realPath (← findOLean name)) != (← IO.FS.realPath file) then
    throw (IO.userError s!"ambiguous local object for {name}")
  let input ← readInput file
  let mut idx := {idx with pending := idx.pending.insert name}
  for dep in input.header.imports do
    idx ← visit home dep idx
  return {idx with pending := idx.pending.erase name, localFiles := idx.localFiles.push (name, input)}

/-- Follow both types and values. The external environment has already
    been checked to contain no local modules, so no edge through it can
    lead back into the local graph. -/
private def traceUses (env : Kernel.Environment) (locals : Array Name)
    (root : Input) (requested : List String) : IO Json := do
  if requested.isEmpty then return Json.mkObj []
  let allowed : Std.HashSet Name := .ofArray locals
  let mut found : Std.HashMap Name NameSet := {}
  for key in requested do
    let name := key.toName
    unless allowed.contains name && name.toString == key do
      throw (IO.userError s!"unknown local declaration {key}")
    found := found.insert name {}
  for ci in root.data.constants do
    if !ci.isTheorem || isPrivateName ci.name || ci.name.isInternal then continue
    let mut pending := #[ci.name]
    let mut seen : Std.HashSet Name := {}
    while let some name := pending.back? do
      pending := pending.pop
      if seen.contains name then continue
      seen := seen.insert name
      if let some names := found[name]? then
        found := found.insert name (names.insert ci.name)
      let some child := env.find? name | throw (IO.userError s!"missing checked value {name}")
      for dep in child.getUsedConstantsAsSet do
        if allowed.contains dep then pending := pending.push dep
  return Json.mkObj (found.toList.map fun (n, uses) => (n.toString, namesJson uses))

/-- This is a measurement of actual local replay. It neither issues an
    optimization verdict nor replaces paired, module-level comparison. -/
def replay (home : System.FilePath) (root : Name) (requested : List String) : IO Json := do
  let t₀ ← IO.monoNanosNow
  let idx ← visit home {module := root} {}
  let some (last, rootInput) := idx.localFiles.back? | throw (IO.userError "no local objects")
  unless last == root do
    throw (IO.userError s!"missing local root {root}")
  let t₁ ← IO.monoNanosNow
  let (_, state) ← (importModulesCore idx.external).run
  let base ← finalizeImport state idx.external {} 0 false false (isModule := true)
  let imported := NameSet.ofList base.header.moduleNames.toList
  let mut env := base.toKernelEnv
  let t₂ ← IO.monoNanosNow
  let mut modules := #[]
  let mut allRoots := #[]
  let mut kernel := 0
  let mut work := 0
  let mut count := 0
  for (name, input) in idx.localFiles do
    if imported.contains name then
      throw (IO.userError s!"local module {name} was loaded with external imports")
    checkInput env input
    let start ← IO.monoNanosNow
    let alloc ← IO.getNumHeartbeats
    env ← env.replay input.constants
    let beats := (← IO.getNumHeartbeats) - alloc
    let duration := (← IO.monoNanosNow) - start
    let names := roots input
    allRoots := allRoots ++ names
    kernel := kernel + duration
    work := work + beats
    count := count + input.constants.size
    modules := modules.push (Json.mkObj [
      ("module", toJson name.toString), ("count", toJson input.constants.size),
      ("replayed", toJson names.size), ("replay_commands", toJson (replayCommands input)),
      ("kernel_ns", toJson duration), ("kernel_allocations", toJson beats)])
  let t₃ ← IO.monoNanosNow
  let graph ← closure env allRoots
  let uses ← traceUses env allRoots rootInput requested
  let mut used : NameSet := {}
  for n in allRoots do
    for ax in graph.axioms.getD n {} do used := used.insert ax
  let t₄ ← IO.monoNanosNow
  return Json.mkObj [
    ("root", toJson root.toString), ("modules", .arr modules), ("count", toJson count),
    ("replayed", toJson allRoots.size), ("external_modules", toJson base.header.moduleNames.size),
    ("read_ns", toJson (t₁ - t₀)), ("import_ns", toJson (t₂ - t₁)),
    ("kernel_ns", toJson kernel), ("kernel_allocations", toJson work),
    ("closure_count", toJson graph.size), ("axioms", namesJson used),
    ("audit_ns", toJson (t₄ - t₃)), ("used_by", uses)]

end Tree
end ProofSpeed
