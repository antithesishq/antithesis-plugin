# Verify a fix

Input: a bug, and the commits or PR that fix it. The bug may come from an Antithesis run or from anywhere else, such as production, an issue or a user's report. Output: whether the fix resolves the bug, shown with Antithesis.

A passing run proves nothing unless the same workload, on the unfixed version, fails, and on the fixed version reaches the bug's trigger.

- **Pin down the failure.** From the bug's evidence, write down its trigger, such as an operation under a fault, and its symptom. For an Antithesis bug, rebuild them as "Characterize the failure" in `references/issues/report.md` says.
- **Make the workload see it.** Use the property that failed. Without one, add a guarantee assertion that fails on the symptom, with `references/properties/MODULE.md`. Make sure the workload drives the trigger, with `references/workload/MODULE.md`, and add an `assert_reachable` or `assert_sometimes` on the trigger ("Exploration assertions" in `references/properties/assertions.md`). Remove any workload change that avoids the trigger, such as one marked with a link to the bug's report.
- **Fail before the fix.** Run the workload against the version just before the fix. If an earlier run of the workload as changed in "Make the workload see it", on this version, already failed the property, reuse it. Otherwise launch one with `references/launch/MODULE.md`:
  - If Antithesis found the bug before, give the run at least the compute of the run that found it.
  - Otherwise, or if the bug was rare even there, don't try to work out the compute it needs. Launch a long run with at most a third of the remaining budget, so the run after the fix fits in what is left, and cancel it once the property fails.

  Watch each run with `snouty runs stream` and `snouty runs wait`, in batches as `references/triage/monitor.md` does, but only for the property and the trigger: don't triage or report the property's failure, which is the bug being verified.

  Note the compute the run used before the property failed, from `snouty runs usage`, and how many times the trigger's exploration assertion was hit. If the run ends without failing, the workload doesn't catch the bug: improve it and run again, or report that the fix can't be verified this way.
- **Pass after the fix.** Launch the same workload against the fixed version, with the same launcher and flags, capped at twice the compute the unfixed version needed to fail. Cancel it once it has run past that compute with at least as many hits of the trigger. The fix is verified only when the property passes after at least the compute, and at least as many hits of the trigger, that the unfixed version needed to fail. Short of that, the result is `Inconclusive`, never `Fixed`: launch a longer run rather than conclude. A failure of the same property is evidence the fix is incomplete: triage it with `references/triage/MODULE.md`.
- **Check outside Antithesis.** If the bug has a reproducer, run it against both versions.
- **Report the result.** Give the verdict, `Fixed`, `Not fixed` or `Inconclusive`, where and in the form the request asks, such as a comment on the fix's PR, or otherwise in the session. Include the before and after runs with their compute and the property's and trigger's pass/fail counts from `snouty runs properties`, any reproducer results, and what the runs can't show, such as a trigger the workload reaches only rarely. Sort each claim as "Draft the report" in `references/issues/report.md` describes, and check them as "Get an independent check" in `references/issues/report.md` says.
