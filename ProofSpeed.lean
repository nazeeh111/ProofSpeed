import Lean
import Lean.Replay

/-!
# ProofSpeed

A module is replayed against its direct imports. Both alternatives use the same
parent kernel environment. Type and definition comparisons are structural, never
based on the hashes in the report. Diagnostic rechecks are outside timed replay.
-/
open Lean

namespace ProofSpeed

abbrev Table := Std.HashMap Name ConstantInfo

structure Input where
  header : ModuleData
  data : ModuleData
  constants : Table

/-- Read all parts, since an exported interface may omit theorem bodies. -/
def readInput (file : System.FilePath) : IO Input := do
  let mut files := #[file]
  for level in [OLeanLevel.server, OLeanLevel.private] do
    let part := level.adjustFileName file
    if ← part.pathExists then files := files.push part
  let parts ← readModuleDataParts files
  let some (header, _) := parts[0]? | throw (IO.userError "empty module")
  let some (data, _) := parts.back? | throw (IO.userError "no module data")
  if data.constants.size != data.constNames.size then
    throw (IO.userError "name table length mismatch")
  let mut constants : Table := {}
  for name in data.constNames, c in data.constants do
    if name != c.name || constants.contains name then
      throw (IO.userError s!"invalid or duplicate declaration {name}")
    constants := constants.insert name c
  return {header, data, constants}

def parentEnv (input : Input) : IO Kernel.Environment := do
  let imports := input.header.imports
  let (_, state) ← (importModulesCore imports).run
  let env ← finalizeImport state imports {} 0 false false (isModule := true)
  return env.toKernelEnv

def kind : ConstantInfo → String
  | .thmInfo _ => "theorem"
  | .axiomInfo _ => "axiom"
  | .defnInfo _ => "definition"
  | .opaqueInfo _ => "opaque"
  | .inductInfo _ => "inductive"
  | .ctorInfo _ => "constructor"
  | .recInfo _ => "recursor"
  | .quotInfo _ => "quotient"

def listNames (s : NameSet) : Array Name := Id.run do
  let mut a := #[]
  for n in s do a := a.push n
  return a.qsort Name.lt

def namesJson (s : NameSet) := toJson ((listNames s).map toString)

def foundations : NameSet := .ofList
  ["propext".toName, "Quot.sound".toName, "Classical.choice".toName]

structure Graph where
  axioms : Std.HashMap Name NameSet
  size : Nat

/--
Read actual types and bodies, including opaque values. Propagate used axioms
backwards over the reverse dependency graph to a fixed point. This also handles
cycles in inductive blocks and does not trust an imported axiom summary.
-/
def closure (env : Kernel.Environment) (roots : Array Name) : IO Graph := do
  let mut todo := roots
  let mut seen : Std.HashSet Name := {}
  let mut parents : Std.HashMap Name (Array Name) := {}
  let mut queue : Array (Name × Name) := #[]
  while let some n := todo.back? do
    todo := todo.pop
    if seen.contains n then continue
    seen := seen.insert n
    let some ci := env.find? n | throw (IO.userError s!"unresolved dependency {n}")
    if ci.isUnsafe || ci.isPartial then throw (IO.userError s!"unsafe or partial dependency {n}")
    if let .axiomInfo _ := ci then
      if !foundations.contains n then throw (IO.userError s!"forbidden axiom {n}")
      queue := queue.push (n, n)
    for dep in ci.getUsedConstantsAsSet do
      parents := parents.alter dep fun entries => some ((entries.getD #[]).push n)
      todo := todo.push dep
  let mut axioms : Std.HashMap Name NameSet := {}
  while let some (n, ax) := queue.back? do
    queue := queue.pop
    let old := axioms.getD n {}
    if old.contains ax then continue
    axioms := axioms.insert n (old.insert ax)
    for p in parents.getD n #[] do queue := queue.push (p, ax)
  return { axioms, size := seen.size }

/-- Compiler-only values must be identical on both sides. No mathematical
    dependency can reach them. Lean 4.36 generates a runtime tag function
    beside the logical constructor-index definition for multi-constructor types. -/
def compilerOnly (input : Input) (c : ConstantInfo) : Bool := Id.run do
  let .defnInfo code := c | return false
  if !(c.isUnsafe || c.isPartial) then return false
  match code.name with
  | .str base "_unsafe_rec" =>
    let some (.defnInfo logical) := input.constants[base]? | return false
    return logical.safety == .safe && logical.levelParams == code.levelParams &&
      logical.type.equal code.type
  | .str (.str base "ctorIdx") "_impl" =>
    if !c.isUnsafe || c.isPartial then return false
    let some (.inductInfo info) := input.constants[base]? | return false
    let some (.defnInfo logical) := input.constants[Name.str base "ctorIdx"]? | return false
    let body := code.value.getLambdaBody
    return info.ctors.length > 1 && logical.safety == .safe &&
      logical.levelParams == code.levelParams && logical.type.equal code.type &&
      body.getAppFn.isConstOf "getObjTagNat".toName && body.getAppNumArgs == 2 &&
      body.appArg!.equal (mkBVar 0)
  | _ => return false

def roots (i : Input) :=
  (i.data.constants.filter (fun c => !compilerOnly i c)).map (·.name)

def checkInput (base : Kernel.Environment) (input : Input) : IO Unit := do
  for ci in input.data.constants do
    if (ci.isUnsafe || ci.isPartial) && !compilerOnly input ci then
      throw (IO.userError s!"cannot certify unsafe or partial declaration {ci.name}")
    if let .axiomInfo _ := ci then
      throw (IO.userError s!"new axiom {ci.name}")
    if (base.find? ci.name).isSome then
      throw (IO.userError s!"declaration shadows an import {ci.name}")

def sameDeclaration (a b : ConstantInfo) : Bool :=
  a.name == b.name && a.levelParams == b.levelParams && a.type.equal b.type &&
  match a, b with
  | .thmInfo x, .thmInfo y => x.all == y.all
  | .defnInfo x, .defnInfo y => x.value.equal y.value && a == b
  | .opaqueInfo x, .opaqueInfo y => x.value.equal y.value && a == b
  | _, _ => a == b

private def sameImports (a b : Array Import) : Bool := Id.run do
  if a.size != b.size then return false
  for x in a, y in b do
    if x.module != y.module || x.importAll != y.importAll ||
        x.isExported != y.isExported || x.isMeta != y.isMeta then return false
  return true

private def compareLevel (a b : ModuleData) : IO Unit := do
  if a.isModule != b.isModule || !sameImports a.imports b.imports then
    throw (IO.userError "changed imports or module visibility")
  if a.constants.size != b.constants.size then
    throw (IO.userError "declaration set changed")
  let byName : Table := b.constants.foldl (fun m c => m.insert c.name c) {}
  for x in a.constants do
    let some y := byName[x.name]? | throw (IO.userError s!"removed declaration {x.name}")
    if !sameDeclaration x y then
      throw (IO.userError s!"contract mismatch for {x.name} ({kind x})")

/-- Compare the mathematical interface at both visibility levels. This
    inventories proof changes. It does not authorize a replacement. -/
def compareInterface (before after : Input) : IO Json := do
  compareLevel before.header after.header
  compareLevel before.data after.data
  let mut changed := #[]
  for c in before.data.constants do
    if let .thmInfo x := c then
      let some (.thmInfo y) := after.constants[c.name]? | throw (IO.userError s!"missing {c.name}")
      if !x.value.equal y.value then changed := changed.push c.name.toString
  return Json.mkObj [("checked", toJson before.constants.size), ("changed", toJson changed)]

/-- Inventory differences in a bounded batch of already compiled objects.
    The caller must replay the graph and check every changed proof group. -/
def inventory (original candidate : System.FilePath) (modules : List String) : IO Json := do
  let mut rows := []
  for label in modules do
    let name := label.toName
    let a ← readInput (modToFilePath original name "olean")
    let b ← readInput (modToFilePath candidate name "olean")
    try
      rows := (label, ← compareInterface a b) :: rows
    catch ex =>
      throw (IO.userError s!"{label} {ex}")
  return Json.mkObj rows

/-- Exact kernel expressions, including binder names and binder information. -/
def compareModules (before after : Input) : IO Json := do
  let differences ← compareInterface before after
  let parent ← parentEnv before
  checkInput parent before
  checkInput parent after
  let original ← parent.replay before.constants
  let allowed ← closure original (roots before)
  let candidate ← parent.replay after.constants
  let actual ← closure candidate (roots after)
  for c in before.data.constants do
    let n := c.name
    let old := allowed.axioms.getD n {}
    for ax in actual.axioms.getD n {} do
      if !old.contains ax then throw (IO.userError s!"{n} gains axiom {ax}")
  return differences

/-- Recheck the same value under a fresh name with stock unfolding counters.
    The timed replay uses the original names and has diagnostics disabled.
    Definition diagnostics must be requested separately. The original types,
    bodies, reducibility hints and safety flags are left intact. -/
def diagnose (env : Kernel.Environment) (ci : ConstantInfo) (definitions := false) : IO Json := do
  let name := Name.str ci.name "_proofSpeedProbe"
  let decl? : Option Declaration := match ci with
    | .thmInfo v => some (.thmDecl {v with name, all := [name]})
    | .defnInfo v =>
      if definitions && v.safety == .safe then some (.defnDecl {v with name, all := [name]})
      else none
    | _ => none
  let some decl := decl? | return .null
  if (env.find? name).isSome then throw (IO.userError s!"diagnostic name collision {name}")
  let env := env.resetDiag.enableDiag true
  let start ← IO.monoNanosNow
  let hb ← IO.getNumHeartbeats
  let .ok checked := env.addDeclCore 0 0 decl none |
    throw (IO.userError s!"diagnostic recheck failed for {ci.name}")
  let steps := (← IO.getNumHeartbeats) - hb
  let elapsed := (← IO.monoNanosNow) - start
  let mut counts : Array (Name × Nat) := #[]
  for (n, k) in checked.diagnostics.unfoldCounter do
    counts := counts.push (n,k)
  let total := counts.foldl (fun t item => t + item.2) 0
  let top := (counts.qsort fun x y => x.2 > y.2).take 12
  return Json.mkObj [
    ("ns", toJson elapsed), ("allocations", toJson steps), ("unfolds", toJson total),
    ("reductions", toJson (top.map fun (n,k) => Json.mkObj
      [("constant", toJson n.toString), ("count", toJson k)]))]

/-- Number of declarations added by a replay such as Lean4Lean's numAdded.
    An inductive block is one kernel operation. Its constructors and recursors
    are generated by that operation and verified separately by the checker. -/
def replayCommands (input : Input) : Nat := Id.run do
  let mut count := 0
  for ci in input.data.constants do
    if ci.isUnsafe || ci.isPartial then continue
    match ci with
    | .ctorInfo _ | .recInfo _ => pure ()
    | .inductInfo info =>
      if info.all.head? == some info.name then count := count + 1
    | _ => count := count + 1
  return count

/-- A proposal may use an available extensionality theorem for the carrier
    of a stated equality. Searching by name is only a hint to elaboration. -/
def extensionality? (env : Kernel.Environment) (ci : ConstantInfo) : Option String := do
  guard ci.isTheorem
  let target := ci.type.getForallBody
  guard (target.isAppOfArity ``Eq 3)
  let some carrier := target.getAppArgs[0]!.getAppFn.constName? | none
  let ext := Name.str carrier "ext"
  let some lemmaInfo := env.find? ext | none
  guard lemmaInfo.isTheorem
  guard (!isPrivateName ext && !ext.isInternal)
  return ext.toString

/-- Look for a law on representatives and a commuting theorem in the
    *existing* environment. Names only guide the search. The types must
    refer to the operations and the same map into the quotient. -/
def liftHint? (env : Kernel.Environment) (input : Input) (ci : ConstantInfo) : Option Json := do
  guard ci.isTheorem
  let target := ci.type.getForallBody
  guard (target.isAppOfArity ``Eq 3)
  let .str q law := ci.name | none
  guard (target.getAppArgs[0]!.getAppFn.isConstOf q)
  let some (.defnInfo quot) := env.find? q | none
  let body := quot.value.getLambdaBody
  guard (body.isAppOfArity ``Quotient 2)
  let sigma := body.getAppArgs[0]!
  guard (sigma.isAppOfArity ``Sigma 2)
  let some rep := sigma.getAppArgs[1]!.getLambdaBody.getAppFn.constName? | none
  let some (.inductInfo structureInfo) := env.find? rep | none
  guard (structureInfo.ctors.length == 1)
  let some (.thmInfo base) := env.find? (.str rep law) | none
  let op :: _ :: _ := law.splitOn "_" | none
  let lifted := Name.str q op
  let original := Name.str rep op
  guard (ci.type.getUsedConstantsAsSet.contains lifted)
  guard (base.type.getUsedConstantsAsSet.contains original)
  for candidate in input.data.constants do
    let .defnInfo injection := candidate | continue
    let .str ns field := injection.name | continue
    if ns != rep || !(injection.type.getForallBody.getAppFn.isConstOf q) ||
        !(injection.type.getUsedConstantsAsSet.contains rep) then continue
    let some (.thmInfo bridge) := env.find? (.str q (op ++ "_" ++ field)) | continue
    let uses := bridge.type.getUsedConstantsAsSet
    if uses.contains lifted && uses.contains original && uses.contains injection.name then
      return Json.mkObj [("injection", toJson injection.name.toString),
        ("map", toJson bridge.name.toString), ("law", toJson base.name.toString)]
  none

def replayModule (file : System.FilePath) (detail : Bool) (definitions := false) : IO Json := do
  let t0 ← IO.monoNanosNow
  let input ← readInput file
  let t1 ← IO.monoNanosNow
  let base ← parentEnv input
  let t2 ← IO.monoNanosNow
  checkInput base input
  let start ← IO.monoNanosNow
  let alloc ← IO.getNumHeartbeats
  let checked ← base.replay input.constants
  let beats := (← IO.getNumHeartbeats) - alloc
  let stop ← IO.monoNanosNow
  let times := [("read_ns", toJson (t1-t0)), ("import_ns", toJson (t2-t1)),
    ("kernel_ns", toJson (stop-start)), ("kernel_allocations", toJson beats),
    ("count", toJson input.constants.size), ("replayed", toJson (roots input).size),
    ("replay_commands", toJson (replayCommands input))]
  if !detail then return Json.mkObj times
  let graph ← closure checked (roots input)
  let mut rows := #[]
  for ci in input.data.constants do
    let value := ci.value? true
    let mut deps : NameSet := {}
    for n in ci.getUsedConstantsAsSet do
      if input.constants.contains n then deps := deps.insert n
    let nodes ← match value with
      | some v => v.numObjs
      | none => pure 0
    rows := rows.push (Json.mkObj [
      ("name", toJson ci.name.toString), ("kind", toJson (kind ci)),
      ("kernel_replayed", toJson (!compilerOnly input ci)),
      ("private", toJson (isPrivateName ci.name)), ("internal", toJson ci.name.isInternal),
      ("universes", toJson (ci.levelParams.map toString)),
      ("type_hash", toJson (toString (hash ci.type))),
      ("value_hash", toJson (value.map (fun e => toString (hash e)))),
      ("type_nodes", toJson (← ci.type.numObjs)), ("value_nodes", toJson nodes),
      ("local_dependencies", namesJson deps),
      ("axioms", namesJson (graph.axioms.getD ci.name {})),
      ("extensionality", toJson (extensionality? checked ci)),
      ("lifting", toJson (liftHint? checked input ci)),
      ("diagnostic", ← diagnose checked ci definitions)])
  return Json.mkObj (times ++ [("declarations", .arr rows), ("closure_count", toJson graph.size),
    ("imports", toJson (input.header.imports.map fun i => i.module.toString)),
    ("lean", toJson Lean.versionString), ("lean_commit", toJson Lean.githash)])

end ProofSpeed
