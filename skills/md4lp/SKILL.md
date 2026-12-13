---
name: md4lp
description: Create, edit, connect, and review small, interlinked documentation in MD4LP projects through authorized MCP tools. Use for documentation work in MD4LP, not project or infrastructure administration.
---

# Work in MD4LP

Use MD4LP's authorized MCP tools for project content. Treat the project's Markdown documents as a connected knowledge space for people and agents.

## Connect and establish scope

- When asked to connect to MD4LP, use the requested named environment (`MD4LP dev`, `MD4LP stage`, or `MD4LP prod`). For an unqualified connection request, use the environment already selected by the task; otherwise default to the existing production registration. Never guess or expose a server URL from another environment.
- If that MCP is not connected, start its configured authorization flow instead of merely telling the user how: use the runtime's registered endpoint or its environment-specific CLI settings, run browser authorization, and let the user approve in the browser. Do not ask for or display tokens. Read [references/connections.md](references/connections.md) for the isolated CLI bridge flow.
- Verify the environment against the selected client registration, then call `md4lp_auth_status` to check the actor and effective project roles. Resolve the intended project to an ID from `authorizedProjects` and pass that ID on each project call. If the project is absent or ambiguous, stop before writing. Use only authorized scopes; never substitute browser cookies, local repository writes, or direct REST calls when MCP is unavailable.
- Read the project's existing files and relevant neighbors before editing. Follow the requested language and preserve established names and links.
- Project settings, membership, visibility, credentials, and infrastructure are outside this skill's content workflow.

## Authoring and review

- For discovery, linked-note authoring, or splitting a guide, read [references/linked-notes.md](references/linked-notes.md). Use one coherent purpose per note, meaningful links, and source citations for answers.
- To comment, suggest a replacement, answer a thread, or act on feedback, read [references/review.md](references/review.md). Use only actions allowed by the active document and delegation. A reply or decision is recorded immediately. Applying a suggestion publishes the reviewed change.
- Use `md4lp_save_document_draft` for private work and `md4lp_publish_document` when publication is authorized. `md4lp_write_file` requests a single-file publication, including reviewed delivery for a connected remote. `md4lp_batch_edit` is an atomic local-project operation. For connected edits, work per document and check publication status before continuing.
- For public-facing documentation, describe shipped user-visible behavior and label planned behavior. Keep internal implementation, credentials, topology, and operational procedures private.

## Images and other assets

- Use `md4lp_upload_image` when available. Upload only an image the user has provided, requested, or authorized for this content. Target the existing published document or the caller's saved draft as required by the tool; add the returned Markdown reference to that document.
- Keep image size and format within the tool's published limits. Do not expose private or restricted assets through a public document.
- If image upload is unavailable in the connected MCP server, report that limitation instead of trying an undocumented endpoint or writing directly to storage.

## Finish

Report changed paths, draft/publication status, commit or revision identifiers returned by MCP, and links for human follow-up. For an uncertain write result, read the project state before retrying to avoid duplicate or destructive changes.
