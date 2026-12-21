package main

import (
	"errors"
	"os"
	"path/filepath"
	"strings"
	"testing"
	"time"

	tea "github.com/charmbracelet/bubbletea"
)

const status = `{
 "schema_version": 1, "engine": "3.0.0-preview", "project": "lab", "root": "/tmp/lab", "base": "dev",
 "run": {"state": "idle", "label": "no run yet"},
 "specs": [
  {"id": "alpha", "title": "answer alpha", "status": "parked", "label": "parked", "stage": 1,
   "question": "Return 42 or 43?", "criteria": [{"id": "AC-1", "text": "returns 42", "ok": false, "known": true}],
   "total": 1, "attempts": 1, "max_attempts": 4},
  {"id": "beta", "title": "answer beta", "status": "pr", "label": "PR", "proven": true, "stage": 3,
   "pr": ".stip/state/beta/PR.md", "pr_label": "PR.md", "criteria": [{"id": "AC-1", "text": "returns 42", "ok": true, "known": true}],
   "passing": 1, "total": 1, "try": {"command": "python3 -c pass", "scenarios": ["it runs"]},
   "review": {"verdict": "ok", "findings": [{"where": "src/beta.py", "problem": "a nit", "severity": "low"}]},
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

// fixture is a cockpit on the model above, with gamma's contract and tests on disk.
func fixture(t *testing.T, contractLines int) model {
	t.Helper()
	dir := t.TempDir()
	contract := filepath.Join(dir, "contract.md")
	lines := make([]string, contractLines)
	for i := range lines {
		lines[i] = "- AC-1: When asked, the system shall return 42."
	}
	if err := os.WriteFile(contract, []byte(strings.Join(lines, "\n")), 0o644); err != nil {
		t.Fatal(err)
	}
	tests := filepath.Join(dir, "tests")
	_ = os.MkdirAll(tests, 0o755)
	_ = os.WriteFile(filepath.Join(tests, "gamma_test.py"), []byte("assert True\n"), 0o644)
	raw := strings.NewReplacer(`"CONTRACT"`, `"`+contract+`"`, `"TESTS"`, `"`+tests+`"`).Replace(status)
	mod, err := parseModel([]byte(raw))
	if err != nil {
		t.Fatal(err)
	}
	m := newModel(Engine{Python: "python3", Path: "/x/stip.py", Root: dir})
	m.m, m.w, m.h = mod, 140, 44
	return m
}

func key(k string) tea.KeyMsg {
	switch k {
	case "enter":
		return tea.KeyMsg{Type: tea.KeyEnter}
	case "tab":
		return tea.KeyMsg{Type: tea.KeyTab}
	case "down":
		return tea.KeyMsg{Type: tea.KeyDown}
	case "right":
		return tea.KeyMsg{Type: tea.KeyRight}
	case "esc":
		return tea.KeyMsg{Type: tea.KeyEsc}
	}
	return tea.KeyMsg{Type: tea.KeyRunes, Runes: []rune(k)}
}

// press sends keys and returns the model and the engine command the last
// key would run, in the background or the embedded terminal (nil when none). The Spec screen
// learns what was read while drawing, so each key is followed by a frame.
func press(t *testing.T, m model, keys ...string) (model, []string) {
	t.Helper()
	var ran []string
	for _, k := range keys {
		nm, cmd := m.Update(key(k))
		m = nm.(model)
		m.View()
		ran = nil
		if cmd != nil {
			switch o := cmd().(type) {
			case openTermMsg:
				ran = o.argv[2:] // drop the interpreter and stip.py
			case bgRunMsg:
				ran = o.argv[2:]
			}
		}
	}
	return m, ran
}

func TestAnotherSchemaIsRefusedWithAClearMessage(t *testing.T) {
	_, err := parseModel([]byte(`{"schema_version": 2}`))
	if err == nil || !strings.Contains(err.Error(), "schema 1") || !strings.Contains(err.Error(), "schema 2") {
		t.Fatalf("got %v", err)
	}
}

func TestTheHomeScreenOpensOnWhatNeedsYouInTheEnginesOrder(t *testing.T) {
	m := fixture(t, 5)
	view := m.View()
	a, b, c := strings.Index(view, "alpha"), strings.Index(view, "beta"), strings.Index(view, "gamma")
	if a < 0 || b < 0 || c < 0 || !(a < b && b < c) {
		t.Fatalf("expected alpha, beta, gamma in that order:\n%s", view)
	}
	for _, want := range []string{"stip cockpit", "needs you", "1 question", "1 PR to review", "1 draft to approve", "q quit"} {
		if !strings.Contains(view, want) {
			t.Errorf("home screen lacks %q", want)
		}
	}
}

func TestAnsweringAParkedQuestionRunsTheEnginesAnswer(t *testing.T) {
	m := fixture(t, 5)
	m, _ = press(t, m, "right", "a")
	if m.ask == nil || m.ask.kind != "answer" {
		t.Fatal("a on a question should ask for the answer")
	}
	_, ran := press(t, m, "4", "2", "enter")
	if strings.Join(ran, " ") != "answer alpha 42" {
		t.Fatalf("ran %v", ran)
	}
}

func TestApprovalWaitsUntilTheContractAndTestsAreReadToTheEnd(t *testing.T) {
	m := fixture(t, 200)
	m, _ = press(t, m, "right", "down", "down", "enter") // gamma, a draft: its contract and tests
	if m.scr != scrSpec || m.spec.id != "gamma" {
		t.Fatalf("enter on a draft should open its contract, got screen %d spec %q", m.scr, m.spec.id)
	}
	m, ran := press(t, m, "a")
	if ran != nil || strings.Contains(m.View(), "read to the end") || !strings.Contains(m.View(), " %") {
		t.Fatalf("approved before reading: ran %v", ran)
	}
	_, ran = press(t, m, "G", "a") // the contract read; the short tests fit on screen
	if strings.Join(ran, " ") != "approve gamma" {
		t.Fatalf("ran %v", ran)
	}
}

// beta comes from an engine older than the checklist: scenarios, no checks.
func TestAMergeWithAScenarioNotOkAsksWhyAndKeepsTheReason(t *testing.T) {
	m := fixture(t, 5)
	m, _ = press(t, m, "right", "down", "enter") // beta, a proven PR
	if m.scr != scrPR {
		t.Fatalf("enter on a review should open the PR, got %d", m.scr)
	}
	m, ran := press(t, m, "m")
	if m.ask == nil || m.ask.kind != "reason" || ran != nil {
		t.Fatalf("m with an untried scenario should ask why, ran %v", ran)
	}
	_, ran = press(t, m, "o", "k", "enter")
	if strings.Join(ran, "|") != "accept|beta|--reason|ok" {
		t.Fatalf("ran %v", ran)
	}
}

func TestAPRWithEveryScenarioOkMergesAtOnce(t *testing.T) {
	m := fixture(t, 5)
	m.m.spec("beta").Try.Checks = []TryCheck{{N: 1, Scenario: "it runs", State: "ok"}}
	_, ran := press(t, m, "right", "down", "enter", "m")
	if strings.Join(ran, " ") != "accept beta" {
		t.Fatalf("ran %v", ran)
	}
}

func TestTheKeyBarShowsTheCommandAsItWouldBeTyped(t *testing.T) {
	got := Engine{}.Line("reject", "beta", "the export is wrong")
	if got != `stip.py reject beta "the export is wrong"` {
		t.Fatalf("got %s", got)
	}
}

func TestEveryScreenFitsTheWindow(t *testing.T) {
	for _, size := range [][2]int{{80, 24}, {140, 44}, {200, 60}} {
		m := fixture(t, 300)
		m.w, m.h = size[0], size[1]
		check := func(name string) {
			for i, l := range strings.Split(m.View(), "\n") {
				if i >= m.h {
					t.Errorf("%dx%d %s: more than %d lines", m.w, m.h, name, m.h)
					break
				}
				_ = l
			}
			if n := len(strings.Split(m.View(), "\n")); n != m.h {
				t.Errorf("%dx%d %s: %d lines", m.w, m.h, name, n)
			}
		}
		check("home")
		m, _ = press(t, m, "right", "down", "down", "enter")
		check("spec")
		m, _ = press(t, m, "esc", "up", "enter")
		check("pr")
		nm, _ := m.Update(logMsg{id: "beta", steps: []stepInfo{{name: "01-build-1"}}, text: "beta · 01-build-1\ncmd\n\n[assistant] **Done.** It returns `42`.\n[tool] Edit {\"file\": \"src/beta.py\"}\n[result] done"})
		m = nm.(model)
		m.live.id, m.scr = "beta", scrLive
		nm, _ = m.Update(logMsg{id: "beta", steps: []stepInfo{{name: "01-build-1"}}, text: "beta · 01-build-1\ncmd\n\n[assistant] **Done.** It returns `42`.\n[tool] Edit {\"file\": \"src/beta.py\"}\n[result] done"})
		m = nm.(model)
		check("live")
	}
}

// sbx-burner's rule: no emoji anywhere in the TUI. Text, box drawing and
// braille only. These dingbats are text symbols, allowed: ✓ ✗ ❯.
var allowed = map[rune]bool{'✓': true, '✗': true, '❯': true}

func isEmoji(r rune) bool {
	if allowed[r] {
		return false
	}
	switch {
	case r >= 0x1F000 && r <= 0x1FAFF, r >= 0x2600 && r <= 0x27BF, r >= 0x2B00 && r <= 0x2BFF,
		r >= 0x231A && r <= 0x231B, r == 0x2328, r == 0x23CF, r >= 0x23E9 && r <= 0x23FA,
		r == 0xFE0F, r == 0x200D, r == 0x20E3, r == 0x3030, r == 0x303D, r == 0x3297, r == 0x3299:
		return true
	}
	return false
}

func TestNoEmojiInSourcesAndScreens(t *testing.T) {
	files, _ := filepath.Glob("*.go")
	texts := map[string]string{}
	for _, f := range files {
		raw, _ := os.ReadFile(f)
		texts[f] = string(raw)
	}
	m := fixture(t, 5)
	texts["home"] = m.View()
	m, _ = press(t, m, "right", "down", "enter")
	texts["pr"] = m.View()
	for where, s := range texts {
		for i, line := range strings.Split(s, "\n") {
			for _, r := range line {
				if isEmoji(r) {
					t.Errorf("%s:%d: emoji %q (U+%04X)", where, i+1, string(r), r)
				}
			}
		}
	}
}

func TestTheLogReadsLikeALiveRun(t *testing.T) {
	lines := renderLog("beta · 01-build-1\ncmd\n\n[assistant] **Done.**\n[tool] Edit {}\n[result] all green", 60)
	joined := strings.Join(lines, "\n")
	for _, want := range []string{"▎", "agent", "Done.", "› ", "Edit", "result", "all green"} {
		if !strings.Contains(joined, want) {
			t.Errorf("log lacks %q:\n%s", want, joined)
		}
	}
	if strings.Contains(joined, "**") {
		t.Error("markdown markers should be rendered, not shown")
	}
}

// A cockpit opened on another project (--root) must run its commands there,
// or stip.py approves, answers or merges in the folder it was started from.
func TestEngineCommandsRunInTheProjectRoot(t *testing.T) {
	m := fixture(t, 3)
	m, _, _ = m.updateTerm(openTermMsg{title: "pwd", argv: []string{"sh", "-c", "pwd -P > where.txt"}})
	want, _ := filepath.EvalSymlinks(m.eng.Root)
	out := filepath.Join(m.eng.Root, "where.txt")
	for i := 0; i < 100; i++ {
		if b, err := os.ReadFile(out); err == nil && len(b) > 0 {
			if got := strings.TrimSpace(string(b)); got != want {
				t.Fatalf("command ran in %s, want the project root %s", got, want)
			}
			return
		}
		time.Sleep(50 * time.Millisecond)
	}
	t.Fatalf("the command never ran in the project root %s", want)
}

// A decision shows a wait screen while the engine works: Home comes back by
// itself on success; a refusal stays on screen with its reasons.
func TestADecisionWaitsOnScreenThenHomeComesBack(t *testing.T) {
	m := fixture(t, 3)
	m, _ = press(t, m, "right", "down", "down", "enter", "G")
	nm, cmd := m.Update(key("a"))
	m = nm.(model)
	run, ok := cmd().(bgRunMsg)
	if !ok {
		t.Fatalf("a should start the approval, got %T", cmd())
	}
	nm, _ = m.Update(run)
	m = nm.(model)
	if v := m.View(); m.scr != scrWait || !strings.Contains(v, "Approving gamma") || !strings.Contains(v, "must fail") {
		t.Fatalf("expected the wait screen, screen %d", m.scr)
	}
	if m, _ = press(t, m, "enter"); m.scr != scrWait {
		t.Fatal("enter must not leave while the approval runs")
	}
	nm, _ = m.Update(bgDoneMsg{line: run.line, out: "Approval refused:\n- open questions: ['CSV or JSON?']\n", err: errors.New("exit status 1")})
	m = nm.(model)
	if v := m.View(); m.scr != scrWait || !strings.Contains(v, "open questions") || !strings.Contains(v, "refused") || len(m.busy) != 0 {
		t.Fatalf("a refusal should stay on screen with its reason, screen %d busy %v", m.scr, m.busy)
	}
	if m, _ = press(t, m, "enter"); m.scr != scrHome {
		t.Fatal("enter after a refusal goes back to Home")
	}
	nm, _ = m.Update(run)
	m = nm.(model)
	nm, _ = m.Update(bgDoneMsg{line: run.line, out: "Contract gamma approved. The next run builds it.\n"})
	m = nm.(model)
	if m.scr != scrHome || !strings.Contains(m.View(), "gamma approved") {
		t.Fatalf("success should bring Home back with the engine's words, screen %d", m.scr)
	}
}

// esc leaves the wait screen at once; the decision keeps running and the
// status line shows it.
func TestEscLeavesTheWaitScreenAndTheDecisionRunsOn(t *testing.T) {
	m := fixture(t, 3)
	nm, _ := m.Update(bgRunMsg{line: "stip.py approve gamma", busy: "approving gamma: its tests run, they must fail",
		argv: []string{"python3", "/x/stip.py", "approve", "gamma"}})
	m = nm.(model)
	m, _ = press(t, m, "esc")
	if m.scr != scrHome || !strings.Contains(m.View(), "approving gamma") {
		t.Fatalf("esc should go Home with the approval still shown running, screen %d", m.scr)
	}
	for _, size := range [][2]int{{80, 24}, {200, 60}} {
		m.w, m.h = size[0], size[1]
		nm, _ = m.Update(bgRunMsg{line: "x", busy: "x", argv: []string{"python3", "/x/stip.py", "approve", "gamma"}})
		w := nm.(model)
		if n := len(strings.Split(w.View(), "\n")); n != w.h {
			t.Errorf("%dx%d wait screen: %d lines", w.w, w.h, n)
		}
	}
}

// A reason or an answer is free text: one that starts with a dash must reach
// the engine as text, not as an option, so it goes after the end-of-options
// marker.
func TestARejectReasonOrAnAnswerStartingWithADashIsSentAsText(t *testing.T) {
	for _, c := range []struct{ kind, id, text, want string }{
		{"reject", "beta", "-1 is wrong", "reject beta -- -1 is wrong"},
		{"reject", "beta", "--said", "reject beta -- --said"},
		{"reject", "beta", "not ready - yet", "reject beta not ready - yet"},
		{"answer", "alpha", "-1", "answer alpha -- -1"},
		{"answer", "alpha", "42", "answer alpha 42"},
	} {
		m := fixture(t, 5)
		m.ask = newAsk(c.kind, c.id, "?")
		m.ask.input.SetValue(c.text)
		_, ran := press(t, m, "enter")
		if got := strings.Join(ran, " "); got != c.want {
			t.Errorf("%s %q ran %q, want %q", c.kind, c.text, got, c.want)
		}
	}
}
