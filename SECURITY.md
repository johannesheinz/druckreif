# Security

**Please do not report security problems in a public issue.** [Report them privately](https://github.com/johannesheinz/druckreif/security/advisories/new) instead. Only the maintainers can see the report.

Helpful are: the document or request that causes the problem, what an attacker could do with it, and how you use druckreif (command line, Docker, server).

This is a small project in people's spare time. We try to answer within a week. Only the latest version gets fixes.

**Especially interesting:** a document, ZIP or theme that reads or writes files outside its folder, runs code, reaches the network, or gets around the limits; and ways around the access token or a link password.

**Already known:** Tectonic, which the optional LaTeX backend uses, contains an old PNG library with known vulnerabilities. This is why LaTeX is not in the Docker image and off in the servers. Only use it with documents you trust.
