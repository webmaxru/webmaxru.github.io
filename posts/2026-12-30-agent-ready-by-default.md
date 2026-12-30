---
title: Agent-ready by default
date: 2026-12-30
description: What this site does so agents can read it without scraping — semantic HTML, JSON-LD, llms.txt, data/*.json and WebMCP tools.
tags: webmcp, agents, seo
---

Most sites make agents scrape. This one hands them the filing cabinet keys:

1. **Semantic HTML first.** Landmarks, headings, lists and links that mean what they say. Everything works with JavaScript off.
2. **Structured data.** `Person`, `WebSite`, `ItemList` and `Blog` JSON-LD on the pages they describe.
3. **`llms.txt` and `/data/*.json`.** The same cards you see, as data an agent can cite.
4. **WebMCP tools.** A declarative search form, plus imperative tools — `search_site`, `list_sections`, `get_sessions` — registered when the browser supports them.

None of this is a separate "agent version" of the site. It is one site, published in layers: pixels for people, structure for crawlers, tools for agents.

That is the whole argument of [Tools, Not Clicks](https://webmcp.salnikov.no), applied to the author's own homepage.
