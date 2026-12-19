let step i =
  match i mod 3 with
  | 0 -> [%antithesis.reachable "ocaml branch 0"]
  | 1 -> [%antithesis.reachable "ocaml branch 1"]
  | _ -> [%antithesis.reachable "ocaml branch 2"]

(* Takes one branch per step, in turn, every 50 ms: forever, or for $ITERATIONS steps. *)
let main () =
  [%antithesis.reachable "ocaml started"];
  let n = Option.value ~default:0 (Option.bind (Sys.getenv_opt "ITERATIONS") int_of_string_opt) in
  let i = ref 0 in
  while n = 0 || !i < n do
    step !i;
    Unix.sleepf 0.05;
    incr i
  done

let () = main ()
