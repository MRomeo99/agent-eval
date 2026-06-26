# ADR 002 — Evidence.dev over Streamlit for Quality Dashboard

**Status:** Accepted  
**Date:** 2026-06-26

## Context

The project needed a dashboard to visualize longitudinal quality trends from DuckDB.
The dashboard is read-only: time-series line charts, tables of worst-performing clients,
regression alerts. No interactive user input or ML model calls needed.

## Decision

**Evidence.dev** — a markdown-based static analytics framework that queries DuckDB
directly and renders beautiful charts with zero Python UI code.

## Rationale

| Criterion | Evidence.dev | Streamlit |
|---|---|---|
| DuckDB native query | Yes (SQL in markdown) | Via `duckdb` library |
| Python UI code required | No | Yes |
| Portfolio variety | High (vs beacon-lakehouse Dagster) | Low (common in AI portfolios) |
| Static output | Yes (deployable to CDN) | No (requires live Python process) |
| Chart quality | Excellent (Vega-Lite) | Good |
| Multi-page routing | Built-in (`pages/`) | `st.sidebar` workaround |
| CI-friendly | Yes (can build static bundle) | No |

Streamlit requires Python widget code for what is purely a SQL → chart problem.
Evidence.dev keeps the dashboard in the data engineering mindset (SQL transforms → views).

## Consequences

**Positive:**
- Dashboard pages are SQL + markdown — readable without Python knowledge.
- Static output can be deployed to Netlify/Vercel without a Python runtime.
- Demonstrates tool variety in portfolio vs beacon-lakehouse.

**Negative:**
- Less flexible for highly interactive use cases (filters, parameter inputs).
- Requires Node.js/npm for the dev server (minor dependency addition).

## Swap Path to Production

Any BI tool with a DuckDB connector works: Metabase, Lightdash, Apache Superset.
For Snowflake migration: change `dbt_project.yml` target and `dashboard/sources/duckdb.yaml` to
point to a Snowflake source — Evidence.dev supports multiple connector types.
