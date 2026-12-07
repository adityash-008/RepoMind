# Security boundaries

Compose binds the web and API ports to loopback. Data services are accessible on the internal project network. Store local database credentials in the ignored .env file. The local stack assumes trusted access to the host and container network.

Ingestion accepts HTTPS github.com owner/repository paths. The worker disables redirects, credential prompts, global/system Git configuration, hooks and submodule fetching. It uses a bare clone without checkout and reads Git objects directly. Only regular file modes are eligible. Unsafe paths, common sensitive names, dependency directories, build artifacts, binary data and non-UTF-8 files are skipped. Filename heuristics cannot recognize every secret or generated file. The persisted inventory contains metadata, without file contents.

The worker has a read-only container filesystem, a 160 MiB temporary filesystem, a 640 MiB memory limit and one concurrent task. A scan has a 90-second Git/processing budget, 5,000 tracked entries, a 4 MiB Git listing limit, a 512 KiB per-file cutoff and a 48 MiB aggregate scan budget. Limit violations fail the analysis, except oversized individual files, which are skipped. The worker removes its temporary directory on normal completion and handled failures. Container replacement clears its temporary filesystem after an abrupt host or process termination.
