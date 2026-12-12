# Product

<!-- impeccable:product-schema 1 -->

## Platform

adaptive

## Users

Techlingo primarily serves curious beginners learning technical subjects on a phone, while also supporting tablet and web study. Learners need a clear mental model before practicing with progressively harder quiz levels. Course authors need an auditable way to generate, review, override, and publish those explanations.

## Product Purpose

Techlingo turns grounded course sources into a structured learning path: short explanations establish understanding, then three quiz levels build and test mastery. Success means learners can understand the mechanism before they are asked to recall or apply it, without making the pre-quiz reading feel like a second course.

## Positioning

The concept graph is the shared atom across guides, questions, progression, review, and telemetry. Generated learning material is source-grounded, typed, validated, and importable rather than being an arbitrary page or an opaque HTML response.

## Operating Context

Course workspaces contain source documents, a curriculum, a concept graph, exercise banks, generated learning guides, and deterministic bundles. Techlingo Apps import those bundles while preserving learner progress. Non-code media is published separately to self-hosted MinIO.

## Capabilities and Constraints

- One optional learning guide may be attached to a base lesson and reused across Levels 1–3.
- Guides auto-open once before Level 1, remain skippable, and never gate mastery or quiz access.
- Canonical guide content is typed JSON; learner HTML is a deterministic rendering and fallback.
- Generated content cannot execute arbitrary JavaScript, shaders, Mermaid source, or Manim Python.
- Interactive 3D and curated Manim animations require complete static, reduced-motion, and offline fallbacks.
- Existing `materials-v1` importers remain supported while `materials-v2` rolls out per course.

## Brand Commitments

The name is Techlingo. Guide surfaces inherit the Techlingo app's runtime design tokens, typography, light/dark behavior, and interaction conventions rather than creating a separate visual identity.

## Evidence on Hand

The repository contains an AI‑901 course workspace, concept graph, three-level compiler, two `materials-v1` lesson builds, app handoff specifications, and deterministic import fixtures. It does not contain the production Techlingo mobile app or fabricated learner outcomes.

## Product Principles

- Explain the mental model before testing recall.
- Keep guides short, optional, and available at the moment of need.
- Make every generated claim traceable and every executable behavior app-owned.
- Preserve stable identities and learner progress across regeneration.
- Prefer meaningful diagrams and interactions over decorative media.

## Accessibility & Inclusion

Guides must work with keyboard, touch, screen readers, reduced motion, high contrast, captions/transcripts, static 3D fallbacks, narrow phone widths, and course locales including RTL rendering where applicable.
