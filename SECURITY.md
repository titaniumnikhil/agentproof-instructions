# Security

The 0.5.x line receives security fixes. For sensitive issues, use the repository's **Security → Report a vulnerability** control if available. If private reporting is unavailable, open an issue asking for a private contact channel and omit sensitive details.

## What the scanner reads

The scanner inventories names and file types under the selected root. It reads supported instruction documents, the root configuration and the nearest package manifests needed for explicit script checks. It never launches a shell, imports code from a scanned project, loads YAML objects, fetches links, or applies suggested edits. It assumes a stationary checkout. Use a fresh isolated checkout when scanning untrusted contributions.

Symlinks, Windows reparse points, special files and excluded directories form inventory boundaries. Each text input is limited to 512 KiB, the inventory to 100,000 entries including its root, and discovery to 1,000 instruction files. The combined instruction budget is 16 MiB. Limits and input errors cause an incomplete scan. CPU and memory usage still depend on the input. Use job timeouts and operating-system resource controls for hosted scanning.

Reports include repository-relative paths, referenced targets, manifest script names and suggested filenames. They omit full instruction lines and script bodies. A filename or script name itself can be sensitive. Review reports before sharing them.

For outside pull requests, use a read-only workflow without secrets. Install a trusted release of the scanner into a separate environment. A fork controls its own instruction files and configuration, including exclusions and ignored rules. Protect changes to policy files through repository review. The scanner does not enforce a tamper-proof organizational policy.

The release review and exact dependency audit scope are in [verification](docs/verification.md).

Before reading, the scanner checks ancestor links and file identity. It compares size and modification metadata after reading, and uses no-follow opens where the platform supports them. Discovery rechecks each directory before enumeration. These checks detect common replacement races. A stationary isolated checkout remains required because portable checks cannot make the entire tree atomic.

Workspace resolution reads only checked manifests and bounded YAML nodes. Python module checks consult filenames and static dependency metadata without importing modules, resolving installed packages or executing package-manager commands. Project metadata reads have a combined 16 MiB limit, and workspace discovery is capped at 5,000 candidate manifests.

## Version 0.4 traversal and mutation protection

POSIX opens traverse each path component using no-follow flags and directory descriptors. Windows pins ancestor directory names and opens file data with read sharing only. Reparse-point attributes are checked on opened native handles. Directory enumeration uses the same traversal guards. The final inventory pass compares identities and metadata, and consumed text is read again and compared before a report is returned. Detected changes and native sharing violations fail the scan.

These checks strengthen traversal containment and detect persistent mutation. They do not establish a filesystem-wide atomic snapshot. A process can still change data between verification operations, POSIX permits writes to an already-open file, and privileged processes or unusual filesystem behavior may defeat assumptions. Use an OS or filesystem snapshot or an isolated immutable checkout when atomic evidence is required. General semantic consistency also remains a heuristic review task.

## Git commit snapshot mode

The revision mode consumes one resolved commit graph and verifies commit, tree and consumed blob object IDs. This creates coherent immutable input while concurrent writers change the working tree. The scanner invokes a trusted Git 2.45+ executable with argument lists, optional locks disabled, replacement refs disabled, lazy fetching disabled and no shell. Git subprocess output and duration are bounded. No instruction commands, checkout filters or project imports run. Missing or mismatched objects fail the scan. A compromised Git executable, kernel, object hashing primitive or process environment is outside this model. Existing filesystem guards apply to live checkout scans.
