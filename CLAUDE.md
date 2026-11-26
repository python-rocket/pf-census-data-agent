# Claude Code instructions

All agent instructions live in `AGENTS.md`, shared with Cursor. Do not add rules here.

@AGENTS.md

Topic rules are in `.cursor/rules/*.mdc`. Claude Code does not load them on its own. Before you edit files in an area, read the matching rule from the table at the top of `AGENTS.md`. The YAML header at the top of each file is Cursor metadata: `globs` lists the files it covers.

`.claude/settings.json` blocks the most destructive commands as a backstop. The rules in `AGENTS.md` still apply to everything it does not list.
