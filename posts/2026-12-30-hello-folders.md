---
title: Hello, folders
date: 2026-12-30
description: salnikov.no, rebuilt as a computer desktop — seven folders for everything I build, maintain, write, present, experiment with, post and have worked on.
tags: meta, salnikov.no
---

This site is a desktop now. Not a metaphor stretched over a landing page — an actual filing system:

- **builds/** — products that are live
- **maintains/** — open source I keep alive
- **writes/** — the books
- **presents/** — talks, on a map
- **experiments/** — the lab bench
- **posts/** — you are here
- **works/** — the CV

## Why folders

A personal site usually answers one question: *who is this person?* Folders answer a better one: *where does this thing live?* Every project gets a card, every card links to its source, and the whole tree is readable by humans and agents alike — semantic HTML, JSON-LD, `llms.txt`, machine-readable data under `/data/`, and WebMCP tools for browser agents.

> Tools, not clicks — including on this site. Search it, list its sections, or ask where I have presented, without scraping a single page.

## Writing a post

Posts are Markdown files in `posts/`. Drop one in, run `python3 build.py`, and the HTML page, RSS entry and sitemap line appear. No framework, no `node_modules`, no build service.

```text
posts/2026-12-30-hello-folders.md  ->  /posts/hello-folders/
```
