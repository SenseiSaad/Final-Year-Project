# motion import resolution (TS2306 on `motion/react`)

## Findings
- Installed `motion` is 14.14.0 (package.json `^14.14.0`), not 14.10.1. `framer-motion` 14.14.0 is also installed as a dependency of `motion`.
- `node_modules/motion/react/index.d.ts` does not exist. `node_modules/motion/react/` holds only a stub `package.json` (`types: ../dist/react.d.ts`).
- `motion/package.json` has no `type` field (CommonJS default). Its `exports["./react"]` has `types: ./dist/react.d.ts` plus `import`/`require` entries.
- `dist/react.d.ts` is a valid module: `export * from 'framer-motion'` plus `export { m, motion }`. It includes `useInView` and `useReducedMotion`.
- `tsconfig.json` uses `module: esnext`, `moduleResolution: bundler`, `skipLibCheck: true`. Bundler resolution reads the `exports` map, so `motion/react` resolves to `dist/react.d.ts`.
- `src/components/ui/TypewriterTitle.tsx` does not exist yet. No source file currently imports `motion` or `framer-motion`.

## Verification
- `npx tsc --noEmit` in `/data/FYP/web` exits clean.
- A temporary probe file with `import { motion, useInView, useReducedMotion } from "motion/react"` and `<motion.div />` also compiled with no errors. I deleted the probe afterwards.

## Root cause
The TS2306 error points at `node_modules/motion/react/index.d.ts`. That file does not exist in the current install (14.14.0). It matches a stale or partial install, or an older layout, or a resolver that ignores `exports`. In the current tree the import resolves correctly under the existing tsconfig.

## Recommended fix
No package switch and no tsconfig change. Keep `import { motion, useInView, useReducedMotion } from "motion/react"`.

If the error still appears in your editor or CI, do these in order:
1. Reinstall cleanly: `cd /data/FYP/web && rm -rf node_modules && npm ci`. Use `npm install` if the lockfile is out of sync, because `package-lock.json` has uncommitted changes.
2. Restart the TS server in the editor and delete `tsconfig.tsbuildinfo` if present. The `incremental` option can cache the old failure.
3. Confirm `moduleResolution` stays `bundler` (or `node16`/`nodenext`). With the legacy `node` setting, `motion/react` would resolve through the `react/package.json` stub. That stub still points to a valid `.d.ts`.

Fallback only if the install can't be fixed: `import { motion, useInView, useReducedMotion } from "framer-motion"`. This is the same code and the same version (14.14.0). It would require adding `framer-motion` to `dependencies`, and you chose `motion`, so I did not do it.

## Edits made
None to project code. The only change is this report.
