(* Calls the SDK without ppx_antithesis, whose ppxlib doesn't build on OxCaml's main branch. *)
module A = Antithesis.Assertion

external flush_coverage : unit -> unit = "fixture_flush_coverage"

let messages = [ "oxcaml started"; "oxcaml branch 0"; "oxcaml branch 1"; "oxcaml branch 2" ]

(* Declared at startup, so each is cataloged before it's reached. *)
let assertions =
  List.map
    (fun m ->
      let file, line, _, _ = __POS__ in
      let location = { Lexing.pos_fname = file; pos_lnum = line; pos_bol = 0; pos_cnum = 0 } in
      (m, A.declare ~location ~assert_type:Reachable m))
    messages

let reachable message = A.run (List.assoc message assertions) true

let step i =
  match i mod 3 with
  | 0 -> reachable "oxcaml branch 0"
  | 1 -> reachable "oxcaml branch 1"
  | _ -> reachable "oxcaml branch 2"

(* Takes one branch per step, in turn, every 50 ms: forever, or for $ITERATIONS steps. *)
let main () =
  let n = Option.value ~default:0 (Option.bind (Sys.getenv_opt "ITERATIONS") int_of_string_opt) in
  (* A probe takes the first location in its block, so the reachable needs a block of its own. *)
  if n >= 0 then reachable "oxcaml started";
  let i = ref 0 in
  while n = 0 || !i < n do
    step !i;
    flush_coverage ();
    Unix.sleepf 0.05;
    incr i
  done

let () = main ()
