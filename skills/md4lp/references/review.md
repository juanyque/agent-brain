# Review documents through MCP

Match the connection to the server specified for this task and check the scope with `md4lp_auth_status`. Discover the tools exposed by the connected server. Report unavailable actions and use the supported tools for the remaining work.

For requests covering multiple notes, start with [the review workflow](attend-notes.md) before individual operations.

## As a reviewer

1. Read the published document with `md4lp_read_file` and `includePublishedRevision: true`. For `md4lp_add_comment`, pass `projectId`, `path`, the exact raw Markdown `quote`, its UTF-16 `start` and exclusive `end`, and the returned `publishedOid` as `expectedPublishedOid`. Re-read and select again if the published text changed. For a discussion supply `body`. For a suggestion also supply `suggestion` as the exact replacement. An empty replacement proposes deletion.
2. Use `md4lp_list_comments` to identify the thread, its `owner`, current outcome, replies, and allowed actions. For `md4lp_reply_comment`, pass `projectId`, `path`, `threadId`, `parentId` (the thread ID or a nested reply ID), `owner`, `body`, and a fresh UUID as `operationId`. For uncertain delivery reuse the same operation ID, selectors, and body. A reply can be added to a closed thread and preserves its outcome.
3. With current comment permission, authors can resolve their ordinary discussions or withdraw their own open suggestions using `md4lp_resolve_comment_thread` or `md4lp_withdraw_suggestion`. Use the thread root ID as `commentId`.

## As an editor

- Start with `md4lp_list_comments` and check the allowed actions for each thread. Use `md4lp_resolve_comment_thread` for a completed discussion, `md4lp_dismiss_comment_thread` for a deliberate decision to decline a discussion, and `md4lp_reject_suggestion` for an open suggestion. Pass `projectId`, `path`, `owner`, and `commentId`. Read the current outcome before retrying a decision. A reply explaining the decision is optional and is its own action. These actions preserve the published document.
- To apply, call `md4lp_review_suggestion_application` with those selectors. Inspect the exact before and after text and the expected published head. For a connected repository check the expected remote OID when doing release acceptance. If the selection is stale or ambiguous, obtain a fresh review after correcting the selection.
- When application is authorized, call `md4lp_apply_suggestion` with the exact selectors and the returned review `id` as `reviewId`. Existing private drafts are preserved. For an uncertain connected publication, call `md4lp_get_reviewed_publication_status` with `projectId` and `id`, then recover with the same review ID if needed. Confirm the final state and verify that the thread records `applied`. If publication is synchronized and closure is still pending or preserved, report the thread outcome separately.

## Check the result

Report the document link, thread ID and outcome. Include the thread permalink when the selected surface supplies a supported link. For publication include the confirmed commit and whether a private draft remains. A connected acceptance test can independently compare the provider branch before and after confirmation, verify the precise file diff and unchanged head on replay, and check that the retained draft still has its original OID.

For compatibility some servers also expose `md4lp_resolve_comment`. Prefer the explicit thread, rejection or withdrawal action to preserve the intended outcome.
