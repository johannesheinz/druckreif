# Contributing

Thank you for helping. Bug reports with a small example document are just as useful as code.

## Report a problem or an idea

- Look for an existing issue first.
- **One problem per issue**, with the smallest document that shows it.
- Issues are public: remove private text, and never post an access token.
- **Security problems** do not belong in an issue, see [SECURITY.md](SECURITY.md).

## Change something

1. For anything bigger than a small fix, open an issue first and wait for an answer. This saves you work that may not fit.
2. Set up the project with the [development guide](docs/development.md).
3. Make one change per pull request, and run `make test`. If you changed something in `docker/`, also run `make docker-test`.
4. Open the pull request. The tests have to pass before it is merged.

## Rules

- **Tests:** every fix and feature gets a case in `tests/cases.json`, a test in `tests/servers.py` or a Go test.
- **Layout:** change the Typst and the LaTeX template together, run `make samples` and look at the pages. Add pictures to the pull request.
- **Untrusted input:** documents can come from strangers. Never allow raw HTML, raw LaTeX, remote images or paths outside the input folder.
- **Errors:** never guess. Unclear input is an error with a message that says what to do, and with the matching [exit code](docs/specification.md#exit-codes).
- **Dependencies:** as few as possible, stable releases only, pinned. Ask in an issue before adding one.
- **Fonts:** only with a license that allows redistribution, preferably the SIL Open Font License.
- **Code:** formatted with `gofmt`. Clear names instead of comments. A comment explains why, not what.
- **Commits:** a short summary that starts with a verb, such as "Fix cut tables in the LaTeX template".
- **AI tools** are fine, but you are responsible for the result: understand it and test it.

Be friendly and stick to the matter. Your contribution is published under the [MIT license](LICENSE).
