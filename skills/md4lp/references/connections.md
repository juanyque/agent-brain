# Connect to an MD4LP server

## Select the server for this task

Require a server URL or a connection name explicitly supplied for this task. Resolve the name against the client's configuration. If absent, ambiguous or mismatched, ask the user before contacting any server. Never pick a server from the last session, a project name or a saved credential. Repeat the check when the requested server changes.

## HTTP client

Prefer the client's registered HTTP MCP connection when available. Verify the complete endpoint against the requested server. Use the configured MCP route (normally `/mcp`). Start the client's OAuth flow with PKCE if needed. Let the user sign in and approve the intended projects in the browser. Never copy credentials into chat or logs.

## CLI bridge for stdio clients

Use a separate profile for each server and account. From a prepared checkout with Node.js 22 or later, the pinned pnpm and workspace dependencies, set the following values from the selected connection. Replace every placeholder before running. The server base URL excludes the MCP route. The app URL identifies the browser application.

```sh
export MD4LP_SERVER_URL="<server base URL>"
export MD4LP_APP_URL="<application base URL>"
export XDG_CONFIG_HOME="$HOME/.config/<unique-profile>"
corepack pnpm exec tsx packages/server/bin/md4lp.mjs auth login --name "<agent label>"
corepack pnpm exec tsx packages/server/bin/md4lp.mjs auth status
```

Login opens the browser and saves a delegation under `$XDG_CONFIG_HOME/md4lp/agent-auth.json`. Use a fresh profile for a new connection. Before reusing a profile, verify its saved server URL locally without printing credentials. If unsure, ask for the correct profile. Status and stdio contact the saved server even when the URL variables change. Check the reported server, roles and expiry. Keep login output private.

Configure the MCP client with the same working directory and exported settings. Launch its bridge with:

```sh
corepack pnpm exec tsx packages/server/bin/md4lp.mjs mcp --stdio
```

Keep stdout reserved for MCP. Discover the connected server's tools with `tools/list` and invoke them with `tools/call`. There are no individual document subcommands.

## Check access and disconnect

For either transport, call `md4lp_auth_status` to verify the actor and effective roles in `authorizedProjects`. Match the project ID before reading or writing. If access expires, authorize again for the same selected server and check scope again.

When asked to disconnect a CLI profile, select its configuration directory and run `corepack pnpm exec tsx packages/server/bin/md4lp.mjs auth logout`. This clears the local credential. Revoke the delegation separately in the application if required.
