package main

import (
	"encoding/json"
	"strings"
	"testing"

	"github.com/charmbracelet/lipgloss"
)

func qaOf(t *testing.T, raw string) []QAResult {
	t.Helper()
	var s Spec
	if err := json.Unmarshal([]byte(`{"qa": `+raw+`}`), &s); err != nil {
		t.Fatal(err)
	}
	return s.QA
}

func TestTheEvidenceBlockShowsEachQARecipeAfterTheDocs(t *testing.T) {
	e := evidenceOf(t, `{"head": "1a2b", "acceptance": {"cmd": "t", "code": 0}, "check": {"cmd": "c", "code": 0},
 "docs": [{"path": "docs/stip3.md", "ok": true}]}`)
	qa := qaOf(t, `[{"recipe": "qa/scenarios", "state": "passed", "passed": 3, "failed": 0, "blocked": 1},
 {"recipe": "qa/smoke", "state": "failed", "passed": 1, "failed": 2, "blocked": 0, "reason": "2 scenarios failed"},
 {"recipe": "qa/a11y", "state": "unavailable", "reason": "burner not found"},
 {"recipe": "ux/walk", "state": "error", "reason": "sbx: not\n logged in"}]`)
	got := plainLines(evidenceLines(e, qa, 100))
	want := "EVIDENCE  on 1a2b\n✓ t → exit 0\n✓ c → exit 0\n✓ docs/stip3.md\n" +
		"✓ QA qa/scenarios passed · 3 passed · 0 failed · 1 blocked\n" +
		"✗ QA qa/smoke failed · 1 passed · 2 failed · 0 blocked · 2 scenarios failed\n" +
		"· QA qa/a11y unavailable · burner not found\n" +
		"· QA ux/walk error · sbx: not logged in"
	if got != want {
		t.Errorf("got:\n%s\nwant:\n%s", got, want)
	}
}

func TestQAWithoutEvidenceShowsTheBlockWithItsQALinesOnly(t *testing.T) {
	got := plainLines(evidenceLines(nil, qaOf(t, `[{"recipe": "qa/scenarios", "state": "passed", "passed": 1}]`), 80))
	if want := "EVIDENCE\n✓ QA qa/scenarios passed · 1 passed · 0 failed · 0 blocked"; strings.TrimRight(strings.Split(got, "\n")[0], " ")+"\n"+strings.Split(got, "\n")[1] != want {
		t.Errorf("got:\n%s\nwant:\n%s", got, want)
	}
	if l := evidenceLines(nil, qaOf(t, `[]`), 80); l != nil {
		t.Errorf("a block without evidence nor QA: %q", l)
	}
}

func TestALongQAReasonWrapsInsideTheColumn(t *testing.T) {
	qa := []QAResult{{Recipe: "qa/scenarios", State: "error", Reason: strings.Repeat("the sandbox did not start ", 6) + "end"}}
	lines := evidenceLines(nil, qa, 40)
	if len(lines) < 4 {
		t.Fatalf("the reason does not wrap: %q", lines)
	}
	for _, l := range lines {
		if lipgloss.Width(l) > 40 {
			t.Errorf("line wider than the column: %q", l)
		}
	}
	if got := plainLines(lines); !strings.Contains(got, "\n· QA qa/scenarios error · the sandbox") || !strings.Contains(got, "\n  ") {
		t.Errorf("the wrapped lines lost their sign or their indent:\n%s", got)
	}
}

func TestMergeAsksAReasonAfterAFailedQAEvenWithEveryScenarioOk(t *testing.T) {
	m := prModelOn(t, "ok", "ok")
	m.m.spec("alpha").QA = []QAResult{{Recipe: "qa/scenarios", State: "failed"}, {Recipe: "qa/a11y", State: "passed"},
		{Recipe: "ux/walk", State: "failed"}}
	m, _ = press(t, m, "p")
	m, ran := press(t, m, "m")
	if m.ask == nil || m.ask.kind != "reason" || ran != nil {
		t.Fatalf("m should ask for a reason, ask %v ran %v", m.ask, ran)
	}
	if want := "QA failed: qa/scenarios, ux/walk. Why merge alpha anyway? It stays in its history."; m.ask.prompt != want {
		t.Errorf("prompt %q, want %q", m.ask.prompt, want)
	}
	if _, ran = press(t, m, "o", "k", "enter"); strings.Join(ran, "|") != "accept|alpha|--reason|ok" {
		t.Errorf("ran %v", ran)
	}
}

func TestMergeNamesTheFailedQAAndTheScenariosInOnePrompt(t *testing.T) {
	m := prModelOn(t, "ok", "pending")
	m.m.spec("alpha").QA = []QAResult{{Recipe: "qa/scenarios", State: "failed"}}
	m, _ = press(t, m, "p")
	m, _ = press(t, m, "m")
	want := "QA failed: qa/scenarios. 1 of 2 try scenarios are ok. Why merge alpha anyway? It stays in its history."
	if m.ask == nil || m.ask.prompt != want {
		t.Fatalf("ask %+v, want prompt %q", m.ask, want)
	}
}

func TestMergeIsAtOnceWhenTheQAPassedOrCouldNotRun(t *testing.T) {
	m := prModelOn(t, "ok", "ok")
	m.m.spec("alpha").QA = []QAResult{{Recipe: "qa/scenarios", State: "passed"}, {Recipe: "qa/a11y", State: "unavailable"}}
	m, _ = press(t, m, "p")
	if m, ran := press(t, m, "m"); m.ask != nil || strings.Join(ran, "|") != "accept|alpha" {
		t.Errorf("ask %v ran %v", m.ask, ran)
	}
}

func TestThePRHelpMentionsTheQALines(t *testing.T) {
	if help := plainLines(prHelp(false)); !strings.Contains(help, "QA recipe") {
		t.Errorf("the help does not mention QA:\n%s", help)
	}
}
