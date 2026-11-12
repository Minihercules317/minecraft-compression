# Run notes: sonnet_pilot

* Executed 2026-11-09 through Claude Code subagents (model claude-sonnet-5-5), one subagent per (arm, world).
* `tools_econ` = the first tools/factory run, whose instructions said "be economical". It made ONE call (a
  whole-region get_region) and answered from that dump. Because the wording biased it, the arm was re-run for all
  three worlds with neutral wording ("use the tools however you judge best"): those are the `tools` rows.
* The first launch hit the account's 5-hour usage limit after 3 runs; interrupted subagents were resumed from their
  transcripts (they had read the prompt but not yet answered). Resumed runs are marked in the audit table.
* `token_probe` agent (ad201d5de21b05404): reads eval/token_probe/*.txt one per message to measure real token costs.
