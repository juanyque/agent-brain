# Author and find linked notes

Use the authorized project tree from `md4lp_list_files` and read relevant notes with `md4lp_read_file`. Follow their links to check existing terminology and ownership of each topic. Record the scope of any duplicate or broken link you report.

Give each note one purpose, a descriptive title, enough context to stand alone, and links named for the relationship they explain. A hub helps readers choose a topic while focused notes hold the actual guidance. Prefer relative Markdown links for portability and follow the project's established wikilink conventions. MD4LP supports navigation through links. Treat transclusion as planned until it is available in the connected product.

## Build a small collection

For a project with an existing `operations.md`, read it and its neighbors. If the project lacks focused notes on restoring and verifying backups, draft `restore-backup.md` and `verify-restored-data.md`. Link them with `[Verify the restored data](verify-restored-data.md)` and `[Restore a backup](restore-backup.md)`. Check each target against the authorized tree or the set of new drafts. If publication is requested, publish the target notes before adding their navigation links to the hub. Report the resulting note links and which are still drafts.

1. Use `md4lp_save_document_draft` with the project ID, path, and complete Markdown for each note. Use the authorized file list to check whether a path is published. A read with `includePublishedRevision: true` can return the published head and empty content for a new path; the head alone does not establish that the note exists.
2. Share a summary of the drafts and where readers will find them. Once authorized to publish, call `md4lp_publish_document` for each note. This call can publish in the same request, including in connected projects. Publish the hub update after its destinations exist, then verify the published paths and links.
3. If a connected publication is uncertain and returns a `publicationId`, recover using `md4lp_publish_document` with that ID and the same project and path. If the response calls for a fresh review, refresh the published text and review the draft against it before trying again.

## Answer from the project

For “How do we know the restore worked?”, read the hub and the verification note. Summarize the checks with a link to the specific source note for each material claim. State when the authorized notes lack an answer. Editors can then update the source without maintaining duplicate explanations.

## Propose a split

Read the original guide, related notes, and relevant incoming links discovered in the authorized scope. Propose a path map that turns the guide into a hub and moves each independent section to a focused note. Reuse an existing canonical note when its purpose fits. Identify links, assets, and permissions that the split must preserve. Present the split for review before applying a broad rewrite. Keep historical paths and exact Markdown bytes where the operation permits.
