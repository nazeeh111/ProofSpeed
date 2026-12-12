/- A quotient of indexed objects. Its public operation is deliberately
   expensive to reduce, even though the representative law is immediate. -/
namespace Catalog

structure Box (ι : Type) where
  payload : Nat

def relation : Setoid (Sigma Box) := ⟨Eq, Eq.refl, Eq.symm, Eq.trans⟩
def Tag := Quotient relation
def Box.tag (x : Box ι) : Tag := Quotient.mk relation ⟨ι, x⟩
def Box.shift (x : Box ι) : Box ι := x
theorem Box.shift_id (x : Box ι) : x.shift = x := rfl

def keep (x : Tag) : Nat → Tag
  | 0 => x
  | n+1 => keep x n

set_option maxRecDepth 16000
set_option maxHeartbeats 5000000
def Tag.shift (x : Tag) : Tag := keep x 4096
theorem Tag.shift_tag (x : Box ι) : Tag.shift x.tag = x.shift.tag := rfl
theorem Tag.shift_id (c : Tag) : Tag.shift c = c := by
  obtain ⟨x⟩ := c
  rfl

end Catalog
