# peat-db-tools

Tools for working with [Peat-DBase](https://gitlab.com/jormelton/peat-dbase)

Each tool is its own uv project (`pyproject.toml`, `uv.lock`) with ruff and pytest.

## Tools

- [labeler/](labeler/) — map page and Lambda function for labeling cells of a
  7.5 arcsecond grid as peat / not peat, saved to a Google Sheet.
- [peat-db-map-v1/](peat-db-map-v1/) — PeatDB interactive map on Peat-DBase 1.0, with the overture tool and shared clustering code.
- [peat-db-map-v2/](peat-db-map-v2/) — PeatDB interactive map on the Peat-DBase develop release.

## Setup

1. Install [uv](https://docs.astral.sh/uv/getting-started/installation/), then
   run `uv sync` inside each tool's directory to create its virtualenv.
2. Install [Node.js](https://nodejs.org/), then run `npm install` in the repo root to install
   [Prettier](https://prettier.io/) (pinned in `package.json`) for the HTML,
   CSS, and JavaScript.

## Make

Each tool's `Makefile` has `lint` (`ruff format` and `ruff check` over Python, `prettier` over HTML, CSS, and JavaScript), `test` (pytest), and its own build and deploy targets. Run them from inside the tool's directory (e.g. `cd labeler && make deploy`). A tool's settings live in `TOOL/local.env` (copy from `TOOL/local.env.example`).
