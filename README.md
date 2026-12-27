# LimitNotch

*Formerly Limit Çubuğu — [Türkçe README](README.tr.md)*

![LimitNotch banner](docs/banner.png)

A lightweight, always-on-top Windows notch (Dynamic Island style, top center) that shows the remaining usage quotas of multiple AI coding tools without opening their apps.

![LimitNotch demo](docs/demo.gif)

## Installation

### Windows Executable (Recommended)
1. Download `LimitNotch.exe` from the **Releases** page and double-click to run.
2. If Windows SmartScreen shows *"Windows protected your PC"*: click **More info** → **Run anyway** (the binary is unsigned in this release).

### From Source (Python 3.10+)
```powershell
git clone https://github.com/AlptekinZengin/LimitNotch.git
cd LimitNotch
py -3 -m pip install -r requirements.txt
pyw -3 limitnotch.pyw
```
You can also launch without a console window via `launch.vbs` or `launch.cmd`. To start on Windows login, place a shortcut to `LimitNotch.exe` (or `launch.vbs`) inside `shell:startup`.

## Usage

- **Notch:** Sits at the top center of the selected monitor (~168×24 px) and rotates through the active tools every 5 seconds, with a per-tool color/text transition and a highlight on the active dot.
  - Each dot shows the remaining **5-hour** quota of one tool.
  - The bottom accent bar shows the remaining **weekly** quota of the displayed tool.
  - The number is the lower of the two.
  - If any tool drops below 15%, or hits 0% (a reset countdown is shown), the notch locks onto that tool.
  - Hover (~180 ms) or click to expand.
- **Global shortcut (`Alt + X`):** Toggles the expanded panel from any application.
- **Expanded panel:** Two concentric progress rings per tool (outer = primary/5-hour, inner = weekly/secondary).
  Colors: green `>= 50%` · amber `20%–49%` · red `< 20%` · gray `no data`.
- **Detail card:** Hover over a tool icon for exact percentages, progress bars, live countdowns, reset dates and status notes, or click **Refresh** to re-read that tool only.
- **Context menu:** Right-click the notch or panel to toggle notch rotation (**Cycle tools in notch**), choose active tools (**Select tools…**) or switch the UI language (**Dil / Language → Türkçe / English**). The language defaults to your Windows display language.
- **Pin / Display / Quit:** Keep the panel open, move it to the next monitor, or exit.

## Supported Tools

| Tool | Status | How quotas are read |
|---|---|---|
| **Claude Code** | Stable | `claude -p /usage --output-format json` (official CLI; credential files untouched), served from a warm subprocess |
| **Codex** | Stable | JSON-RPC to the local `codex app-server` (`account/rateLimits/read`), kept as a warm subprocess |
| **Antigravity** | Experimental | Loopback RPC to the local daemon (`hub_*.json` + `RetrieveUserQuotaSummary`). If the desktop app is closed, runs `agy usage --json` (official CLI, no tokens spent). If that fails too, LimitNotch launches the app on a hidden Windows desktop with a separate profile, reads the quota and closes it again (~7 s, at most every 10 min; disable with `LIMIT_CUBUGU_AGY_GIZLI=0`). |
| **GitHub Copilot** | Experimental | Official GitHub CLI: `gh api copilot_internal/user` (undocumented endpoint; monthly quota) |

> **Why is Cursor not supported?**
> Cursor personal accounts only expose usage via browser session cookies, which goes against their Terms of Service and LimitNotch's privacy rules. LimitNotch has no manual input mode.

### Optional: Claude Code `statusLine` (Python users)
If you run LimitNotch from source, you can also mirror Claude Code's status line updates into `~/.limit-cubugu/durum.json` by adding this to `~/.claude/settings.json`:
```json
"statusLine": {
  "type": "command",
  "command": "py -3 \"<REPO_DIR>\\claude_statusline.py\""
}
```
The script was renamed from `claude_limit_yakala.py` to `claude_statusline.py`. If your settings still point to the old name, update them.

## Architecture

| Module | Responsibility |
|---|---|
| `limitnotch.pyw` | Entry point and tkinter UI: notch, expanded panel, detail card, input handling, single instance. |
| `rendering_engine.py` | Pillow renderer with 3× supersampling for the notch, panel, card and toast. |
| `quota_refresher.py` | Dispatches a refresh to the tool's connector and implements the Claude, Codex and Antigravity readers. |
| `state_store.py` | Reads and writes `durum.json` (lock-guarded updates, atomic replace) and detects stale data. |
| `refresh_scheduler.py` | Decides when each tool is due: 2 min interval, 5 min on battery, backoff after failures, early read after a reset. |
| `warm_process.py` | Keeps helper subprocesses alive, speaks line-delimited JSON over stdin/stdout, ties them to a Windows Job Object. |
| `antigravity_headless.py` | Reads Antigravity quota on a hidden Windows desktop when the app is closed. |
| `claude_statusline.py` | Claude Code `statusLine` command: records `rate_limits` in the state file and prints one status line. |
| `tool_selection.py` | Stores and resolves which tools are shown. |
| `first_run_setup.py` | First-launch window for choosing the detected tools. |
| `i18n.py` | Turkish and English UI strings and language detection. |
| `privacy_scan.py` | Pre-release scan of repository files for personal data and secrets. |
| `connectors/base.py` | `Baglayici`, the base class of the connector contract. |
| `connectors/__init__.py` | Connector registry with automatic discovery. |
| `connectors/claude.py` | Claude Code connector. |
| `connectors/codex.py` | Codex connector. |
| `connectors/antigravity.py` | Antigravity connector. |
| `connectors/copilot.py` | GitHub Copilot connector (`gh api`). |
| `docs/example_connector.py` | Template for a new connector. |
| `docs/generate_screenshots.py` | Generates the icon, logo, screenshots, demo GIF and banner from synthetic data. |
| `build.ps1` | Builds `dist\LimitNotch.exe` with PyInstaller. |
| `launch.vbs` | Launcher without a console window. |
| `launch.cmd` | Batch launcher that starts `pyw` and exits. |

### Data flow

connector → `quota_refresher` → `state_store` → `limitnotch` UI → `rendering_engine`

The UI starts each refresh on its own thread through `quota_refresher`, which routes it to the tool's connector. The Claude, Codex and Antigravity connectors call back into the readers in `quota_refresher`; the Copilot connector reads through `gh` itself. Results are written through `state_store` to `durum.json`, the UI reloads that file, and `rendering_engine` draws the new values.

## Performance

- During animation, only the changing regions are re-rendered; static layers are cached.
- Background redraws of the panel and card run on a worker thread.
- The Codex and Claude helper processes are kept warm.
- Hovering the notch triggers a read.
- About 1.6% of one core at idle and about 58 MB of memory, measured on one Windows 10 machine.

## Privacy & Security

- **No credentials or cookies:** LimitNotch never reads auth/token files, never touches browser cookies, and never makes direct internet requests on its own.
- **Local only:** It only executes each tool's official CLI or queries local loopback endpoints started by the tool itself.
- **Antigravity loopback token:** The local daemon's port and CSRF token are read from `hub_*.json` and sent only to `127.0.0.1`; the token is never logged or stored.
- **Data storage:** All cached quotas and preferences stay locally in `%USERPROFILE%\.limit-cubugu\durum.json`.

## Troubleshooting

- **Antigravity says "closed":** While the app is closed, quotas are read with `agy usage`, so the `agy` CLI must be installed and signed in. Otherwise, open the Antigravity desktop app.
- **Copilot not shown:** Make sure GitHub CLI (`gh`) is installed and signed in (`gh auth login`), then right-click the panel → **Select tools…** to enable Copilot.
- **Tool not detected on first launch:** Verify that the CLI is on `PATH` (or installed in its standard location) and re-open **Select tools…**.

## Contributing & Tests

See [CONTRIBUTING.md](CONTRIBUTING.md) for connector rules and the template in [docs/example_connector.py](docs/example_connector.py).

```powershell
py -3 -m unittest discover -p "test_*.py"
py -3 privacy_scan.py
```

## License

[MIT](LICENSE)

*Disclaimer: LimitNotch is an unofficial community tool. Claude, Codex, Antigravity, GitHub Copilot, and all related names/trademarks belong to their respective owners.*
