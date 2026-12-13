# MD4LP MCP connections

Use the user's existing named MCP registrations for `MD4LP dev`, `MD4LP stage`, and `MD4LP prod`. Keep these as separate connections so each has its own endpoint and authorization. Never put a production hostname in this skill or silently send a development task to production.

## Connect an existing MCP registration

When asked to connect, find the exact named registration in the active runtime and check its configured endpoint. Initiate its normal OAuth/PKCE authorization. The runtime opens the MD4LP browser page; the user signs in and accepts the requested delegation there. Then call `md4lp_auth_status` and check `actor` and the target entry in `authorizedProjects` against the requested work. The endpoint identifies the environment; the tool reports the session and effective roles. Do not make the user copy a token into chat or configuration by hand.

Use native OAuth for an HTTP MCP registration when that runtime supports it. Do not replace a configured HTTP connection with the local CLI bridge unless the user or runtime requires stdio.

## CLI stdio bridge

The CLI bridge stores one credential file at `$XDG_CONFIG_HOME/md4lp/agent-auth.json` (default: `~/.config/md4lp/agent-auth.json`). Give each environment a distinct `XDG_CONFIG_HOME`; otherwise logging in to one environment overwrites the saved identity for another. Keep the selected registration's server and app URLs in that process environment as `MD4LP_SERVER_URL` and `MD4LP_APP_URL`; the CLI consumes these generic names.

From a source checkout, start authorization for the selected environment using its existing endpoint settings:

```sh
MD4LP_SERVER_URL="<server URL from the selected MD4LP stage registration>" \
MD4LP_APP_URL="<app URL from the selected MD4LP stage registration>" \
XDG_CONFIG_HOME="$HOME/.config/md4lp-stage" \
corepack pnpm exec tsx packages/server/bin/md4lp.mjs auth login --name "MD4LP stage"
```

The command opens a browser and completes the PKCE flow after the user consents. Use environment-specific endpoint values for dev or prod and separate directories such as `md4lp-dev` and `md4lp-prod`. Never write tokens or endpoint secrets into the skill, project files, shell history, or chat.

Configure the runtime's stdio MCP process with the same environment-specific `XDG_CONFIG_HOME`, `MD4LP_SERVER_URL`, and `MD4LP_APP_URL`, and launch:

```sh
corepack pnpm exec tsx packages/server/bin/md4lp.mjs mcp --stdio
```

Keep each runtime registration's process environment paired with the matching login profile. After it starts, verify using `md4lp_auth_status`. If the session expires or the project loses authorization, reopen authorization on that same registration and check the new scope before continuing. If the selected endpoint or its runtime registration cannot be found, ask only for that missing environment configuration; never ask for the resulting token.
