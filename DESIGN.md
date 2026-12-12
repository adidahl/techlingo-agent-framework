---
name: Techlingo
description: Visual learning that turns technical concepts into short, guided stories.
colors:
  ink: "#111318"
  muted: "#5f646e"
  canvas: "#eef0f3"
  surface: "#ffffff"
  soft: "#f4f5f7"
  line: "#d9dce2"
  action: "#4f46e5"
  on-action: "#ffffff"
typography:
  display:
    fontFamily: "system-ui, -apple-system, BlinkMacSystemFont, Segoe UI, sans-serif"
    fontSize: "clamp(2.5rem, 9vw, 6rem)"
    fontWeight: 760
    lineHeight: 0.96
    letterSpacing: "-0.035em"
  body:
    fontFamily: "system-ui, -apple-system, BlinkMacSystemFont, Segoe UI, sans-serif"
    fontSize: "clamp(1rem, 2vw, 1.2rem)"
    fontWeight: 430
    lineHeight: 1.6
rounded:
  control: "10px"
  surface: "16px"
spacing:
  compact: "8px"
  normal: "16px"
  generous: "32px"
components:
  button-primary:
    backgroundColor: "{colors.action}"
    textColor: "{colors.on-action}"
    rounded: "{rounded.control}"
    padding: "12px 18px"
---

# Design System: Techlingo

## Overview

**Creative North Star: “The Visual Lesson Deck”**

Techlingo explains before it tests. Learning guides feel like a carefully presented keynote: one idea per viewport, large explanatory visuals, direct language, and obvious forward movement. The interface stays quiet so the concept can become the spectacle. It must never collapse back into a long document made of repeated cards.

## Colors

The guide surface is neutral and content-led. One indigo action color marks progress, focus, and primary controls; diagrams may use small semantic accents when relationships require distinction.

## Typography

System sans-serif type keeps guides native, fast, and highly legible. Display text is large and compact; explanations use generous line-height and never exceed 70 characters per line.

## Layout

Learner guides are paged decks. Every chapter occupies the reader viewport and may scroll internally only when accessibility text scaling demands it. Phone layouts stack the visual and explanation; tablet and desktop use asymmetric two-column compositions. Visuals fill the available stage instead of sitting inside small cards.

## Elevation & Depth

The system is flat by default. The preview device may use one ambient shadow to separate it from Guide Studio; lesson content uses spacing, scale, and tonal surfaces rather than stacked shadows.

## Shapes

Controls use 10px corners and media stages use 16px corners. Pills are reserved for compact status or pagination controls. Diagram nodes use geometry appropriate to the concept instead of a universal rounded card.

## Components

### Navigation

Guide navigation is persistent and thumb-reachable. Back and Next are explicit, arrow keys work on desktop, and every chapter exposes its position in the lesson.

### Visual stages

A visual stage is a full compositional region for SVG, Three.js, animation, or an editorial media slot. It always has a meaningful static fallback and must remain legible at 320px.

## Do's and Don'ts

### Do:

- **Do** teach one idea per chapter with a large title, explanation, and visual evidence.
- **Do** preserve readable fallbacks for every interactive or animated block.
- **Do** let phone users swipe while keeping explicit controls available.

### Don't:

- **Don't** present a guide as a long stack of same-size information cards.
- **Don't** use generic process language such as “Build the mental model” as learner-facing copy.
- **Don't** make color the main source of hierarchy or meaning.
