# Harness Recipes

The normal public entry point is always `npm i @tomtastisch/agent-governance` followed by
`npx agent-governance init`. This non-normative reference describes four manually verified global
target paths for advanced use. It adds no harness detection, adapters, hooks, or further runtime
behavior. The complete semantics of commands and options are documented in the
[installer CLI reference](installer-cli-reference.md).

## Advanced: Automation

The following advanced/automation recipes use `--scope global`, an explicit absolute
`--installation-root`, an absolute `--target-root` verified before mutation, and a relative Markdown
`--entry-file`. Before `install`, verify the actually active global target path in the respective
harness; the installer does not derive it itself.

## Advanced: Codex

The [Codex documentation on AGENTS.md](https://developers.openai.com/codex/guides/agents-md) names
`${CODEX_HOME:-$HOME/.codex}/AGENTS.md` as the global location, unless a higher-precedence
`AGENTS.override.md` is active. After this check, an example is:

```sh
agent-governance install --scope global \
  --installation-root "$HOME/.agent-governance" \
  --target-root "$HOME/.codex" --entry-file AGENTS.md --non-interactive
```

If `CODEX_HOME` is set, its actually resolved absolute value is used as `--target-root` instead of
`$HOME/.codex`.

## Advanced: Claude Code

The [Claude Code memory documentation](https://code.claude.com/docs/en/memory) describes
`$HOME/.claude/CLAUDE.md` for personal, cross-project instructions. After verifying this active
path:

```sh
agent-governance install --scope global \
  --installation-root "$HOME/.agent-governance" \
  --target-root "$HOME/.claude" --entry-file CLAUDE.md --non-interactive
```

## Advanced: OpenCode V2

The [OpenCode V2 instructions documentation](https://opencode.ai/v2/docs/instructions) names
`$XDG_CONFIG_HOME/opencode/AGENTS.md`; without `XDG_CONFIG_HOME` set, this is normally
`$HOME/.config/opencode/AGENTS.md`. After resolving the actually active absolute configuration root,
for example:

```sh
agent-governance install --scope global \
  --installation-root "$HOME/.agent-governance" \
  --target-root "$HOME/.config/opencode" --entry-file AGENTS.md --non-interactive
```

## Advanced: OpenClaw

The [OpenClaw agent workspace documentation](https://docs.openclaw.ai/agent-workspace) uses
`AGENTS.md` in the actually active agent workspace. The default `$HOME/.openclaw/workspace` can
differ due to profiles, state directory, environment, and agent configuration. Only if this default
is provably active is this example appropriate:

```sh
agent-governance install --scope global \
  --installation-root "$HOME/.agent-governance" \
  --target-root "$HOME/.openclaw/workspace" --entry-file AGENTS.md --non-interactive
```

For a different active workspace, use only its verified absolute path.
