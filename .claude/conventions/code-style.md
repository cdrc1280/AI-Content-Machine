# Code style

## Python
- Routers are thin: parse, call one action or query, return a Pydantic model. No SQL in routers.
- Writes go in `actions.py`, reads in `queries.py`, rules next to the module that owns them.
- A read followed by a write that depends on it runs inside `transaction()`.
- Blocked rule: raise `RuleViolation` (409). Missing record: `NotFound` (404). Outside service or tool failed: `StepFailed`, with a message the owner can act on.
- Don't catch `Exception` except at the worker's top level, with a reason in the comment. Never an empty `except`.
- Use the enums (`VideoStatus`, `PublicationStatus`, `Target`, `Secret`), never their string values.
- SQL values are always `?` parameters.
- External programs go through `shared/process.run`, so cancel works. Never `shell=True`.
- Read environment variables only in `shared/config.py`.
- Full type hints; `mypy --strict` passes. No `print`.

## React / TypeScript
- Types come from `Schemas` in `shared/api/client.ts`. Never write an API type by hand, never use `any`.
- All server calls live in the feature's `api.ts` as TanStack Query hooks. No `fetch` in components.
- Don't copy server rules into TypeScript. If a value is missing, add it to the API.
- Don't use `useEffect` to derive state. Compute it while rendering.
- Errors toast globally (`query-client.ts`). Don't add a second toast.
- Theme tokens only (`bg-panel`, `text-soft`). No hex colours, gradients or glows.
- Every input has a label; anything that posts or deletes uses `ConfirmButton`.

## Both
- One job per file, named after it. No `utils` or `helpers` files.
- Extract on the second copy, not before. No option, layer or config nobody asked for.
- Comments say why, in one line. Don't restate the code.
