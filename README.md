# Market Research AI Agent

An AI engineering practice project for automated market research.

## Phase 1
Python project setup, configuration, logging and testing.

## Requirements
Python 3.13+

## Setup
python -m venv .venv
python -m pip install -e ".[dev]"

## Run
python -m market_research.main

## Tests
python -m pytest -v

## Quality
python -m ruff check .
python -m ruff format --check .