# Main branch quality and history protection

Changes reach `main` through a pull request. The repository is maintained by an individual developer: no approving review, Code Owner review, or approval of the latest push is required. A passing CI result is required for the latest revision, including the current base branch. Normal merge commits remain available; linear history and a merge queue are not required.

## Required validation

`Desktop CI` runs on pull requests targeting `main`, independent of the source branch name. Opening, reopening, adding commits, or marking a request ready triggers validation. Documentation-only requests run the same checks without path filters. Pushes to `main` run post-merge validation; `workflow_dispatch` remains available. Ordinary topic-branch pushes do not duplicate pull-request runs.

Native jobs are named **Desktop CI / Windows x64** and **Desktop CI / macOS ARM64**. Each runs the complete synthetic suite, builds its native application, exercises packaged workbooks and UI rendering, validates result bundles, and uploads checksums and artifacts. **Desktop CI / Required Validation** depends on the complete native matrix and succeeds only if its result is `success`. Failed, canceled, or skipped native work cannot produce a successful required result.

The main ruleset requires the actual aggregator check context from the GitHub Actions integration. Validate context names and integration IDs through the Checks API before changing required checks. Do not assume that a workflow's display grouping is the API context.

## Security and concurrency

The workflow uses `pull_request`, never `pull_request_target`, to validate proposed code. The repository token has read-only contents permission, checkout does not retain credentials, and no privileged secret is needed. PR artifacts are validation outputs, not public releases.

Only obsolete runs of the same PR are canceled. Each post-merge push and manual run has a separate concurrency identity. Other PRs and release processes remain independent. A new commit must complete its own required checks after an obsolete run is canceled.

## Updating and merging

1. Fetch `origin` and create a topic branch from `origin/main`; branch names such as `feature/`, `fix/`, `docs/`, `ci/`, and other descriptive prefixes are accepted.
2. Commit scoped changes and push the topic branch. Open a PR targeting `main`.
3. Inspect the native results and required aggregator for the latest revision. Fix failures on the topic branch and push normally; CI runs again.
4. If the PR is behind, merge the current `origin/main` into the topic branch and push, or use GitHub's update-branch API with an expected head SHA. Resolve conflicts without rewriting shared history. Wait for the new checks.
5. Merge after the required validation succeeds. No second account, routine human approval, or administrative bypass is needed. Preserve existing branches unless their removal is separately authorized.

Force pushes and deletion of `main` are blocked. The rules target only `refs/heads/main`, not tags or other branches. No permanent bypass actor is configured, including administrators. Administrators retain the ability to repair the ruleset through repository settings/API, which is separate from bypassing an ordinary merge.

### Inspecting and refreshing a pending PR

Use `gh pr checks <number>` to inspect the current validation and `gh pr view <number> --json mergeStateStatus,headRefOid` to distinguish a pending check from a branch that needs synchronization. A mergeable file diff does not mean the protection requirements have passed. Avoid commit-message skip directives for required CI.

To refresh your checked-out topic branch without rewriting history:

```sh
git fetch origin
git merge --no-ff origin/main
git push origin HEAD
```

Resolve any merge conflicts before pushing. GitHub starts a new PR validation for the updated head; results from the previous revision do not authorize merging the new one. Wait for the required aggregator, then merge normally without an admin override.

## Changing checks safely

Run a proposed new check first. Inspect its exact API name, conclusion, and GitHub App ID. Keep existing required contexts available until the new workflow is merged and the replacement context is proven. Update the ruleset only after that evidence is available, then test an ordinary PR. Avoid path filters or conditional skips that leave required workflows pending.

## Administrative recovery

Before a rule change, export the current ruleset, effective branch rules, check metadata, and workflow revision. Retain the ruleset ID and a reviewed restoration payload outside the public source tree. If an incorrect context makes merging impossible, a repository administrator can correct that context or restore the previous ruleset using the settings interface or the repository rulesets REST API. A last-resort temporary enforcement change must be explicit, documented, and promptly restored; it is not part of the normal development path.

Never resolve a failing test by silently disabling protection, dropping a required native platform, or using an admin merge. Changing names, permissions, or runner availability can require administrative repair. Fork workflow approval and account-level Actions quotas may also affect outside contributions.

## Releases

CI does not create tags or publish releases. When publication is separately authorized, verify native package provenance against the intended source, create an annotated version tag, publish reviewed notes and exact ZIP/checksum assets, and independently verify public downloads. Protection of `main` does not restrict those tag or release operations. Existing stable releases remain unchanged by CI maintenance.
