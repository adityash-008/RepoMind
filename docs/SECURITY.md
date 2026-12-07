# Security boundaries

Compose binds the web and API ports to loopback. Data services are accessible on the internal project network. Store local database credentials in the ignored .env file. The local stack assumes trusted access to the host and container network.

The foundation accepts health requests. Before accepting repository URLs in phase 2, restrict supported HTTPS origins, disable unsafe Git transports and submodules, enforce bounded processing, reject unsafe paths and symlinks and exclude credentials. Workers must never execute fetched code. Retrieved source will be treated as untrusted evidence when the assistant is introduced.
