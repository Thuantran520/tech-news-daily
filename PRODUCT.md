# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Stack

Static HTML/CSS/JS frontend, Python backend for content generation

## Users

Business leaders tracking tech industry trends and competitor news. They use it to quickly catch up on essential information and market movements.

## Product Purpose

To automatically collect, translate, and summarize global and local tech news and YouTube videos, presenting them in an easily digestible, bilingual format.

## Positioning

AI-powered bilingual summaries and clustering delivered through a fast, zero-maintenance, free-to-host static site.

## Operating Context

Users read this on mobile or desktop, likely during morning routines or quick breaks. The backend updates the static content 3 times a day via GitHub Actions.

## Capabilities and Constraints

- Must remain a static site hosted on GitHub Pages.
- Must preserve bilingual AI summaries and YouTube translations.
- Powered by Gemini AI for summarization and news clustering.
- The UI must remain fast and client-side only (no live backend database).

## Brand Commitments

- Retain key aesthetic elements like Neon loading and Glassmorphism, while remaining open to broader architecture or design style improvements.

## Evidence on Hand

- Existing Python backend scripts (`fetch_news.py`, `quantum_nlp_engine.py`, etc.) for content aggregation and generation.
- Existing frontend structure (`index.html`, `dashboard.html`, `css/`, `js/`).

## Product Principles

- **Efficiency for the reader:** Aggressive, high-signal AI summaries designed for busy leaders.
- **Zero-maintenance delivery:** Pure static hosting with automated build pipelines.
- **Bilingual parity:** Seamless, instant switching between English and Vietnamese.
