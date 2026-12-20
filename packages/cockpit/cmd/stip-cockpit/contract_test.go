package main

import (
	"encoding/json"
	"fmt"
	"os"
	"path/filepath"
	"strings"
	"testing"

	"github.com/charmbracelet/lipgloss"
	"github.com/muesli/termenv"
)

// shEngine is a fake engine in sh: `status --json` prints status.json, any
// other command is logged in calls and fails when the file `fail` exists.
const shEngine = `here=$(dirname "$0")
if [ "$1" = status ]; then cat "$here/status.json"; exit 0; fi
echo "$*" >> "$here/calls"
if [ -f "$here/fail" ]; then echo "the engine says no"; exit 2; fi
echo done
`

// contractFixture is a cockpit open on the contract of draft alpha, whose
// contract.md holds the given lines.
func contractFixture(t *testing.T, lines []string, extra map[string]any) (model, string) {
	t.Helper()
	dir := t.TempDir()
	contract := filepath.Join(dir, "contract.md")
	if err := os.WriteFile(contract, []byte(strings.Join(lines, "\n")+"\n"), 0o644); err != nil {
		t.Fatal(err)
	}
	draft := map[string]any{"id": "alpha", "title": "answer alpha", "questions": []string{}, "contract_path": contract,
		"tests_path": filepath.Join(dir, "tests"), "criteria": []map[string]any{
			{"id": "AC-1", "text": "returns 42", "title": "The answer", "steps": []string{"Call it."}, "expect": []string{"42."}, "tests": []string{"test_ac1"}},
			{"id": "AC-2", "text": "still 42"}}}
	for k, v := range extra {
		draft[k] = v
	}
	status := map[string]any{"schema_version": 1, "engine": "3.0.0-preview", "project": "lab", "root": dir, "base": "dev",
		"run": map[string]any{"state": "idle", "label": "no run yet"}, "specs": []any{}, "drafts": []any{draft},
		"needs_you": []any{map[string]any{"kind": "approve", "id": "alpha", "text": "2 AC", "commands": []string{"approve alpha"}}}}
	raw, _ := json.Marshal(status)
	_ = os.WriteFile(filepath.Join(dir, "status.json"), raw, 0o644)
	engine := filepath.Join(dir, "engine.sh")
	_ = os.WriteFile(engine, []byte(shEngine), 0o755)
	eng := Engine{Python: "sh", Path: engine, Root: dir}
	mod, err := eng.Status()
	if err != nil {
		t.Fatal(err)
	}
	m := newModel(eng)
	m.m, m.w, m.h = mod, 120, 30
	old := replaying
	replaying = true
	t.Cleanup(func() { replaying = old })
	return m.replay(parseKeys("c")), dir
}

func calls(dir string) string {
	raw, _ := os.ReadFile(filepath.Join(dir, "calls"))
	return strings.TrimSpace(string(raw))
}

func numbered(n int) []string {
	lines := make([]string, n)
	for i := range lines {
		lines[i] = fmt.Sprintf("- line %d of the contract", i+1)
	}
	return lines
}

var aRevision = map[string]any{"n": 1, "cost_usd": 0.42, "seconds": 120, "changes": 2,
	"tokens": map[string]any{"in": 38000, "out": 6000, "cache": 31000},
	"diff": []map[string]string{{"op": " ", "text": "# alpha"}, {"op": "-", "text": "- AC-1: old"}, {"op": "+", "text": "- AC-1: new"},
		{"op": " ", "text": ""}, {"op": " ", "text": "- AC-2: same"}, {"op": "+", "text": "- AC-3: added"}}}

func TestASavedCommentKeepsTheContractOpenAndTheCursorOnItsLine(t *testing.T) {
	m, dir := contractFixture(t, numbered(8), nil)
	m = m.replay(parseKeys("down,down,c,too vague,enter"))
	if got := calls(dir); got != "comment alpha --line 3 too vague" {
		t.Fatalf("ran %q", got)
	}
	if m.scr != scrSpec || m.spec.cur != 2 {
		t.Fatalf("after a comment: screen %d, cursor on line %d", m.scr, m.spec.cur+1)
	}
}

func TestAFailedRevisionStaysOnTheWaitScreenAndComesBackToTheContract(t *testing.T) {
	m, dir := contractFixture(t, numbered(8), map[string]any{"comments": []map[string]any{{"id": "c1", "line": 2, "text": "why?", "state": "open"}}})
	_ = os.WriteFile(filepath.Join(dir, "fail"), nil, 0o644)
	m = m.replay(parseKeys("s"))
	view := ansiRE.ReplaceAllString(m.View(), "")
	for _, want := range []string{"The revision of alpha failed", "the engine says no", "Your comments are kept and the draft is unchanged"} {
		if !strings.Contains(view, want) {
			t.Errorf("the wait screen lacks %q:\n%s", want, view)
		}
	}
	if m = m.replay(parseKeys("enter")); m.scr != scrSpec {
		t.Fatalf("enter should come back to the contract, got screen %d", m.scr)
	}
}

func TestAFailedCommentShowsTheEnginesWords(t *testing.T) {
	m, dir := contractFixture(t, numbered(8), nil)
	_ = os.WriteFile(filepath.Join(dir, "fail"), nil, 0o644)
	m = m.replay(parseKeys("c,x,enter"))
	if view := ansiRE.ReplaceAllString(m.View(), ""); m.scr != scrWait || !strings.Contains(view, "the engine says no") {
		t.Fatalf("an engine that rejects comment should show its error on the wait screen:\n%s", view)
	}
}

func TestTheRevisedViewApprovesOnlyOnceTheDiffWasReadToTheEnd(t *testing.T) {
	rev := map[string]any{"n": 1, "changes": 1, "diff": []map[string]string{{"op": "+", "text": "- AC-1: new"}}}
	diff := rev["diff"].([]map[string]string)
	for _, l := range numbered(80) {
		diff = append(diff, map[string]string{"op": " ", "text": l})
	}
	rev["diff"] = diff
	m, dir := contractFixture(t, numbered(80), map[string]any{"revision": rev})
	m = m.replay(parseKeys("a"))
	if calls(dir) != "" || !strings.Contains(m.note, "read the diff to the end") {
		t.Fatalf("approved an unread diff: ran %q, note %q", calls(dir), m.note)
	}
	if view := ansiRE.ReplaceAllString(m.View(), ""); !strings.Contains(view, "more lines, unchanged") {
		t.Errorf("the diff should say the lines below are unchanged:\n%s", view)
	}
	m.replay(parseKeys("G,a"))
	if calls(dir) != "approve alpha" {
		t.Fatalf("ran %q", calls(dir))
	}
}

func TestNextChangeAndCommentsOnTheRevisedView(t *testing.T) {
	m, dir := contractFixture(t, []string{"# alpha", "- AC-1: new", "", "- AC-2: same", "- AC-3: added"}, map[string]any{"revision": aRevision})
	sp := m.spec
	if len(sp.hunks) != 2 || sp.cur != 0 {
		t.Fatalf("hunks %v, cursor %d", sp.hunks, sp.cur)
	}
	m = m.replay(parseKeys("n"))
	if sp.cur != 1 {
		t.Fatalf("n should reach the first change, cursor on %d", sp.cur)
	}
	m = m.replay(parseKeys("c")) // a removed line is not in contract.md
	if m.ask != nil || !strings.Contains(m.note, "removed") {
		t.Fatalf("c on a removed line: ask %v, note %q", m.ask, m.note)
	}
	m = m.replay(parseKeys("n"))
	if sp.cur != 5 {
		t.Fatalf("n should reach the second change, cursor on %d", sp.cur)
	}
	m = m.replay(parseKeys("c,why,enter,n")) // the added AC-3 is line 5 of contract.md
	if got := calls(dir); got != "comment alpha --line 5 why" {
		t.Fatalf("ran %q", got)
	}
	if sp.cur != 1 {
		t.Fatalf("n after the last change should go back to the first, cursor on %d", sp.cur)
	}
	view := ansiRE.ReplaceAllString(m.View(), "")
	for _, want := range []string{"2 changes", "+ AC-1", "fails today, as it must", "  AC-2", "$0.42"} {
		if !strings.Contains(view, want) {
			t.Errorf("the revised view lacks %q:\n%s", want, view)
		}
	}
}

func TestUndoWithoutARevisionSaysSoAndRunsNothing(t *testing.T) {
	m, dir := contractFixture(t, numbered(3), nil)
	m = m.replay(parseKeys("u"))
	if calls(dir) != "" || !strings.Contains(m.note, "Nothing to undo") {
		t.Fatalf("ran %q, note %q", calls(dir), m.note)
	}
}

func TestTheCursorStaysOnScreenInALongContractAtAnySize(t *testing.T) {
	long := append(numbered(60), strings.Repeat("a very long line that wraps ", 12))
	for _, extra := range []map[string]any{nil, {"revision": aRevision},
		{"comments": []map[string]any{{"id": "c1", "line": 999, "text": strings.Repeat("long comment ", 30), "state": "open"}}}} {
		for _, size := range [][2]int{{80, 24}, {100, 30}, {200, 60}} {
			m, _ := contractFixture(t, long, extra)
			m.w, m.h = size[0], size[1]
			for _, keys := range []string{"down", "pgdown", "pgdown", "c", "esc", "G", "up", "pgup", "g", "tab", "down", "G", "h"} {
				m = m.replay(parseKeys(keys))
				sp := m.spec
				if sp.cur < len(sp.spans) {
					// a line taller than the pane shows its end after G, so some row of it is on screen
					if a, b := sp.spans[sp.cur][0], sp.spans[sp.cur][1]; b <= sp.left.offset || a >= sp.left.offset+sp.left.inner() {
						t.Fatalf("%v after %q: the cursor's rows %d-%d are off screen (offset %d, %d rows)", size, keys, a, b, sp.left.offset, sp.left.inner())
					}
				}
				for i, l := range strings.Split(ansiRE.ReplaceAllString(m.View(), ""), "\n") {
					if n := len([]rune(l)); n > size[0] {
						t.Fatalf("%v after %q: row %d is %d cells wide", size, keys, i, n)
					}
				}
			}
		}
	}
}

func TestTheSelectionBackgroundRunsThroughTheColoursOfARow(t *testing.T) {
	lipgloss.SetColorProfile(termenv.TrueColor)
	t.Cleanup(func() { lipgloss.SetColorProfile(termenv.Ascii) })
	row := selRow(sRed.Render("− ")+sRed.Render("gone"), 12)
	const bg = "\x1b[48;2;36;36;36m"
	if lipgloss.Width(row) != 12 || !strings.HasPrefix(row, bg) || strings.Count(row, bg) != 3 || !strings.HasSuffix(row, "\x1b[0m") {
		t.Fatalf("got %q", row)
	}
}

// A comment is free text: one that starts with a dash must reach the engine
// as text, not as an option, so it goes after the end-of-options marker.
func TestACommentStartingWithADashIsSentAsTextNotAsAnOption(t *testing.T) {
	for text, want := range map[string]string{
		"-1 is wrong":    "comment alpha --line 1 -- -1 is wrong",
		"--undo":         "comment alpha --line 1 -- --undo",
		"fine - as said": "comment alpha --line 1 fine - as said",
	} {
		m, dir := contractFixture(t, numbered(3), nil)
		m.replay(parseKeys("c," + text + ",enter"))
		if got := calls(dir); got != want {
			t.Errorf("comment %q ran %q, want %q", text, got, want)
		}
	}
}
