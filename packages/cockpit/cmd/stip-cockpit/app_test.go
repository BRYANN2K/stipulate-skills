package main

import (
	"os"
	"path/filepath"
	"strings"
	"testing"

	tea "github.com/charmbracelet/bubbletea"
)

const status = `{
 "schema_version": 1, "engine": "3.0.0-preview", "project": "lab", "root": "/tmp/lab", "base": "dev",
 "run": {"state": "idle", "label": "no run yet"},
 "specs": [
  {"id": "alpha", "title": "answer alpha", "status": "parked", "glyph": "‖", "label": "parked", "colour": "orange",
   "question": "Return 42 or 43?", "criteria": [{"id": "AC-1", "text": "returns 42", "ok": false, "known": true}],
   "total": 1, "attempts": 1, "max_attempts": 4},
  {"id": "beta", "title": "answer beta", "status": "pr", "glyph": "◆", "label": "PR", "colour": "cyan", "proven": true,
   "pr": ".stip/state/beta/PR.md", "pr_label": "PR.md", "criteria": [{"id": "AC-1", "text": "returns 42", "ok": true, "known": true}],
   "passing": 1, "total": 1, "try": {"command": "python3 -c pass", "scenarios": ["it runs"]},
   "history": [{"at": "2026-12-19T10:00:00", "event": "draft pr"}]}
 ],
 "drafts": [{"id": "gamma", "title": "answer gamma", "questions": [], "criteria": [{"id": "AC-1", "text": "returns 42"}],
   "inputs": ["DESIGN.md#answer-screen"], "contract_path": "CONTRACT", "tests_path": "TESTS"}],
 "needs_you": [
  {"kind": "question", "id": "alpha", "text": "Return 42 or 43?", "commands": ["answer alpha \"<your answer>\""]},
  {"kind": "review", "id": "beta", "text": "PR.md · 1/1 AC", "commands": ["accept beta"]},
  {"kind": "approve", "id": "gamma", "text": "1 AC", "commands": ["approve gamma"]}
 ],
 "progress": 0.5, "merged_progress": 0, "passing": 1, "total": 2, "merged": 0, "count": 2, "cost": 0.12, "events": []
}`

// fixture builds a cockpit on the model above, with gamma's contract and
// tests on disk, and records the engine commands it would run.
func fixture(t *testing.T, contractLines int) (*app, *[][]string) {
	t.Helper()
	dir := t.TempDir()
	contract := filepath.Join(dir, "contract.md")
	lines := make([]string, contractLines)
	for i := range lines {
		lines[i] = "line of the contract"
	}
	if err := os.WriteFile(contract, []byte(strings.Join(lines, "\n")), 0o644); err != nil {
		t.Fatal(err)
	}
	tests := filepath.Join(dir, "tests")
	_ = os.MkdirAll(tests, 0o755)
	_ = os.WriteFile(filepath.Join(tests, "gamma_test.py"), []byte("assert True\n"), 0o644)
	raw := strings.NewReplacer(`"CONTRACT"`, `"`+contract+`"`, `"TESTS"`, `"`+tests+`"`).Replace(status)
	m, err := parseModel([]byte(raw))
	if err != nil {
		t.Fatal(err)
	}
	a := newApp(Engine{Python: "python3", Path: "/x/stip.py", Root: dir})
	a.m, a.w, a.h = m, 120, 30
	ran := &[][]string{}
	a.run = func(args ...string) tea.Cmd { *ran = append(*ran, args); return nil }
	a.exec = func(string, *execCmd) tea.Cmd { return nil }
	return a, ran
}

func press(a *app, keys ...string) {
	for _, k := range keys {
		var msg tea.KeyMsg
		switch k {
		case "enter":
			msg = tea.KeyMsg{Type: tea.KeyEnter}
		case "tab":
			msg = tea.KeyMsg{Type: tea.KeyTab}
		case "down":
			msg = tea.KeyMsg{Type: tea.KeyDown}
		case "esc":
			msg = tea.KeyMsg{Type: tea.KeyEsc}
		default:
			msg = tea.KeyMsg{Type: tea.KeyRunes, Runes: []rune(k)}
		}
		a.Update(msg)
		a.View() // the Spec screen learns what was read while drawing
	}
}

func TestAnotherSchemaIsRefusedWithAClearMessage(t *testing.T) {
	_, err := parseModel([]byte(`{"schema_version": 2}`))
	if err == nil || !strings.Contains(err.Error(), "schema 1") || !strings.Contains(err.Error(), "schema 2") {
		t.Fatalf("got %v", err)
	}
}

func TestNeedsYouIsTheHomeScreenInTheEnginesOrder(t *testing.T) {
	a, _ := fixture(t, 5)
	view := a.View()
	q, r, d := strings.Index(view, "alpha"), strings.Index(view, "beta"), strings.Index(view, "gamma")
	if q < 0 || r < 0 || d < 0 || !(q < r && r < d) {
		t.Fatalf("expected alpha, beta, gamma in that order:\n%s", view)
	}
	for _, want := range []string{"NEEDS YOU · 3", "« Return 42 or 43? »", "3 need you"} {
		if !strings.Contains(view, want) {
			t.Errorf("home screen lacks %q", want)
		}
	}
}

func TestAnsweringAParkedQuestionRunsTheEnginesAnswer(t *testing.T) {
	a, ran := fixture(t, 5)
	press(a, "a")
	if a.inputFor != "answer" {
		t.Fatalf("a on a question should ask for the answer, got %q", a.inputFor)
	}
	press(a, "4", "2", "enter")
	if len(*ran) != 1 || strings.Join((*ran)[0], " ") != "answer alpha 42" {
		t.Fatalf("ran %v", *ran)
	}
}

func TestApprovalWaitsUntilTheContractAndTestsAreReadToTheEnd(t *testing.T) {
	a, ran := fixture(t, 200)
	press(a, "down", "down", "enter") // gamma, a draft: its contract and tests
	if a.screen != scrSpec || a.focus != "gamma" {
		t.Fatalf("enter on a draft should open its contract, got screen %d focus %q", a.screen, a.focus)
	}
	press(a, "a")
	if len(*ran) != 0 || !strings.Contains(a.lastOut, "Read the contract") {
		t.Fatalf("approved before reading: ran %v, note %q", *ran, a.lastOut)
	}
	press(a, "G", "a") // the contract read; the short tests fit on screen
	if len(*ran) != 1 || strings.Join((*ran)[0], " ") != "approve gamma" {
		t.Fatalf("ran %v", *ran)
	}
}

func TestAMergeWithoutATryAsksWhyAndKeepsTheReason(t *testing.T) {
	a, ran := fixture(t, 5)
	press(a, "down", "enter") // beta, a proven PR
	if a.screen != scrPR {
		t.Fatalf("enter on a review should open the PR, got %d", a.screen)
	}
	press(a, "m")
	if a.inputFor != "untried" || len(*ran) != 0 {
		t.Fatalf("m without a try should ask why: input %q, ran %v", a.inputFor, *ran)
	}
	for _, r := range "one line" {
		a.Update(tea.KeyMsg{Type: tea.KeyRunes, Runes: []rune{r}})
	}
	press(a, "enter")
	if len(*ran) != 1 || strings.Join((*ran)[0], "|") != "accept|beta|--untried|one line" {
		t.Fatalf("ran %v", *ran)
	}
}

func TestATriedPRMergesAtOnce(t *testing.T) {
	a, ran := fixture(t, 5)
	beta := a.m.spec("beta")
	beta.History = append(beta.History, Event{Event: "tried by the human"})
	press(a, "down", "enter", "m")
	if len(*ran) != 1 || strings.Join((*ran)[0], " ") != "accept beta" {
		t.Fatalf("ran %v", *ran)
	}
}

func TestTheKeyBarShowsTheCommandAsItWouldBeTyped(t *testing.T) {
	got := Engine{}.Line("reject", "beta", "the export is wrong")
	if got != `stip.py reject beta "the export is wrong"` {
		t.Fatalf("got %s", got)
	}
}

func TestEveryScreenFitsTheWindow(t *testing.T) {
	a, _ := fixture(t, 300)
	for _, k := range []string{"1", "2", "3", "4", "5"} {
		press(a, k)
		lines := strings.Split(a.View(), "\n")
		if len(lines) != a.h {
			t.Errorf("screen %s draws %d lines for a height of %d", k, len(lines), a.h)
		}
	}
}
