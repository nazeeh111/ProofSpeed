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

/-- A generated theorem can be present in several sibling modules.
    Its proof can refer to different private helpers. Retain the common
    edges and all possible edges so queries are independent of which
    proof Lean selects when importing the siblings. -/
private structure Edges where
  common : NameSet
  possible : NameSet

private abbrev Variants := Std.HashMap Name Edges

private def reachable (env : Kernel.Environment) (allowed : Std.HashSet Name)
    (variants : Variants) (upper : Bool) (root : Name) : IO (Std.HashSet Name) := do
  let mut pending := #[root]
  let mut seen : Std.HashSet Name := {}
  while let some name := pending.back? do
    pending := pending.pop
    if seen.contains name then continue
    seen := seen.insert name
    let some child := env.find? name | throw (IO.userError s!"missing checked value {name}")
    let deps := match variants[name]? with
      | some edges => if upper then edges.possible else edges.common
      | none => child.getUsedConstantsAsSet
    for dep in deps do
      if allowed.contains dep then pending := pending.push dep
  return seen

/-- External modules have been checked to contain no local modules.
    Both bounds include types and values. A requested edge is reported
    only if it is present in every resolution of repeated proofs. -/
private def traceUses (env : Kernel.Environment) (locals : Array Name)
    (root : Input) (requested : List String) (variants : Variants) : IO Json := do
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
    let lower ← reachable env allowed variants false ci.name
    let upper ← if variants.isEmpty then pure lower else reachable env allowed variants true ci.name
    for key in requested do
      let name := key.toName
      unless lower.contains name == upper.contains name do
        throw (IO.userError s!"ambiguous dependency of {ci.name} on {name} through repeated proofs")
      if lower.contains name then
        found := found.insert name ((found.getD name {}).insert ci.name)
  return Json.mkObj (found.toList.map fun (n, uses) => (n.toString, namesJson uses))

/-- Stock replay can reuse a previous theorem of the same type. Check
    the additional proof too. Track the dependencies of every copy for
    the axiom audit, including edges that occur in only one body. -/
private def repeatedProofs (env : Kernel.Environment) (input : Input)
    (locals : Std.HashSet Name) (variants : Variants) :
    IO (Array TheoremVal × Array Name × Variants) := do
  let mut copies := #[]
  let mut dependencies := #[]
  let mut groups := variants
  for ci in input.data.constants do
    let some prior := env.find? ci.name | continue
    let .thmInfo value := ci | throw (IO.userError s!"duplicate non-theorem {ci.name}")
    unless sameDeclaration prior ci do
      throw (IO.userError s!"incompatible repeated declaration {ci.name}")
    let old := prior.getUsedConstantsAsSet
    let deps := ci.getUsedConstantsAsSet
    if deps.contains ci.name then
      throw (IO.userError s!"recursive repeated theorem {ci.name}")
    let previous := groups.getD ci.name ⟨old, old⟩
    let mut common : NameSet := {}
    let mut different := groups.contains ci.name
    for dep in previous.common do
      if deps.contains dep then common := common.insert dep
      else if locals.contains dep then different := true
    for dep in deps do
      if locals.contains dep && !previous.possible.contains dep then different := true
      dependencies := dependencies.push dep
    if different then
      groups := groups.insert ci.name ⟨common, previous.possible ++ deps⟩
    copies := copies.push value
  return (copies, dependencies, groups)

private def checkCopies (env : Kernel.Environment) (copies : Array TheoremVal) : IO Unit := do
  for value in copies do
    let name := Name.str value.name "_proofSpeedDuplicate"
    if (env.find? name).isSome then throw (IO.userError s!"audit name collision {name}")
    let decl := Declaration.thmDecl {value with name, all := [name]}
    let .ok _ := env.addDeclCore 0 0 decl none |
      throw (IO.userError s!"kernel rejected repeated proof {value.name}")

/-- A module-qualified name preserves independently generated copies.
    The closure table uses one proof per name. Check that the direct
    dependencies of *each* proof give that same axiom set before reporting
    the result. No runtime-only declaration gets a mathematical receipt. -/
private def catalog (files : Array (Name × Input)) (graph : Graph) : IO Json := do
  let mut modules := []
  for (moduleName, input) in files do
    let mut rows := #[]
    for ci in input.data.constants do
      let logical := !compilerOnly input ci
      let axioms ← if logical then do
        let mut actual : NameSet := {}
        for dep in ci.getUsedConstantsAsSet do
          actual := actual ++ graph.axioms.getD dep {}
        unless listNames actual == listNames (graph.axioms.getD ci.name {}) do
          throw (IO.userError s!"inconsistent axiom dependencies for {moduleName}.{ci.name}")
        pure (namesJson actual)
      else pure Json.null
      let value := ci.value? true
      let nodes ← match value with
        | some v => v.numObjs
        | none => pure 0
      rows := rows.push (Json.mkObj [
        ("name", toJson ci.name.toString), ("kind", toJson (kind ci)),
        ("universes", toJson (ci.levelParams.map toString)), ("axioms", axioms),
        ("type_hash", toJson (toString (hash ci.type))), ("type_nodes", toJson (← ci.type.numObjs)),
        ("value_hash", toJson (value.map fun e => toString (hash e))), ("value_nodes", toJson nodes),
        ("kernel_replayed", toJson logical), ("private", toJson (isPrivateName ci.name)),
        ("internal", toJson ci.name.isInternal)])
    modules := (moduleName.toString, Json.arr rows) :: modules
  return Json.mkObj modules

/-- This is a measurement of actual local replay. It neither issues an
    optimization verdict nor replaces paired, module-level comparison. -/
def replay (home : System.FilePath) (root : Name) (requested : List String)
    (includeCatalog := false) : IO Json := do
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
  let locals : Std.HashSet Name := .ofArray (idx.localFiles.flatMap fun pair => pair.2.data.constNames)
  let mut copiesChecked := 0
  let mut variants : Variants := {}
  let mut extraDeps := #[]
  let mut kernel := 0
  let mut work := 0
  let mut count := 0
  for (name, input) in idx.localFiles do
    if imported.contains name then
      throw (IO.userError s!"local module {name} was loaded with external imports")
    checkInput base.toKernelEnv input
    let (copies, extra, groups) ← repeatedProofs env input locals variants
    variants := groups
    extraDeps := extraDeps ++ extra
    copiesChecked := copiesChecked + copies.size
    let start ← IO.monoNanosNow
    let alloc ← IO.getNumHeartbeats
    env ← env.replay input.constants
    checkCopies env copies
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
  let auditRoots := allRoots ++ extraDeps
  let graph ← closure env auditRoots
  let uses ← traceUses env allRoots rootInput requested variants
  let mut used : NameSet := {}
  for n in auditRoots do
    for ax in graph.axioms.getD n {} do used := used.insert ax
  let t₄ ← IO.monoNanosNow
  let detail ← if includeCatalog then do
    let data ← catalog idx.localFiles graph
    pure [("declarations", data), ("index_ns", toJson ((← IO.monoNanosNow) - t₄))]
  else pure []
  return Json.mkObj (detail ++ [
    ("root", toJson root.toString), ("modules", .arr modules), ("count", toJson count),
    ("rechecked_duplicates", toJson copiesChecked),
    ("replayed", toJson allRoots.size), ("external_modules", toJson base.header.moduleNames.size),
    ("read_ns", toJson (t₁ - t₀)), ("import_ns", toJson (t₂ - t₁)),
    ("kernel_ns", toJson kernel), ("kernel_allocations", toJson work),
    ("closure_count", toJson graph.size), ("axioms", namesJson used),
    ("audit_ns", toJson (t₄ - t₃)), ("used_by", uses)])

end Tree
end ProofSpeed
