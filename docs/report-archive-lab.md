# G05 offline private report handoff

The router and receiver are unchanged. This host-side laboratory tool does not
deploy a Worker, connect to D1, access GitHub, read credentials or decide
whether an archive may be shared. The current public project must not contain
any actual telemetry, account or database identifiers, tokens, exports or
private destinations. Never run actual report preparation in public CI.

## Read and validate a completed window

The analyst must obtain a complete response from a separately authorized
read-only D1 query; the device ingest token does not confer read access. Pick
the exclusive end minute as an integer Unix minute at or before the latest
completed boundary. For example, `30000000` below is synthetic, not a live
report date. These commands are local and do not call any endpoint:

```sh
umask 077
mkdir -m 700 report-stage
node lab/cloud/report-export-cli.mjs plan 30000000 > report-stage/query.json
node lab/cloud/report-export-cli.mjs prepare 30000000 report-stage < authorized-d1-response.json
```

The plan is a fixed `sql` string plus string `params` for the
[D1 REST query request](https://developers.cloudflare.com/api/resources/d1/subresources/database/methods/query/).
Send them only through an authorized reader, with approved access scoped to
the intended account/database; this lab does not provision that access. The
single SQL statement reads the week once and returns a count/boundary sentinel
from that same result. Missing/wrong sentinel, count mismatch, duplicate or
out-of-window rows, invalid schema, and failed/truncated responses refuse
instead of reporting a false outage. A complete empty result still needs its
sentinel and means no samples were observed. The document is validated against
the supplied end minute, not a report's local file name. This is a
consistency check, not an authenticity check. Obtain the raw result from the
intended D1 service over authorized authenticated transport.

The largest supported week has 10,080 rows of at most 2,048 payload bytes each;
the local input file is capped at 48 MiB including the response wrapper.
If a connector truncates or does not carry the full response, use a previously
authorized secure transfer able to preserve the whole response or stop;
do not concatenate independent paged reads. The
[D1 result limit](https://developers.cloudflare.com/changelog/post/2026-10-30-query-result-size-limit/)
does not guarantee an intermediary's response limit or a live deployment.
Store the original response only in a controlled private location.

The output includes hour/day/week counts, gaps, latest receipt minute, metrics
and state summaries. It deliberately omits latest individual snapshot,
inventory, raw input rows and D1 response metadata. Keep it private: even
aggregates have operational information. The POSIX host CLI writes a
mode-0600 file into a preexisting owner-only directory; it refuses to replace
any destination and emits only the SHA-256 and safe file name on success.
Use the digest to compare restored bytes against the original via a trusted
channel. It is not a signature, authorization, encrypted archive or durability
guarantee across power loss.

## Next: decide archive access and retention before enabling anything

The preferred candidate to review is a bounded GitHub Actions artifact in an
already-approved **private** repository, not a report committed to Git
history or a public release. The archived bytes would contain only the
validated aggregate report. An eventual private workflow may set a short
explicit retention constrained by existing repository policies
([GitHub retention documentation](https://docs.github.com/en/actions/managing-workflow-runs-and-deployments/managing-workflow-runs/removing-workflow-artifacts)).
Before enabling dispatch or a schedule, the owner must select the private
destination, authorize exact readers and writers, approve the export cadence
and retention, and verify private download/byte integrity. Confirm that run
logs and indexes do not print reports or credentials and that expired
artifacts are no longer retrievable under the intended policy. Access for
report reading, archive publishing and router ingest must remain separated;
never put a GitHub/export credential on the router. For read/list/download
permissions and metadata, see the
[GitHub artifact API](https://docs.github.com/en/rest/actions/artifacts).
No candidate private workflow, repository settings, secrets, scheduling or
live service setup is changed here.

## Laboratory checks

```sh
node --test lab/cloud/report-export.test.mjs
```

Tests execute the exact SQL against in-memory SQLite (including a full ring),
feed authenticated-response-shaped synthetic fixtures to the parser, and run
the host CLI on temporary files. A local synthetic ZIP containing only the
aggregate is restored and checked against the CLI digest; repacking altered
bytes fails the digest comparison. [CI evidence](https://github.com/gaz876/RR-lab/actions/runs/49054792636). This is not a live D1, GitHub archive or
router acceptance test.
