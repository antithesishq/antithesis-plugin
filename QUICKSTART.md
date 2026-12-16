---
name: antithesis-quickstart
description: Take a user from nothing to testing their system with Antithesis. Interviews the user for their tenant and the system to test, installs snouty and the Antithesis plugin, then puts the system under test, or builds a workload locally without a tenant. Use when the user asks to get started with Antithesis.
---

# Antithesis quickstart

## Interview

Ask the user these questions, one at a time, and wait for each answer:

- **Tenant.** `Do you have an Antithesis tenant, and what is it?` Get the name from the tenant's domain, the `foobar` in `foobar.antithesis.com`, not the name the tenant's pages show, which can differ. If they have no tenant, offer two paths: sign up at <https://antithesis.com/product/signup/teams/> and come back with the tenant, or go local-only, building and validating a workload on this machine and launching it once they have a tenant.
- **System.** `What do you want to put under test?` Get a repository, a directory, or a description. Suggest the working directory if it holds a project.

## Set up

- **Install snouty.** On a platform with its own setup page under `Install` in <https://github.com/antithesishq/antithesis-plugin#install>, such as Replit, install snouty as that page says: Replit's preinstalled `snouty` talks to the wrong backend. Otherwise, if `snouty --version` fails, install it with `Install snouty` in <https://github.com/antithesishq/snouty#install-snouty>. Check that Docker or Podman with Compose, and `jq`, are installed too.
- **Sign in.** Skip this step when local-only. Ask the user to run `snouty login --tenant <tenant>` in their own terminal: it reads the credential only at an interactive terminal, and stores it securely. Then run `snouty doctor`, and fix what it reports before going on.
- **Install the plugin.** Run the commands for your harness from `Install` in <https://github.com/antithesishq/antithesis-plugin#install>. If the `antithesis` skill doesn't load in this session, ask the user to restart the agent, and to prompt it with the next step.

## Put the system under test

Invoke the `antithesis` skill, as `/antithesis` or `$antithesis`, with the prompt that matches the user's path, naming the system from "System":

- **With a tenant:** `Write a workload for <system>, validate it locally, then launch it on Antithesis. Spend up to 300 compute hours.`
- **Local-only:** `Write a workload for <system> and validate it locally. There is no tenant yet: don't launch runs.`
