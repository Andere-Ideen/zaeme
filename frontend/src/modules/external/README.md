# External modules

The frontends of modules developed outside Zäme land here, one folder per module key, put here by
`zaeme modules frontend <this frontend folder>` (copies; `--link` for symlinks while developing a
module). Everything in this folder except this file is ignored by git and rebuilt on every run.
`src/moduleRegistry.ts` collects `*/index.tsx`; see docs/MODULES-AUTHORS.md.
