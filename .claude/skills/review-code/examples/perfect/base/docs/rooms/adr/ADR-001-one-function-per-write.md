---
doc_type: adr
app: rooms
id: ADR-001
title: Bookings are written by one database function
kind: architecture
version: 1
status: approved
owner: Facilities lead (demo role)
---

# ADR-001 — Bookings are written by one database function

## Decision
Every booking is written by `book_slot`, which checks the slot and the limits in one transaction.

## Requirements served
- REQ-01 — `book_slot` writes the booking once.
