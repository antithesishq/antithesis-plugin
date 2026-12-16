---
name: antithesis-quickstart
description: Take a user from nothing to testing their system with Antithesis. Finds or signs up for a tenant, installs snouty and the Antithesis plugin, then puts a system under test. Use when the user asks to get started with Antithesis.
---

# Antithesis quickstart

Do each step yourself where you can. When a step needs the user, ask them, and wait until they have done it.

- **Find the tenant.** Use `ANTITHESIS_TENANT` if it's set. Otherwise ask the user for their tenant, the `<tenant>` in `<tenant>.antithesis.com`. If they have none, send them to <https://antithesis.com/product/signup/teams/> to sign up, or go on without one: a workload can be built and validated locally, and launched once they have a tenant.
- **Install snouty.** On a platform with its own setup page under `Install` in <https://github.com/antithesishq/antithesis-plugin#install>, such as Replit, install snouty as that page says: Replit's preinstalled `snouty` talks to the wrong backend. Otherwise, if `snouty --version` fails, install it with `Install snouty` in <https://github.com/antithesishq/snouty#install-snouty>. Check that Docker or Podman with Compose, and `jq`, are installed too.
- **Sign in.** Skip this step without a tenant. If `ANTITHESIS_TENANT` and `ANTITHESIS_API_KEY` are set, run `snouty login --tenant "$ANTITHESIS_TENANT"`. Otherwise ask the user to run `snouty login` in their own terminal: it reads the credential only at an interactive terminal. Then run `snouty doctor`.
- **Install the plugin.** Run the commands for your harness from `Install` in <https://github.com/antithesishq/antithesis-plugin#install>. If the `antithesis` skill doesn't load in this session, ask the user to restart the agent, and to prompt it with the next step.
- **Put a system under test.** Invoke the `antithesis` skill, as `/antithesis` or `$antithesis`, with: `Write a workload for this system, validate it locally, then launch a short smoke test.` Ask the user which system to test if the working directory doesn't hold one, and how many compute hours the runs may spend.
