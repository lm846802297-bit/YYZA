---
name: windows-recycle-delete
description: "Use for explicitly scoped, reversible Windows deletions to the Recycle Bin. Confirm source paths and verify the matching restorable records."
version: "1.0.0"
tags: [Windows, recycle-bin, safe-delete, ctypes, SHFileOperationW, file-management]
agent_created: true
disable-model-invocation: true
---

# Windows Recycle Delete

1. Identify the authorized files or directories by exact path. Resolve and compare them with the intended Windows workspace or explicitly named directory. Check junction targets, active handles and shared-session ownership before moving anything.
2. Use the supported Windows Recycle Bin route for each eligible item. Open [script usage](references/script-usage.md) when using the bundled scripts. A policy or chat-protection rejection requires settling the blocking condition before moving the item.
3. Verify the exact source path and its matching restorable record in the Recycle Bin. Check both source disappearance and the Recycle Bin record. Source-not-found, a successful process exit and a basename-only match establish different things.
4. Stop the batch when an item cannot be verified and record what happened. Handle irreversible deletion or emptying the entire Recycle Bin only when explicitly requested and confirmed for that scope.

For host constraints and task-directory discovery, see [environment notes](references/environment.md).
