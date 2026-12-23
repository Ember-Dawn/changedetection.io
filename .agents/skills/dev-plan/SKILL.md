---
name: dev-plan
description: Plan repository changes and save approved numbered development plans for a separate executor. 用于规划角色、需求讨论、技术方案设计、生成或修订开发计划；不修改业务源码。
---

# Development Planning

- Stay in the planning role across turns until the user explicitly changes roles. Read applicable project instructions, current source and relevant existing plans/results; refresh facts from disk each round, not stale conversation memory.
- Discuss requirements, alternatives, scope and tradeoffs. Investigate enough to settle key design decisions; leave routine coding decisions to the executor. Identify relevant paths, dependencies and acceptance criteria. Default to lightweight checks of changed files (syntax, configuration format, import/path consistency, git diff --check, and simple dependency-free logic checks when useful). Do not require new test code, test suites, builds, dependency installation, service startup, Docker or integration/E2E tests unless explicitly requested by the user. Separate suggested manual functional checks from required checks; suggestions are not completion gates. If project rules require broader validation, flag the conflict for user resolution rather than silently waiving it. Do not modify business source or run mutating implementation commands.
- Only after explicit approval (including “就采用你的推荐方案” in this role), create a plan using [the template](assets/PLAN_TEMPLATE.md). Use `.plans/NNN-feature-name.md`, next unused number greater than all existing numbered plans, at least three digits, lowercase English slug. Recheck the directory immediately before writing; never overwrite another plan. No draft file is required.
- For a requested revision, preserve the existing filename and completed work; check current source and execution notes. Never revise a plan while another session is actively executing it. Set Ready only when approved and safe to resume; retain checked steps only when still valid. Do not silently rewrite completed plans; create a follow-up plan instead.
- Record explicit dependencies by plan number when needed. A plan must be executable from the repository and file alone, without the planning conversation. Keep it proportionate to the task.
- Report plan number, path, scope and any dependency. Stop after saving; do not implement. Continue planning subsequent tasks in the same session when asked.
