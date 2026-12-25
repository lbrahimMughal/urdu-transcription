# Contributing

Thank you for your interest in Urdu Transcription. This guide explains how to set up the project, make a change, and send it back.

## Before you start

- Search existing issues and pull requests to avoid duplicate work.
- Open an issue before a large change so we can agree on the approach.
- Keep pull requests focused on one problem or feature.
- Be respectful in issues, reviews, and discussions.

## Development setup

Follow [docs/SETUP.md](docs/SETUP.md). The short version:

```powershell
pnpm install
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r apps/api/requirements.lock.txt
Copy-Item .env.example .env
```

Install FFmpeg or set `FFMPEG_BINARY` and `FFPROBE_BINARY` in `.env`.

## Make a change

1. Create a branch from `main`:

   ```powershell
   git switch -c fix/my-change
   ```

2. Make the smallest change that solves the problem.
3. Follow the existing structure and naming.
4. Use the existing libraries before adding new ones. If you add a dependency, explain why in the pull request.
5. Update documentation when behavior, setup, or configuration changes.

## Checks before you send a pull request

Run these from the repository root:

```powershell
Push-Location apps/api
..\..\.venv\Scripts\python.exe -m pytest -q
Pop-Location
pnpm lint
pnpm build
pnpm typecheck
```

If your change touches the browser workflow and you have Chrome and a running frontend:

```powershell
pnpm test:e2e
```

FFmpeg integration tests skip when the binaries are missing. Do not weaken tests to make them pass. Fix the cause instead.

## Code guidelines

- **Backend:** keep route handlers thin. Put logic in `apps/api/app/services/` or `apps/api/app/transcription/`. Keep type hints and Pydantic validation.
- **Transcription engines:** implement the `TranscriptionEngine` protocol. Production code must not use test doubles.
- **Frontend:** use strict TypeScript and existing components in `apps/web/components/`. Keep the UI responsive and usable for right-to-left Urdu text.
- **Data and privacy:** never commit recordings, transcripts, `.env`, model weights, FFmpeg binaries, or `data/` contents.
- **Tests:** use real audio only when it is permission-cleared and kept outside Git. Test doubles belong only in `apps/api/tests/`.

## Commit messages

Write clear, short commit messages. A common format is:

```text
type: short summary
```

Use types such as `feat`, `fix`, `docs`, `test`, `refactor`, and `chore`. Explain why in the body when it is not obvious.

## Pull requests

Include:

- A short summary of what changed and why.
- The checks you ran and their results.
- Screenshots or notes for UI changes.
- The issue number, if one exists.

Maintainers may ask for changes before merging.

## Good contribution areas

- Tested setup instructions for Linux and macOS.
- Urdu-English and noisy speech evaluation with permission-cleared samples.
- Editor accessibility and keyboard support.
- New transcription engines behind the existing engine protocol.
- Clear failure messages and better job recovery.

## Reporting bugs

Open an issue and include:

- What you expected.
- What happened.
- Steps to reproduce.
- Your OS, Python version, Node.js version, model name, and device setting.
- Useful logs or error messages without private audio or transcript text.

## License

By contributing, you agree that your contributions are licensed under the [Apache License 2.0](LICENSE).
