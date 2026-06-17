#!/bin/bash
# Self-Improvement Error Detector Hook
# Triggers on PostToolUse (Bash) to detect errors and emit logging reminders
# Returns JSON with additionalContext so Claude Code surfaces it to the model

set -e

# Read the tool result payload from stdin
INPUT=$(cat)

# Extract exit code and output depending on agent payload structure
# Claude Code: {"tool_name": "Bash", "tool_input": {...}, "tool_response": {"output": "...", "exit_code": N}}
EXIT_CODE=$(echo "$INPUT" | python3 -c "
import json, sys
data = json.load(sys.stdin)
resp = data.get('tool_response', {})
print(resp.get('exit_code', resp.get('exitCode', 0)))
" 2>/dev/null || echo "0")

OUTPUT=$(echo "$INPUT" | python3 -c "
import json, sys
data = json.load(sys.stdin)
resp = data.get('tool_response', {})
print(resp.get('output', resp.get('stdout', '')))
" 2>/dev/null || echo "")

# Error pattern detection
ERROR_DETECTED=false
ERROR_HINT=""

if [ "$EXIT_CODE" != "0" ] && [ "$EXIT_CODE" != "" ]; then
  ERROR_DETECTED=true
  ERROR_HINT="Non-zero exit code: $EXIT_CODE"
fi

if echo "$OUTPUT" | grep -qiE "(error:|exception:|traceback|command not found|permission denied|no such file|fatal:|failed to|cannot|could not)"; then
  ERROR_DETECTED=true
  MATCH=$(echo "$OUTPUT" | grep -iEm1 "(error:|exception:|traceback|command not found|permission denied|no such file|fatal:|failed to|cannot|could not)" | head -c 120)
  ERROR_HINT="${ERROR_HINT:+$ERROR_HINT; }Pattern match: $MATCH"
fi

if [ "$ERROR_DETECTED" = "true" ]; then
  # Return JSON additionalContext — plain stdout is NOT shown to the model in PostToolUse hooks
  python3 -c "
import json
hint = '''$ERROR_HINT'''
msg = {
  'hookSpecificOutput': {
    'additionalContext': (
      'An error was detected in the last Bash command. '
      'If this was unexpected or required debugging to resolve, '
      'log it to .learnings/ERRORS.md using the format [ERR-YYYYMMDD-XXX]. '
      'Hint: ' + hint
    )
  }
}
print(json.dumps(msg))
"
fi
