# Static build readiness

Run these commands from the repository root with [the project prerequisites](../../README.md#try-it-locally). No site is published. After the dependencies are installed, both commands work offline.

```sh
npm run build
npm run readiness
```

The [check](check.mjs) reads the existing `dist` directory and makes a second Vite build in memory. Keep the sources, installed dependencies and build environment the same for both commands, including any `VITE_PUBLIC_ORIGIN` setting. The two builds must match on the machine running the check. No compiled filenames or platform-specific JavaScript hashes are committed.

## What a pass establishes

- The configured output directory is `dist`. The hosting configuration covers every path with the project's content, referrer, permissions, frame and MIME policies.
- The output contains precisely the current build and the [reviewed public files](public.sha256.json). This catches old chunks, orphaned comparisons, extra reports, source maps, backups and linked directories. The static HTML must retain the trip planner fallback and omit the local monitor marker.
- Every public file has its recorded SHA-256 digest and appears byte for byte in the build. The digest treats CRLF and LF alike because Python writes native newlines. The comparison reader must accept every archived report. The monitor reader must accept the demo and reconcile every replay report with its recorded input hashes, versions, dates and routes.
- Compiled text is screened for common private path, email and credential patterns. This limited check cannot rule out every kind of personal information. The [regression tests](audit.test.mjs) use temporary directories, including a directory link between two test folders. Run on a filesystem that supports directory links.

Only the loopback server adds the local monitor marker and serves the private status endpoint. The audit never needs the monitor database. A static copy cannot run the Python scheduler or provide current observations.

## If a check fails

Review the named file and the source that generated it. Rebuild stale output after confirming the source changes. If a reviewed example intentionally changes, inspect its underlying source files, service dates, scoring and implications for the app before changing its digest. To inspect one candidate digest from the repository root, substitute the relevant filename in this command.

```sh
node --experimental-strip-types --input-type=module -e "import {digest} from './validation/readiness/audit.mjs'; import {readFileSync} from 'node:fs'; console.log(digest(readFileSync('public/comparisons/west.json')))"
```

The audit does not rewrite the digest list. A stale public file may be copied again by Vite, so investigate the generated inputs as well as the output. Keep personal notes, monitor checks and database files outside both directories.

## What still needs observation

A pass verifies the local artifact and the checked configuration. It cannot verify headers on a future host or establish that a timetable is current. The [monitor](../../MONITOR.md) can record real checks and gaps in availability. A replay has no evidence of when a file first became available. A comparison cannot settle conflicting publications, establish whether a vehicle ran or measure how passengers respond to an alert. The [browser tests](../../tests) exercise interactions separately. This audit makes no deployment or notification decision.
