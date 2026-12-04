# SKILLS.md

## Add an MCP tool to the Hub
1. Add it to `TOOLS` in `src/governor/core/manifest.py` with the data classes it returns and whether it writes.
2. If it returns a new class, add the class and its rank to `config/governance.yml`, and say which purposes may use it.
3. Add a gateway test for an allowed and a denied call. Tiers of existing apps may change; check `gov dev`.

## Add an internal purpose
1. Add it under `purposes` in `config/governance.yml`, with its data classes and the TCF purposes it needs for end-user data.
2. Teams declare it in their manifests through a release; the gateway denies it until then.

## Onboard a department app
1. Write its manifest: purposes, tools, model and region, owner, eval suite.
2. Release it through the registry; fix whatever `problems()` reports, then ship its golden set.

## Change a control
1. Edit `controls` in `config/governance.yml`, run `gov dev`, and compare exposure-days and friction before and after.
2. Do not rerun held-out; a new held-out set needs new seeds and a new lock.
