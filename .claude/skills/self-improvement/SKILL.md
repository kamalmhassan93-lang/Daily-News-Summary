# Self-Improvement Skill – Complete Documentation

## Overview

The self-improvement skill captures learnings, errors, corrections, and feature requests to enable continuous improvement. It distinguishes itself from `self-healing` (active runtime recovery) by functioning as a passive accumulation and promotion layer for knowledge.

## Installation

Three installation methods are available:

```bash
gh skill install pskoett/pskoett-skills self-improvement
```

For CI-only execution:

```bash
gh skill install pskoett/pskoett-skills self-improvement-ci
```

Fallback using Agent Skills CLI:

```bash
npx skills add pskoett/pskoett-skills/skills/self-improvement
npx skills add pskoett/pskoett-skills/skills/self-improvement-ci
```

## Core Concepts

**Self-Improvement vs. Self-Healing**: Self-healing diagnoses, patches, and verifies fixes mid-task, filing entries to `.learnings/HEALS.md`. Self-improvement logs corrections, knowledge gaps, and feature requests, then promotes recurring patterns to permanent memory. Both share `.learnings/` but write to different files.

## Logging Format

### Learning Entry Structure

Learning entries append to `.learnings/LEARNINGS.md` with this format:

```markdown
## [LRN-YYYYMMDD-XXX] category

**Logged**: ISO-8601 timestamp
**Priority**: low | medium | high | critical
**Status**: pending
**Area**: frontend | backend | infra | tests | docs | config

### Summary
One-line description

### Details
Full context

### Suggested Action
Specific fix or improvement

### Metadata
- Source: conversation | error | user_feedback
- Related Files: path/to/file.ext
- Tags: tag1, tag2
- See Also: LRN-20250110-001
- Pattern-Key: simplify.dead_code | harden.input_validation
- Recurrence-Count: 1
- First-Seen: 2025-01-15
- Last-Seen: 2025-01-15
```

### Error Entry Structure

Error entries append to `.learnings/ERRORS.md`:

```markdown
## [ERR-YYYYMMDD-XXX] skill_or_command_name

**Logged**: ISO-8601 timestamp
**Priority**: high
**Status**: pending
**Area**: frontend | backend | infra | tests | docs | config

### Summary
Brief description of failure

### Error
```
Actual error message
```

### Context
- Command/operation attempted
- Input or parameters used
- Environment details

### Suggested Fix
Potential resolution

### Metadata
- Reproducible: yes | no | unknown
- Related Files: path/to/file.ext
- See Also: ERR-20250110-001
```

### Feature Request Entry Structure

Feature requests append to `.learnings/FEATURE_REQUESTS.md`:

```markdown
## [FEAT-YYYYMMDD-XXX] capability_name

**Logged**: ISO-8601 timestamp
**Priority**: medium
**Status**: pending
**Area**: frontend | backend | infra | tests | docs | config

### Requested Capability
What the user needed

### User Context
Why it was needed

### Complexity Estimate
simple | medium | complex

### Suggested Implementation
How this could be built

### Metadata
- Frequency: first_time | recurring
- Related Features: existing_feature_name
```

## ID Generation

Format follows `TYPE-YYYYMMDD-XXX`:
- TYPE: `LRN` (learning), `ERR` (error), `FEAT` (feature)
- YYYYMMDD: Current date
- XXX: Sequential number or random 3 characters

Examples: `LRN-20250115-001`, `ERR-20250115-A3F`, `FEAT-20250115-002`

## Resolution and Status Workflow

When an issue is fixed, update the entry by changing `**Status**: pending` to `**Status**: resolved` and adding:

```markdown
### Resolution
- **Resolved**: 2025-01-16T09:00:00Z
- **Commit/PR**: abc123 or #42
- **Notes**: Brief description of what was done
```

Other status values include `in_progress`, `wont_fix`, `promoted`, and `promoted_to_skill`.

## Promotion to Project Memory

Broadly applicable learnings should be promoted to permanent project memory when they:

- Apply across multiple files or features
- Represent knowledge any contributor should possess
- Prevent recurring mistakes
- Document project-specific conventions

### Promotion Targets

| Target | Purpose |
|--------|---------|
| `CLAUDE.md` | Project facts, conventions, gotchas for Claude interactions |
| `AGENTS.md` | Agent-specific workflows, tool usage patterns, automation |
| `.github/copilot-instructions.md` | Context and conventions for GitHub Copilot |

Promotion workflow: distill the learning into a concise rule, add it to the appropriate section, then update the original entry status to `promoted` with the target file name.

## Recurring Pattern Detection

When logging similar entries:

1. Search existing entries using `grep -r "keyword" .learnings/`
2. Link entries with `**See Also**` in Metadata
3. Bump priority if recurring
4. Consider systemic fixes for patterns indicating:
   - Missing documentation
   - Missing automation
   - Architectural problems

## Simplify & Harden Feed

The workflow ingests recurring patterns using stable `pattern_key` deduplication:

1. Read `simplify_and_harden.learning_loop.candidates` from task summaries
2. Search `.learnings/LEARNINGS.md` for existing entries with matching keys
3. If found: increment `Recurrence-Count` and update `Last-Seen`
4. If not found: create new entry with `Source: simplify-and-harden`

### Promotion Rule for Recurring Patterns

Promote patterns into agent context when ALL conditions are met:

- `Recurrence-Count >= 3`
- Seen across at least 2 distinct tasks
- Occurred within a 30-day window

## Periodic Review Workflow

Review `.learnings/` at natural breakpoints such as before major tasks, after feature completion, or weekly during active development.

Quick status checks:

```bash
grep -h "Status\*\*: pending" .learnings/*.md | wc -l
grep -B5 "Priority\*\*: high" .learnings/*.md | grep "^## \["
grep -l "Area\*\*: backend" .learnings/*.md
```

Review actions include resolving fixed items, promoting applicable learnings, linking related entries, and escalating recurring issues.

## Detection Triggers

Automatically log when noticing:

- **Corrections**: "No, that's not right...", "Actually...", "You're wrong...", "That's outdated..."
- **Feature Requests**: "Can you also...", "I wish you could...", "Is there a way to...", "Why can't you..."
- **Knowledge Gaps**: User provides unknown information, outdated documentation, API behavior differs from understanding
- **Errors**: Non-zero exit codes, exceptions, stack traces, unexpected output, timeouts

## Priority Guidelines

| Priority | Application |
|----------|-------------|
| `critical` | Blocks core functionality, data loss risk, security issue |
| `high` | Significant impact, affects common workflows, recurring issue |
| `medium` | Moderate impact, workaround exists |
| `low` | Minor inconvenience, edge case, nice-to-have |

## Area Tags

Categorize by codebase region: `frontend`, `backend`, `infra`, `tests`, `docs`, `config`

## Best Practices

1. Log immediately while context is fresh
2. Be specific so future agents understand quickly
3. Include reproduction steps for errors
4. Link related files to enable easier fixes
5. Suggest concrete fixes rather than generic investigation
6. Use consistent categories for filtering
7. Promote aggressively if broadly applicable
8. Review regularly to maintain stale learning value

## Gitignore Options

- **Keep local**: Add `.learnings/` to .gitignore
- **Track in repo**: Don't add to .gitignore for team-wide knowledge
- **Hybrid**: Track templates but ignore entries

## Hook Integration

Enable automatic reminders through agent hooks (opt-in configuration required).

### Claude Code Setup

Create `.claude/settings.json`:

```json
{
  "hooks": {
    "UserPromptSubmit": [{
      "hooks": [{
        "type": "command",
        "command": "${CLAUDE_PROJECT_DIR}/.claude/skills/self-improvement/scripts/activator.sh"
      }]
    }],
    "PostToolUse": [{
      "matcher": "Bash",
      "hooks": [{
        "type": "command",
        "command": "${CLAUDE_PROJECT_DIR}/.claude/skills/self-improvement/scripts/error-detector.sh"
      }]
    }]
  }
}
```

### Available Hook Scripts

| Script | Hook Type | Purpose |
|--------|-----------|---------|
| `scripts/activator.sh` | UserPromptSubmit | Reminds to evaluate learnings after tasks |
| `scripts/error-detector.sh` | PostToolUse | Parses error patterns and emits reminders |

## Automatic Skill Extraction

Extract reusable skills from learnings meeting extraction criteria:

| Criterion | Description |
|-----------|-------------|
| **Recurring** | 2+ related issues via See Also links |
| **Verified** | Status resolved with working fix |
| **Non-obvious** | Required actual debugging to discover |
| **Broadly applicable** | Useful across codebases, not project-specific |
| **User-flagged** | User explicitly requests skill creation |

Manual extraction requires creating `skills/<skill-name>/SKILL.md` with YAML frontmatter and following the Agent Skills specification.

Quality gates before extraction:

- Solution is tested and working
- Description is clear without original context
- Code examples are self-contained
- No project-specific hardcoded values
- Follows lowercase, hyphenated naming

## Multi-Agent Support

### Claude Code
**Activation**: Hooks via `.claude/settings.json`
**Detection**: Automatic via hook scripts

### Codex CLI
**Activation**: Hooks via `.codex/hooks.json` (experimental)
**Detection**: Automatic via hook scripts
**Fallback**: Add guidance to `AGENTS.md`

### GitHub Copilot
**Activation**: Instructions file (`.github/copilot-instructions.md`)
**Detection**: Manual review at session end
**Chat Integration**: Add prompts like "Log this to learnings" or "Create a skill from this solution"

## Setup Steps

1. Create `.learnings/` directory: `mkdir -p .learnings`
2. Copy file templates from `assets/` or create with headers
3. Configure hooks if using Claude Code or Codex CLI
4. Begin logging learnings, errors, and feature requests

---

**End of Documentation**
