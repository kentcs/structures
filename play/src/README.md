# Try Trinket workspace

The course site serves this workbench as static files. No server or
login is needed. Edits are saved in the current browser. The ZIP
contains the entire directory tree at its root, with empty folders and
binary contents preserved. Restore validates the archive first, asks the
user to confirm, then replaces the whole workspace in one storage
operation. Existing files are not merged in. A failed or canceled restore
does not change the workspace.

Runs use a fresh worker and read only the supplied workspace snapshot.
Relative file reads and imports use the defining source file's
directory. The WASM adapter does not register the host's optional
network, process, or collector operations. Programmatic file writes
are disabled. Limits: 512 files and folders, 2 MiB of expanded file data,
3 MiB per ZIP, 64 KiB per output stream, and 20 seconds per worker task.

To rebuild from the commit named in reference-commit.txt, use Go 1.27:

    bash play/src/build.sh /path/to/trinket

The script obtains a clean Git snapshot of the reference implementation
and only patches the temporary browser build. It does not use local
uncommitted interpreter changes.

From the course repository root, run the Chrome smoke test:

    python3 play/src/check-browser.py

Set CHROME to the browser executable on other operating systems.
For the Go ZIP tests, copy workspace.go.in and workspace_test.go.in to
temporary files workspace.go and workspace_test.go, then run:

    go test workspace.go workspace_test.go

The original trinket.wasm, worker.js, and wasm_exec.js remain available
for tabs opened before the workspace upgrade.
