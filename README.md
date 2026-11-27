# glab-groups-shared

Shared GitHub Actions workflows and control-plane code for mirroring public
source-group hierarchies, public repository collections, and explicit
single-project sources into managed target namespaces.

## Runtime split

- Perl owns discovery, normalization, planning, target preparation, mirroring,
  verification, reporting, and resume handling.
- Python owns post-run analytics and tabular exports.

## Reusable workflow

Wrapper repositories call `.github/workflows/group-sync-core.yml` and pass:

- the shared repo/ref to check out
- the shared config repo/ref to check out
- the config subdirectory to load
- BWS access secrets for target GitLab credentials

The shared workflow uploads discovery, plan, result, report, CSV, JSON, and
optional Parquet artifacts on every run. Source inventory is rebuilt live on
each run through sharded discovery jobs; target GitLab group resolution stays
path-based and in-memory for the lifetime of each mirror job. The shared
workflow now propagates a 5h50m run deadline, reserves separate discovery,
planning, and mirror budgets, and wraps the long-running commands with
`timeout` so discovery cannot consume the time reserved for mirroring before
the hosted 6h ceiling.

Discovery and mirror matrix jobs use `continue-on-error: true`. A failed shard
therefore does not prevent planning or reporting from consuming artifacts from
successful shards. Interrupted shards write empty discovery or per-batch skip
artifacts, and reporting can synthesize a complete skip result when no mirror
shard artifact is available. A run only stops for an invalid configuration or
when discovery produces no usable targets and no recorded source skips.

Config directories can use `.json`, `.jsonl`, `.yml`, or `.yaml` files.
`projects.yml` is the authoritative explicit-project config for a wrapper. In
namespace-based wrappers, any target path defined in `projects.yml` overrides
namespace discovery for that one project: discovery skips the
namespace-discovered copy and the explicit project entry becomes the source of
truth for source URL and per-project policy. The dedicated
`groups.jsonl` allowlist is only for single-namespace GitLab instance-root
wrappers; it accepts one JSON string path per line and limits discovery to the
checked-in top-level source groups instead of expanding the whole instance. If
one of those configured top-level groups disappears upstream, discovery records
the missing group as a warning, skips that target path for the current run, and
continues planning the remaining mirror work.

Mirroring runs through deterministic discovery and mirror shards with the
checked-in per-config `max_parallel` cap. Discovery fans out across up to 250
matrix jobs, the final plan is built from the merged discovery shards, and
mirror batches are rebalanced so the final plan stays within 250 jobs with a
much more even per-shard target count while still pushing the largest source
groups later in the run.

## Supported source roots

Config `source_group_url` values can point at:

- a GitLab group URL with an explicit path, such as `https://gitlab.com/xanmod`
- a GitLab instance root URL, such as `https://invent.kde.org`, which expands
  into the current public top-level groups beneath the configured target prefix,
  or into the checked-in subset listed in `groups.jsonl` when that allowlist is
  present for the wrapper
- a GitHub organization URL, such as `https://github.com/labwc`, which mirrors
  the current organization repositories using the shared GitHub App credentials
  from `GH_ORG_READ_APP_ID` and `GH_ORG_READ_APP_PEM`
- a cgit root URL, such as `https://git.netfilter.org`, which mirrors the
  current root-level repositories discovered from the cgit index page
- a Gitiles root URL, such as `https://chromium.googlesource.com` or
  `https://android.googlesource.com`, which mirrors the current repositories
  discovered from the Gitiles root index while preserving nested repository
  paths beneath the configured target prefix

Config `source_project_url` values can point at:

- a single GitLab or GitHub repository URL, such as
  `https://gitlab.com/WhyNotHugo/darkman`
- a SourceHut Git-over-HTTPS repository URL, such as
  `https://git.sr.ht/~kennylevinsen/seatd`
- a SourceHut Mercurial repository URL, such as
  `https://hg.sr.ht/~scoopta/wofi`; the runtime mirrors it through a
  Mercurial Git remote helper
- a public Git-over-HTTPS repository URL, such as
  `https://chromium.googlesource.com/chromiumos/user-recovery-tools`
- a public cgit-style repository URL, such as
  `https://git.code.sf.net/p/gptfdisk/code`

## Target namespace contract

Config files store relative target namespace paths. The runtime resolves the
real destination as:

- `GL_BASE_URL`
- config `target_owner_path`
- config `target_namespace_path`

and authenticates with:

- `GL_PAT_GROUP_KALI_SVC` for `glab-groups-kali`
- `GL_PAT_GROUP_ANDROID_SVC` for `glab-groups-android`
- `GL_PAT_GROUP_CHROMIUM_SVC` for `glab-groups-chromium`
- `GL_PAT_GROUP_DEBIAN_SVC` for `glab-groups-debian`
- `GL_PAT_GROUP_FREEDESKTOP_SVC` for `glab-groups-freedesktop`
- `GL_PAT_GROUP_SMALL_SVC` for `glab-groups-small`
- `GL_PAT_GROUP_HASHICORP_SVC` for `glab-groups-hashicorp`
- `GL_PAT_GROUP_MICROSOFT_SVC` for `glab-groups-microsoft`
- `GL_PAT_GROUP_OPENAI_SVC` for `glab-groups-openai`
- `GL_PAT_GROUP_NVIDIA_SVC` for `glab-groups-nvidia`
- `GL_PAT_GROUP_KDE_SVC` for `glab-groups-kde`
- `GL_PAT_GROUP_GNOME_SVC` for `glab-groups-gnome`
- `GL_PAT_GROUP_PROJ_SVC` for `glab-groups-projects`

When this workflow creates a missing target project or a deeper nested target
subgroup, it sends `visibility=public` on that create request. It does not
reconcile visibility on already-existing target groups or projects during later
mirror runs.

Explicit single-project configs instead provide a full `target_group_path`
such as `glab-forks/labwc`; the runtime creates or updates the target project
as `<target_group_path>/<name>` without deriving target path segments from the
source repository URL.

If an explicit source repository is unavailable or its Git transport returns a
transient or permanent error, discovery records the source and target paths,
skips that entry for the current run, and continues with the remaining
projects. A source that disappears after discovery is handled as the same
per-repository skip during mirroring.

Target project deletion stays outside this workflow. The shared runtime creates
missing target projects, updates existing target project metadata, and skips
archived sources.

Managed groups are reconciled to:

- `shared_runners_setting=disabled_and_unoverridable`
- `project_creation_level=maintainer`
- `subgroup_creation_level=maintainer`

Managed projects are reconciled to:

- `group_runners_enabled=false`
- `shared_runners_enabled=false`

The planning phase does not pre-create missing target groups or recursively
inventory the full target namespace tree. It builds target-aware batches from
the merged discovery output so mirror work is spread more evenly across shards.
Target group IDs are resolved live from the configured path and cached only
inside the current job, and missing-project repair paths avoid eager target
subtree crawls so the mirror stage uses fewer GitLab API reads.

## Ref selection

Each config directory exposes these defaults:

- `gitlab_source_include_subgroups`: optional GitLab source discovery mode that
  uses `include_subgroups=true` instead of subgroup-by-subgroup traversal
- `read_retry_attempts`: retry count for plan/discovery GitLab API reads
- `read_retry_backoff_seconds`: backoff for plan/discovery GitLab API reads
- `additional_branches`: extra branch names to mirror on every run when present
- `additional_tags`: extra tag names to mirror on every run when present
- `retry_attempts`: retry count for retryable git mirror operations
- `retry_backoff_seconds`: backoff for retryable git mirror operations
- `source_check_timeout_seconds`: maximum duration of one source repository
  check before it is retried or skipped
- `source_retry_attempts`: retry count for transient source check failures
- `source_retry_backoff_seconds`: backoff between source check retries
- `mirror_timeout_seconds`: complete per-repository mirror budget, including
  target API, fetch, analysis, LFS, and push operations
- `size_limit_bytes`: selected-ref packed storage budget, defaulting to 9 GiB
- `max_blob_bytes`: blob limit, defaulting to 100 MiB

Configured additional branches are force-synced to same-name target branches.
Configured additional tags are force-synced to same-name target tags. The
source default branch is always mirrored to the managed target branch named by
the BWS secret `GIT_BRANCH_GLAB_FORKS`; if that same source branch is also
listed in `additional_branches`, it is mirrored both to the managed target
branch and to its same-name target branch. `pristine-tar` mirroring is no
longer a defaults or namespace policy: explicit `projects.yml` entries must set
`mirror_pristine_tar: true` to mirror that branch or tag, and that same
project-level opt-in also protects the target `pristine-tar` branch.

The shared runtime no longer creates extra target-only `mcr/*` branches, no
longer resets the project default branch during mirror runs, and no longer
reconciles a default protected-branch set on every target project. When an
explicit `projects.yml` entry sets `additional_branches`, those same-name
target branches are protected after push. Explicit project entries may also set
`target_branches_protect` for any extra protected target branches that should
not be implied by mirrored source branches.

Plan runs always use live source discovery. The workflow no longer restores or
reuses a persisted source inventory cache between runs, and it no longer
serializes all discovery into one job. Target preparation is best-effort per
repository: the mirror stage compares source and target refs with `git
ls-remote`, skips already-synced repositories before any target API work, and
uses the per-wrapper GitLab PAT for both target-side `git ls-remote` checks and
force-push authentication. The shared runtime now resolves the configured
target namespace path from the top-level owner group down, reuses any existing
matching group path it finds, and creates missing target groups or subgroups as
public namespaces when the target token has permission. When Git LFS reports
remote locking support or missing local LFS objects, the runtime applies
repo-local `locksverify` and `lfs.allowincompletepush` remediation and reruns
`git lfs push --all` before retrying the Git push. When a source host refuses anonymous public Git
reads, the runtime records a clear per-repository skip. Every subprocess runs
in its own process group with a bounded output buffer and is terminated with
its descendants when its command or repository budget expires. A timed-out
repository is recorded as skipped and the next repository in the batch
continues.

Discovery matrix fan-out uses up to 250 jobs and runs at most 10 discovery jobs
at the same time. Non-empty configs get at least 10 discovery matrix jobs, and
GitLab instance-root configs with `groups.jsonl` split each configured source
group path into its own discovery unit so large wrappers such as Debian do not
serialize all discovery through a single job.

When a Mercurial source is present, the workflow installs the bridge through
`.github/scripts/apt_install_filtered.sh`. The helper performs an isolated APT
transaction that excludes only `packages.microsoft.com`, preventing a broken
runner-side Microsoft source from blocking the required Ubuntu package update.

Plan and workflow summaries distinguish `configured_source_groups` from
`target_project_namespaces`. The first is the checked-in `groups.jsonl`
top-level allowlist size; the second is the number of target namespaces that
will contain planned projects after subgroup project paths are expanded.

## Validation

Repo-native CI in `validate-shared.yml` validates both this shared runtime and
the current checked-in `shared-common/gh-actions-cfg` config repo, so config
key changes stay centralized instead of being rechecked separately in every
wrapper repository.

```sh
perl -c .github/scripts/glab_groups.pl
prove -Ilib tests/test_glab_groups.t
python3 -m unittest discover -s tests -p 'test_*.py'
```
