# Business Case — Fraud Investigation Copilot

**Business Case ID:** AAIE_AGT_007_INS
**Domain:** Insurance — Fraud Investigation

## 1. Problem

An insurer's fraud team reviews flagged claims manually: pulling prior-claim
history, checking for shared entities across claims, reading free-text
narratives, and deciding whether to refer a claim to the Special Investigation
Unit (SIU) or clear it. This is slow and inconsistent across investigators, and
a single flagged claim can require several separate lookups before a decision
is reachable.

A copilot that gathers fraud signals, analyzes cross-entity and cross-claim
links, summarizes the evidence, and drafts a referral or clearance
recommendation reduces the manual lookup burden and gives every investigator a
consistent starting point. Because an investigation can span more than one
sitting, the copilot must carry context across a multi-turn, potentially
multi-session review rather than restarting from nothing each time an
investigator reopens a case.

## 2. Actors

| Actor | Role in the workflow |
|---|---|
| Fraud investigator | Opens a flagged claim, reviews the copilot's findings, makes the referral/clearance decision. |
| Supervisor agent (system) | Routes the flagged claim through specialized worker agents based on claim state. |
| Signal-collection worker (system) | Gathers fraud signals for the claim (claim history, applicable fraud rules). |
| Network-analysis worker (system) | Checks for shared entities/links across prior claims. |
| Evidence-summary worker (system) | Summarizes collected signals and links into a case narrative. |
| Referral worker (system) | Drafts the referral (SIU) or clearance recommendation. |
| Special Investigation Unit (SIU) | Receives referred claims for further human investigation; outside this project's scope beyond being the referral destination. |

## 3. Scope

In scope: a synthetic-data LangGraph multi-agent system that triages a single
flagged claim at a time, backed by a custom MCP tool server, engineered
context, tiered memory, and an agentic-RAG fraud-typology lookup — as detailed
in `docs/ref_doc.md` Sections 6.1–6.2. No real claimant, entity, or claim data
is used anywhere in this project (Synthetic-Data Rule, `docs/ref_doc.md`
Section 3.4; NFR-05); all `sample_claims/` fixtures are generated for this
project and contain no PII belonging to a real person, and no PII is ever
written to logs or evidence artifacts in plaintext.

Out of scope: real SIU-system connectivity, any adverse action taken against a
real person, production deployment, authentication, and front-end polish — see
`docs/ref_doc.md` Section 6.2.

## 4. Success Metrics

- Every flagged claim submitted to the graph reaches a terminal state (referral
  or clearance) without manual intervention, or fails with an explicit,
  logged reason (self-healing loop, AC-12).
- A paused investigation resumes from checkpoint with state intact (AC-05).
- A fact established in one session (e.g. "claimant flagged for prior
  overlapping claim") is recalled correctly in a later session without being
  re-derived (AC-06, AC-07).
- The agent invokes the agentic-RAG fraud-typology lookup only when the claim
  under review calls for it, not unconditionally on every claim (AC-11) — i.e.,
  retrieval is decided in-loop, not a fixed pipeline step.
- The signal-collection worker invokes the MCP server's tools as a normal part
  of every claim investigation, with at least one such invocation captured in
  a committed transcript (AC-09, AC-10) — unlike the RAG lookup, MCP tool use
  is not expected to be conditional.
- Every Acceptance Criterion (AC-01–AC-12) has at least one committed test or
  evidence artifact referencing its identifier (AC-Traceability Rule).
