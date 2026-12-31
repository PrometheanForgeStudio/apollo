"""The engine's server side: runs that outlive the server, workflow files, and their routes.

The engine itself runs as a separate process (`python -m tools`). The app says where it is,
where work happens and what Apollo-like names its files use, with `host.configure`.
"""
