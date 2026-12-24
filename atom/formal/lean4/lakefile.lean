import Lake
open Lake DSL

package godAtomB3 where
  moreLeanArgs := #["-DwarningAsError=true"]

@[default_target]
lean_lib GodAtomB3
