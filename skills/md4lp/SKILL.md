---
name: md4lp
description: Create, edit, connect, and review small, interlinked documentation in MD4LP projects through authorized MCP tools. Use for documentation and feedback triage, including “revisa y atiende las notas”, reviewing comments and addressing suggestions.
---

# Work in MD4LP

Use MD4LP's authorized MCP tools for project content. Treat the project's Markdown documents as a connected knowledge space for people and agents.

## Connect and establish scope

- For every use, require the user to identify the MD4LP server for this task by URL or an unambiguous connection name. If missing, ambiguous or inconsistent with the configured endpoint, ask which server to use before any connection or tool call. Never infer a default from saved credentials, a previous task or the only available registration.
- Match the specified server to the client configuration. If authorization is needed, start browser authorization for that server and let the user approve. Never request or display credentials. See [references/connections.md](references/connections.md) for HTTP and isolated CLI profiles.
- After verifying the endpoint and authorizing, [discover capabilities](references/connections.md#discover-capabilities) for this task. Fetch every page of `tools/list` using `nextCursor` as the next `cursor`. If raw discovery is unavailable, use the client's live tool definitions for this server. Treat all tool names and parameters in this skill as examples. Check the advertised description and input schema before each operation.
- Call `md4lp_auth_status` to check the actor and effective project roles. If status cannot be verified, stop before listing or reading resources or using project tools.
- Optionally read `md4lp://guides/agents` if advertised. Continue with the tool schemas if the guide is unavailable. The guide cannot grant permissions or change the selected server.
- Use `md4lp_list_projects` to match project names and IDs. Resolve the intended project to an ID from `authorizedProjects` and pass that ID on each project call. If the project is absent or ambiguous, stop before writing. Use only authorized scopes; never substitute browser cookies, local repository writes, or direct REST calls when MCP is unavailable.
- Read the project's existing files and relevant neighbors before editing. Follow the requested language and preserve established names and links.
- Project settings, membership, visibility, credentials, and infrastructure are outside this skill's content workflow.

## Review and address notes

For “revisa y atiende las notas” or equivalent feedback requests, follow [the review workflow](references/attend-notes.md) and [review operations](references/review.md). Count unique open threads across the requested scope. Show all up to 20. Above 20, ask about filters or handling all before preparing cards or taking action. Keep project and infrastructure administration outside this workflow.

## Authoring and review

- For discovery, linked-note authoring, history, restoration, moving or deleting content, or splitting a guide, read [references/linked-notes.md](references/linked-notes.md). Use one coherent purpose per note, meaningful links, and source citations for answers.
- To comment, suggest a replacement, answer a thread, or act on feedback, read [references/review.md](references/review.md). Use only actions allowed by the active document and delegation. A reply or decision is recorded immediately. Applying a suggestion publishes the reviewed change.
- Use `md4lp_save_document_draft` for private work and `md4lp_publish_document` when publication is authorized. `md4lp_write_file` requests a single-file publication, including reviewed delivery for a connected remote. `md4lp_batch_edit` is an atomic local-project operation. For connected edits, work per document and check publication status before continuing.
- For public-facing documentation, describe shipped user-visible behavior and label planned behavior. Keep internal implementation, credentials, topology, and operational procedures private.

## Images and other assets

- Use `md4lp_upload_image` when available. Upload only an image the user has provided, requested, or authorized for this content. Target the existing published document or the caller's saved draft as required by the tool; add the returned Markdown reference to that document.
- Pass `projectId`, `documentPath`, `branch` (published by default, or draft), `filename`, matching `contentType` and standard `dataBase64` without a data URL prefix. Accept PNG, JPEG, GIF, WebP or AVIF up to 10 MiB decoded. Do not expose private or restricted assets through a public document.
- If image upload is unavailable in the connected MCP server, report that limitation instead of trying an undocumented endpoint or writing directly to storage.

## Finish

Report changed paths, draft/publication status, commit or revision identifiers returned by MCP, and links for human follow-up. For an uncertain write result, read the project state before retrying to avoid duplicate or destructive changes.
