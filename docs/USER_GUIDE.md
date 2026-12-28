# Apollo user guide

What each screen of Apollo is for and what you can do on it.

The pictures were taken on 2026-12-28, on macOS, from a throwaway Apollo with a small demo game
called *Keep*. The chat models in them ("Scripted", "Scripted agent") are test stand-ins that
follow a fixed script, so they show the screens, not what a real model answers.

- [Getting in](#getting-in) · [Around every screen](#around-every-screen) · [Overview](#overview)
- Build: [Board](#board) · [Design](#design) · [Assistant](#assistant) · [Build](#build) · [Play](#play)
- Assets: [Assets](#assets) · [One asset](#one-asset) · [Files](#files)
- Activity: [Reviews](#reviews) · [Runs](#runs)
- [Models & tools](#models--tools) · [Settings](#settings)

A usual round: write the brief and design, plan tasks, hand a task to an agent, read and merge its
changes, play the game, pin what is wrong, export.

## Getting in

### First run

![Welcome screen](images/guide/setup.png)

On a new server, Apollo first asks you to create the administrator account.

![Create account](images/guide/setup-account.png)

Choose a username and a password of at least 8 characters.

### Sign in

![Sign in](images/guide/login.png)

Every later visit starts here. If you forget your password, an administrator resets it under
Settings, Users.

### Setup guide

![Setup guide](images/guide/onboarding.png)

A short walk through the first settings, such as the interface language. You can skip it, and
open it again from Settings, Setup guide.

## Around every screen

The sidebar holds the pages. The buttons at the top right are, from left to right: the open
project, notifications, the live preview and the assistant panel. Most studio pages are for
administrators only. **Help**, at the bottom of the sidebar, opens Apollo's README on GitHub.

### Switching project

![Project menu](images/guide/project-switcher.png)

The project button lists recent projects and **Open folder**. Everything you see (tasks, design,
assets) belongs to the open project. **Shared library** is used when no folder is open.

![Open folder](images/guide/open-folder.png)

A project is a folder on the machine Apollo runs on. Apollo keeps its own data in `apollo/`
inside it.

### Notifications

Apollo shows a notice when a run finishes or fails, when a review waits for you, and when a
reply in a chat you aren't looking at ends or needs you. The bell also turns on desktop
notifications, for when Apollo's window is hidden.

### Assistant panel

![Assistant panel](images/guide/assistant-panel.png)

The current chat, beside whatever page you are on.

### Live preview

![Live preview](images/guide/preview-panel.png)

What is being worked on right now: the asset in a 3D view with its files, or Blender's output.
Shown here next to the assistant panel.

## Overview

![Overview](images/guide/dashboard.png)

The state of the game on one page:

- Cards for the engine (with the last test, export and build results), assets, gates waiting on
  you, running work, AI providers, users, version and automation.
- **Game brief**: a few lines on what the game is. Agents read it.
- **Tasks**: add one, set its status, role and dependencies, edit its acceptance criteria, and
  press **Build** to hand it to an agent. A task being built shows **Review** and **Open chat**.
- **Audit log**: the latest actions.

## Board

![Board](images/guide/board.png)

The same tasks as columns: Backlog, In progress, Agent running, Review and Done (scroll right).
Drag a card to move it, or onto **Agent running** to start an agent on it. Search with ⌘K or
Ctrl+K and filter by priority. A task with a branch is finished by merging it on the Build screen.

![A task on the board](images/guide/board-task.png)

Click a card to open it. **Details** has the title, status, priority, person, role,
dependencies, description, subtasks and acceptance criteria. **Linked assets** ties assets to the
task, and **Agent** follows the agent's work.

## Design

![Design](images/guide/design.png)

The game design document, one page per subject, saved as Markdown in the game's `apollo/design/`.
Edit a page yourself, or use **Design the game with the agent**, **Write this page with the
agent** and **Plan tasks from the design**.

## Assistant

![A finished reply](images/guide/assistant.png)

Chats on the left, the conversation on the right. Pick a model (a chat model, or an outside agent
such as Claude Code or Codex) under the message box. A reply shows the steps taken and the files
made. **New chat** starts another one.

![An approval card](images/guide/assistant-approval.png)

Before an action that changes something, a card shows what is about to happen. Nothing runs until
you press **Approve**; **Deny** refuses it.

## Build

![Build](images/guide/build.png)

Open it with **Review** on a task. The agent worked on a branch in a copy of your game. Here you
see the acceptance criteria, the changed files and the diff, and then **Merge** or **Discard**.
**Run it** plays or tests the branch first. A criterion shows Passed only when a test on that
branch reported it for the code shown.

The copy is not a sandbox: an outside agent runs with your own rights.

## Play

![Play](images/guide/play.png)

Run your game or a task's branch and read its log. **Screenshot** takes a picture of the running
game; click a spot on it, write what is wrong, and the note becomes a task. A game with tests
also gets **Run tests**. A game with export presets (Godot) or a build script (web) can be
exported and its build played. **Let agents run this game without asking** removes the approval
card for runs of this project; installing packages still asks.

## Assets

![Asset library](images/guide/assets.png)

The project's asset library. Search, filter (exported, needs work, running, rights unknown, open
notes, waiting for you), sort, and switch between grid and list. The badges say how far an asset
was checked, what its licence allows and what it is doing.

### New asset

![New asset](images/guide/asset-new.png)

Name it, choose category and engine, write a brief, optionally add target, detail, style and a
reference picture, and pick how to make it.

### Batches

![Batches](images/guide/asset-batch.png)

Several assets with one look: one line each, with shared style, colours and materials. An agent
then makes them one after another with scripts run in Blender, without asking before each step.

### From this project

![Import from the project](images/guide/assets-from-project.png)

Lists model files already in the game's folder. Importing copies one into a new asset, leaves the
original in place and records its rights as unknown.

### From a marketplace

![Search a marketplace](images/guide/assets-marketplace.png)

Search for a model. Your search words are sent to that marketplace; nothing is downloaded until
you approve it on the asset's page.

## One asset

![An asset](images/guide/asset-view-full.png)

- **Versions** on the left. A revision is always a new version.
- **Result**: the 3D view (lit, clay, normals, UV, wireframe, size and camera angles), or a
  player or picture for other kinds. Below it: **Fix a spot**, **View on a phone** (AR through a
  QR code) and the raw source.
- **Waiting on your decision**: approve or reject a stage that waits.
- **Changes to make**: pin notes and ask the assistant to change the model.
- **Details** and **Stages**: what the asset is for, and what ran, with its tool and log.
- **Publish** copies an approved version into the game. **New version** and **Delete** are at the
  top.

The tabs under the result:

**Validation** (in the picture above): measurements on the file, and the engine's own import
check.

![Licence tab](images/guide/asset-tab-licence.png)

**Licence**: what Apollo knows about the rights. Unknown means nobody has checked; this is not
legal advice.

![History tab](images/guide/asset-tab-history.png)

**History**: each version with its date, size and check result.

![Provenance tab](images/guide/asset-tab-provenance.png)

**Provenance**: every file each stage made, which tool made it, and the settings used.

![Export tab](images/guide/asset-tab-export.png)

**Export**: the package for the engine, once the pipeline reaches that stage.

A sound has a player and audio checks instead of the 3D view:

![A sound asset](images/guide/asset-audio.png)

## Files

![Files](images/guide/files.png)

Browse source assets and the game's docs, manifests and screenshots. Other files are not served.

![File preview](images/guide/files-preview.png)

Click a file to read or view it.

## Reviews

![Reviews](images/guide/reviews.png)

Every pipeline stage waiting for your decision. Look at the asset first, then approve or reject.

![Approve dialog](images/guide/reviews-approve.png)

You can add a note. The run continues once nothing else waits.

## Runs

![Runs](images/guide/runs.png)

Pipeline runs and commands with status and time. They keep going if Apollo restarts. Heavy work
runs one at a time.

![One run](images/guide/run-view.png)

A run's log and the files it wrote.

![New run](images/guide/runs-new.png)

A form for each pipeline command (`python -m tools …`).

## Models & tools

![Engines](images/guide/tools-engines.png)

**Engines**: each tool or model Apollo can use, whether it runs on this machine, its licence, and
what this machine has.

![Downloads](images/guide/tools-downloads.png)

**Downloads**: models and packages you can install, with size and licence. One with licence limits
stays off until you read the terms and agree.

![Apps](images/guide/tools-apps.png)

**Apps**: other programs Apollo can connect to, and whether they are running.

## Settings

### Appearance

![Appearance](images/guide/settings-appearance.png)

Language, light or dark mode, colours, fonts and corner radius. They follow your account.

### Account

![Account](images/guide/settings-account.png)

Sign out or change your password.

### Users

![Users](images/guide/settings-users.png)

Add people, make them administrators, reset passwords or remove them.

### Audit log

![Audit log](images/guide/settings-audit.png)

Who did what, newest first.

### Projects

![Projects](images/guide/settings-project.png)

Create a new game (pick the engine), open a folder, import assets and choose where published
assets go.

### AI

![AI settings](images/guide/settings-ai.png)

Add model providers and outside agents; choose the default, title, advisor, fallback and review
models and a spend limit; switch memory, web research, planning and the team of specialists; add
MCP integrations.

### Agent

![Agent settings](images/guide/settings-agent.png)

Instructions every agent gets, the skills (how-to guides) agents may read, and what the assistant
remembers.

### Updates

![Updates](images/guide/settings-updates.png)

The installed version, and checking for a newer release.

### MCP

![MCP access](images/guide/settings-mcp.png)

Tokens that let other AI tools use Apollo. **Full control** lets such a tool do everything you
can without asking, including approving reviews, deleting and accepting licences.

### Automation

![Automation](images/guide/settings-automation.png)

Run actions on a schedule or from a webhook. Nobody is there to approve, so an automated
assistant can look things up but change nothing.

### System

![System](images/guide/settings-system.png)

Server-wide switches, such as the terminal. It has no sidebar entry; its address is
`/settings/system/`.
