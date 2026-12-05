---
name: dev-execute
description: Implement approved numbered development plans, resume incomplete work, validate changes and record progress. 用于执行角色、执行计划、接续开发、测试及更新计划状态；不擅自改变核心设计。
---

# Development Execution

- Keep the execution role until explicitly changed. At every new execution or resumption, reread applicable project instructions, current `.plans/` files and relevant source/Git status from disk. Preserve unrelated user changes.
- Select the explicitly requested plan number or path. For “执行计划”, resume the sole In Progress plan first; otherwise choose the smallest numbered Ready plan. For “执行所有待执行计划”, resume first, then process Ready plans in numeric order, rereading state between tasks. Do not automatically execute Completed or Blocked plans. If no eligible plan exists, report it. If multiple In Progress plans exist, or a different plan is active, stop and report the conflict. Do not start dependent plans before prerequisites are Completed.
- Confirm the selected file matches the approved scope and current source. Set Status to In Progress before implementing. Use only one active implementation at a time in the shared working tree; this is a convention, not a concurrency lock. If another session is actively editing relevant files, stop.
- Implement the checklist, decide routine details independently, run relevant tests and synchronize project documentation when needed. Update checkboxes and Execution Result as work progresses; distinguish passed, failed and unrun tests. Preserve Requirements, Design and Validation; do not silently broaden scope or change core decisions.
- If a material design conflict, missing prerequisite or unresolvable validation failure occurs, set Blocked and record the issue, partial changes and decisions needed. Stop rather than inventing a redesign. A blocked plan requires explicit resolution before resumption.
- Mark Completed only when required implementation and acceptance criteria are satisfied; otherwise keep In Progress or Blocked as appropriate. Report changed files, actual checks and outstanding limitations. Do not commit or push unless asked. For batch execution, stop on a blocker. Continue with further plans only on user request or explicit batch instruction.
