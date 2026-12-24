import Std

/- Round 54. Pure local value semantics of classify(old, view, 0, 0, 3).
   Missing pins are none, not a physical word. No board or scheduler here. -/
namespace GodAtomB3

abbrev Word := Fin 4096
abbrev Idx := Fin 8
abbrev Pin := Option Word

def E : Word := 0xAAA
def M : Word := 0xABA
def code (j : Idx) : Word :=
  ([0, 0x3D2, 0xC33, 0xFE1, 0xCDC, 0xF0E, 0x0EF, 0x33D] : List Word).getD j.val 0
def transform (gate : Bool) (j : Idx) : Idx :=
  if gate then ([6,6,7,5,2,2,3,1] : List Idx).getD j.val 0 else j
def ids : List Idx := List.finRange 8
def bits : Nat → Nat → Nat
  | 0, _ => 0
  | k+1, x => x % 2 + bits k (x / 2)
def dist (x y : Word) : Nat := bits 12 (x.val ^^^ y.val)
def ball (j : Idx) (w : Word) : Bool := decide (dist w (code j) ≤ 2)
def words : List Word := List.finRange 4096

set_option maxRecDepth 65536
set_option maxHeartbeats 4000000

theorem alphabet : E ≠ M ∧ (∀ i : Idx, code i ≠ E ∧ code i ≠ M) ∧
    (∀ i j : Idx, i ≠ j → code i ≠ code j ∧ dist (code i) (code j) ≥ 5) := by
  native_decide

theorem reserved : ∀ i : Idx, ball i E = false ∧ ball i M = false := by
  native_decide

theorem uniqueBall : ∀ w : Word, ∀ i j : Idx,
    ball i w = true → ball j w = true → i = j := by
  native_decide

theorem sizes : (∀ i : Idx, (words.filter (ball i)).length = 79) ∧
    (words.filter fun w => ids.any fun i => ball i w).length = 632 := by
  native_decide

structure Row where
  a : Pin
  b : Pin
  c : Pin
  d : Pin
  e : Pin
  f : Pin
  g : Pin
structure View where
  p : Row
  u : Row
  left : Pin
  right : Pin
  gate : Bool

def rev (r : Row) : Row := ⟨r.g,r.f,r.e,r.d,r.c,r.b,r.a⟩
def mirror (v : View) : View := ⟨rev v.p,rev v.u,v.right,v.left,v.gate⟩
theorem rev_rev (r : Row) : rev (rev r) = r := rfl
theorem mirror_mirror (v : View) : mirror (mirror v) = v := rfl

def cnt (r : Row) (test : Pin → Bool) : Nat :=
  let n := fun x => if test x then 1 else 0
  (n r.a + n r.g) + (n r.b + n r.f) + (n r.c + n r.e) + n r.d

theorem cnt_rev (r : Row) (f : Pin → Bool) : cnt (rev r) f = cnt r f := by
  simp only [cnt, rev, Nat.add_comm]

def exactPin (x : Pin) : Bool := ids.any fun j => x == some (code j)
def near (d : Nat) (j : Idx) : Pin → Bool
  | none => false
  | some w => decide (dist w (code j) ≤ d)
def live (x : Pin) : Bool := x.isSome && x != some E && x != some M
def mixed (r : Row) : Bool :=
  decide ((ids.filter fun j => cnt r (fun x => x == some (code j)) != 0).length ≥ 2)
def hasM (r : Row) : Bool := cnt r (fun x => x == some M) != 0
def edgeRight (v : View) : Bool :=
  v.p.f == some E && v.p.g == some E && v.u.f == some E && v.u.g == some E &&
  v.right != some E && [v.p.a,v.p.b,v.p.c,v.p.d,v.p.e].all exactPin
def edge (v : View) : Bool := edgeRight v || edgeRight (mirror v)
def veto (v : View) : Bool := (hasM v.p && mixed v.u) || (hasM v.u && mixed v.p)
def dissent (j : Idx) (x : Pin) : Bool := x.isSome && x != some (code j)
def adjacent (r : Row) (j : Idx) : Bool :=
  let pair := fun x y => dissent j x && dissent j y
  (pair r.a r.b || pair r.g r.f) || (pair r.b r.c || pair r.f r.e) ||
    (pair r.c r.d || pair r.e r.d)

theorem edge_mirror (v : View) : edge (mirror v) = edge v := by
  unfold edge
  rw [mirror_mirror, Bool.or_comm]
theorem veto_mirror (v : View) : veto (mirror v) = veto v := by
  simp only [veto, mirror, hasM, mixed, cnt_rev]
theorem adj_rev (r : Row) (j : Idx) : adjacent (rev r) j = adjacent r j := by
  simp only [adjacent, rev, Bool.or_comm]

/-- A keep instruction does not generate a word. -/
inductive Action where
  | keep
  | mark
  | emit (j : Idx)
  deriving DecidableEq

def applyAction (old : Word) : Action → Word
  | .keep => old
  | .mark => M
  | .emit j => code j

/-- The first exceptional hard winner is selected in numeric center order.
    The winning soft score must be strictly larger than every other score. -/
def choose (gate : Bool) (n t h : Nat) (hard close total : Idx → Nat)
    (adj : Idx → Bool) : Action :=
  if h == 0 && decide (t ≤ 1) then .mark else
  let special := ids.find? fun j =>
    hard j != 0 && decide (t ≤ hard j + 1) && (h == hard j || n == t)
  match special with
  | some j => .emit (transform gate j)
  | none =>
    if h == t && t != n then .keep
    else if h == n then
      match ids.find? (fun j => decide (2 * hard j > n)) with
      | none => .keep
      | some j => if adj j then .keep else .emit (transform gate j)
    else
      let score := fun j => 2 * total j + close j + hard j
      let winner := ids.find? fun i =>
        ids.all fun j => i == j || decide (score i > score j)
      match winner with
      | none => .keep
      | some j =>
        if decide (total j ≥ 2) && (t == n || close j != 0)
        then .emit (transform gate j) else .keep

def action (v : View) : Action :=
  if edge v then .mark else if veto v then .keep else
    choose v.gate (cnt v.p Option.isSome) (cnt v.p live) (cnt v.p exactPin)
      (fun j => cnt v.p (near 0 j)) (fun j => cnt v.p (near 1 j))
      (fun j => cnt v.p (near 2 j)) (adjacent v.p)

def vote (old : Word) (v : View) : Word := applyAction old (action v)

theorem reflected (v : View) : action (mirror v) = action v := by
  unfold action
  rw [edge_mirror, veto_mirror]
  have ha : adjacent (rev v.p) = adjacent v.p := funext (adj_rev v.p)
  simp only [mirror, cnt_rev, ha]

theorem reflection (x : Word) (v : View) : vote x (mirror v) = vote x v := by
  simp only [vote, reflected]

theorem locality {World : Type} (observe : World → View) (self : World → Word)
    (x y : World) (h : observe x = observe y) (g : self x = self y) :
    vote (self x) (observe x) = vote (self y) (observe y) := by rw [g,h]

theorem idempotent (x : Word) (v : View) : vote (vote x v) v = vote x v := by
  unfold vote
  cases action v <;> rfl

theorem newWords (x : Word) (v : View) :
    vote x v = x ∨ vote x v = M ∨ ∃ i : Idx, vote x v = code i := by
  unfold vote
  cases action v with
  | keep => exact Or.inl rfl
  | mark => exact Or.inr (Or.inl rfl)
  | emit j => exact Or.inr (Or.inr ⟨j,rfl⟩)

theorem hole_iff (x : Word) (v : View) :
    vote x v = E ↔ action v = .keep ∧ x = E := by
  unfold vote
  cases action v with
  | keep => simp [applyAction]
  | mark => simp [applyAction, Ne.symm alphabet.1]
  | emit j => simp [applyAction, (alphabet.2.1 j).1]

theorem noNewE (x : Word) (v : View) (h : vote x v ≠ x) : vote x v ≠ E := by
  intro he
  exact h (he.trans ((hole_iff x v).mp he).2.symm)

theorem complete (x : Word) (v : View) :
    ∃ y : Word, y.val < 4096 ∧ vote x v = y ∧ ∀ z, vote x v = z → z = y :=
  ⟨vote x v, (vote x v).isLt, rfl, fun _ hz => hz.symm⟩

def counter : View :=
  let z := some (code 0)
  ⟨⟨some M,z,z,z,z,z,z⟩,⟨some (code 1),z,z,z,z,z,z⟩,z,z,false⟩

theorem keptHole : vote E counter = E := by native_decide

/- The C shortcut requires an exact middle and, independently at each of
   the other six positions, that center or NONE. This includes every
   clipped boundary. U and H stay arbitrary. -/
def uniform (j : Idx) (mask : Fin 64) : Row :=
  let atBit := fun i => if mask.val.testBit i then some (code j) else none
  ⟨atBit 0,atBit 1,atBit 2,some (code j),atBit 3,atBit 4,atBit 5⟩

theorem uniformData : ∀ j : Idx, ∀ mask : Fin 64,
    let r := uniform j mask
    (r.f == some E) = false ∧ (r.b == some E) = false ∧
    hasM r = false ∧ mixed r = false ∧
    ∀ g : Bool, choose g (cnt r Option.isSome) (cnt r live) (cnt r exactPin)
      (fun i => cnt r (near 0 i)) (fun i => cnt r (near 1 i))
      (fun i => cnt r (near 2 i)) (adjacent r) = .emit (transform g j) := by
  native_decide

theorem fast_value (v : View) (j : Idx) (mask : Fin 64)
    (h : v.p = uniform j mask) (x : Word) :
    vote x v = code (transform v.gate j) := by
  obtain ⟨hf,hb,hm,hx,hc⟩ := uniformData j mask
  have he : edge v = false := by
    simp only [edge, edgeRight, mirror, rev, h, hf, hb, Bool.false_and, Bool.false_or]
  have hv : veto v = false := by
    simp only [veto,h,hm,hx,Bool.false_and,Bool.and_false,Bool.false_or]
  unfold vote action
  rw [he,hv,h]
  simp only [Bool.false_eq_true, if_false, hc, applyAction]
end GodAtomB3
