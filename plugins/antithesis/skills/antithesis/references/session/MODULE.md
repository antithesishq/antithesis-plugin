# Session page

A page that shows the user what you and Antithesis are doing, so they never have to ask: what's happening now, what's next, what's waiting on them, the budget and runs, what the runs reached, and what they found.

Keep one for every task that builds a workload or launches or follows runs, and when the user asks with `/antithesis session`, and update as you work on tasks. Tell the user where it is in your first message of the task.

## Files

Keep a summary and a findings page linked from it, in `antithesis/session/` in the project, and add that directory to the project's `.gitignore`. You can keep the pages' state in a file of your own design there, to rewrite the pages from and to recover the task's runs and budget after a compaction or in a new session. If the directory already exists, continue it: keep its runs, findings and history, and add to them.

## Writing for the user

Every explanation to the user, on the page or in chat, follows these rules:

- Explain a concept, finding, or result in one or two sentences of plain words. Explain concepts when the step that needs it starts.
- Say it in the user's system: `Antithesis will crash a node in the middle of a transfer`, not `Antithesis injects faults`.
- Don't list terms or add caveats. Offer more only if the user asks.
- Write compute hours with the wall-clock time they take, for example:`a 24-compute-hour (about 30 minutes) validation run`.
- Link each run or debugging session you name to its page, `https://<tenant>.antithesis.com/run?run_id=<run_id>`.

## Write the pages

Write each page as self-contained HTML that reads well in light and dark mode. At the top of every page the summary links that you write, such as the findings page, the workload explainer and local bug reports, link back to the summary.

The summary shows the present, not a log: on each update, replace what's out of date rather than add to it, and keep it to about a screen. Move older runs and resolved findings to the findings page, and collapse what's settled there, so open work stays on top.

Use the Antithesis brand: put the logo, `assets/logo.svg` in this skill's directory, inline in each page's header, and use these colors.

| Role                  | Light     | Dark      |
| --------------------- | --------- | --------- |
| Background            | `#FCFBF9` | `#16031B` |
| Surface (cards)       | `#FFFFFF` | `#240627` |
| Text                  | `#240627` | `#FCFBF9` |
| Muted text            | `#7A687B` | `#D3CDD4` |
| Lines                 | `#D3CDD4` | `#3F0B40` |
| Accent (Coral)        | `#F18271` | `#FF9F91` |
| Links, active (Sky)   | `#8A7FFE` | `#A79FFF` |
| Passing               | `#1F7A4D` | `#5FD39A` |

The summary puts anything waiting on the user first and most prominent. Then it shows what's happening now and next, the workflow's steps, the concept you last explained, the compute budget, the runs, what the latest run reached, and an overview of the findings with the most severe one in full, linking the findings page and the workload's explainer. Until the explainer exists, it says in a few lines what the workload does and the choices you made building it.

The findings page shows every finding, most severe SUT bug first, each with a one-sentence summary and its report, then the properties by status, with the passing ones collapsed.

If your harness can publish pages, such as to an artifact service, publish both, and publish them again on every update, to the same URLs. Otherwise give the user the summary's local path.
