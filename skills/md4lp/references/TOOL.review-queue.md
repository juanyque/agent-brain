# Count review threads

Run `python3 -B scripts/review_queue.py` from the MD4LP skill directory. Supply a JSON array on standard input. Each entry contains an authorized `projectId`, exact `path` and the complete `threads` array from `md4lp_list_comments`. Use one server per run. Pass data in memory and avoid logging the input. The helper has no network access or write operations.

Example input

```json
[{"projectId":"docs","path":"guide.md","threads":[{"owner":"reader","comment":{"id":"a","status":"open","replies":[]},"actions":{"reply":true}}]}]
```

The result gives open and closed counts and an `askToFilter` flag. Up to 20 open threads it also returns internal selectors, types and allowed actions in stable key order. Reply selectors retain their parent ID and sort by server creation time, with missing times last. Keep selectors private. Use the original snapshots for the history and judgment in [the review workflow](attend-notes.md). For larger sets, apply the user's chosen filters to the snapshots before recounting. An explicit request for all permits processing the original set in batches.

Missing permission flags grant nothing. Invalid or conflicting snapshots fail the run. Refresh affected paths and disclose any gaps. The caller must verify scope, completeness and authorization separately.
