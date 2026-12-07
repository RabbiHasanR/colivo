# Colivo

Spec-driven and test-driven. Specs live in `specs/`; each roadmap phase gets
`specs/<date>-<slug>/` written by `/feature-spec`, then is built group by
group with `/tdd`.

Every screen follows its design in `colivo-design/` (`web/` for the web,
`mobile/` for the Flutter app): layout, cards, colours, spacing and words.
The design is the target, not a suggestion. Any difference (a field the
phase can't have yet, a changed word, an extra control) is asked about
first, then recorded in the phase's `requirements.md → Screens`. Choices
already made: the product is called "Colivo", not "Mess Manager".

Database design is always discussed with the user before it is written
(`/feature-spec` Gate 0). The living schema is `specs/data-model.md`.

`CHANGELOG.md` is kept by `/changelog`. Run it before merging any branch, and
at the end of any session that committed straight to `main`. Remind the user
if they are about to merge without it.

## Code design: KISS first, DRY where it stays simple

- **KISS wins.** Write the plainest code that does the job: straight-line
  functions, plain data, clear names. No base classes, option flags, config
  or layers for a case that doesn't exist yet.
- **DRY for knowledge, not look-alike lines.** Extract when the same rule
  must change in two places together: a business rule, a message, a shared
  piece of UI (as `ui/form-card.gts` and `auth/code-step.gts`). Code that
  only looks alike but can change for different reasons stays separate.
- **Rule of three.** A second copy is fine; extract on the third. A
  business rule or calculation is never copied: it lives once, in
  `service.py` or `utils/`.
- **The shared version must be simpler than the copies.** If a helper needs
  flags, modes or many parameters to serve each caller, keep the copies.
- **Tests read on their own.** Each test shows its GIVEN / WHEN / THEN in
  place; small setup helpers are fine, layers of them are not.

This applies to new code and to code a change touches. Code written before
27 Nov 2026 is brought in line later: see
[roadmap.md → Clean-up backlog](specs/roadmap.md#clean-up-backlog).

Testing rules (always follow; workflow and per-part details are linked from it):

@specs/testing.md
