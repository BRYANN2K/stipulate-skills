package main

import (
	"fmt"
	"regexp"
	"strings"
	"testing"
)

// grouped is a home, 150 by 44, on a project with one spec per state:
// alpha needs a review, beta builds, gamma waits, epsilon's CI runs, zeta is
// a draft, delta then omega were merged.
func grouped(t *testing.T, extra string) model {
	t.Helper()
	raw := `{"schema_version": 1, "engine": "3", "project": "lab", "base": "dev", "run": {"state": "idle", "label": "no run yet"},
 "specs": [
  {"id": "alpha", "title": "answer alpha", "status": "pr", "proven": true, "pr_label": "#8"},
  {"id": "beta", "title": "answer beta", "status": "building", "live": {"activity": "Edit src/beta.py", "step": "01-build-1"}},
  {"id": "gamma", "title": "answer gamma", "status": "approved", "detail": "waits for beta (building)"},
  {"id": "epsilon", "title": "answer epsilon", "status": "pr", "proven": true, "pr_label": "#9",
   "ci": {"state": "pending", "checks": [{"name": "a", "bucket": "pass", "required": true}, {"name": "b", "bucket": "pending", "required": true},
                                         {"name": "c", "bucket": "pending", "required": false}]}},
  {"id": "delta", "title": "answer delta", "status": "merged", "pr_label": "#7", "history": [{"at": "2026-12-01T10:00:00", "event": "merged by the human"}]},
  {"id": "omega", "title": "answer omega", "status": "merged", "pr_label": "#6", "history": [{"at": "2026-12-02T10:00:00", "event": "merged by the human"}]}` + extra + `
 ],
 "drafts": [{"id": "zeta", "title": "answer zeta"}],
 "needs_you": [{"kind": "review", "id": "alpha", "text": "#8 · 1/1 AC", "commands": ["accept alpha"]}]}`
	mod, err := parseModel([]byte(raw))
	if err != nil {
		t.Fatal(err)
	}
	m := newModel(Engine{Python: "python3", Path: "/x/stip.py", Root: t.TempDir()})
	m.m, m.w, m.h = mod, 150, 44
	return m
}

// listLines is the list column of a frame: the cell between the first two │.
func listLines(view string) []string {
	var out []string
	for _, l := range strings.Split(view, "\n") {
		if cells := strings.Split(l, "│"); len(cells) >= 3 {
			out = append(out, strings.TrimPrefix(strings.TrimRight(cells[1], " "), " "))
		}
	}
	return out
}

func TestTheListShowsEverySpecUnderItsGroup(t *testing.T) {
	list := strings.Join(listLines(plain(grouped(t, ""))), "\n")
	want := regexp.MustCompile(`(?s)NEEDS YOU  1\n.*alpha +review  #8\n.*BUILDING  2\n.*beta +01-build-1\n.*epsilon +CI 1/2  #9\n.*` +
		`WAITING  1\n.*gamma +waits for beta \(building\)\n.*DRAFTS  1\n.*zeta +draft\n.*MERGED  2\n.*omega +#6\n.*delta +#7`)
	if !want.MatchString(list) {
		t.Fatalf("the groups are not as expected:\n%s", list)
	}
	if strings.Contains(list, "VIEW") {
		t.Errorf("the VIEW column is still there:\n%s", list)
	}
}

func TestARunningCIIsInTheEnginesWordsWhenItHasThem(t *testing.T) {
	m := grouped(t, "")
	s := m.m.spec("epsilon")
	s.Detail = "#9 proven · CI 5/11"
	if got := ciCount(s); got != "CI 5/11" {
		t.Fatalf("got %q", got)
	}
}

func TestAnEmptyGroupSaysSoAndDraftsHide(t *testing.T) {
	m := grouped(t, "")
	m.m.Specs, m.m.Drafts, m.m.NeedsYou = m.m.Specs[4:5], nil, nil
	list := strings.Join(listLines(plain(m)), "\n")
	for _, want := range []string{"NEEDS YOU\n  nothing waits for you", "BUILDING\n  none", "WAITING\n  none", "MERGED  1\n❯ ✓ delta"} {
		if !strings.Contains(list, want) {
			t.Errorf("the list lacks %q:\n%s", want, list)
		}
	}
	if strings.Contains(list, "DRAFTS") {
		t.Errorf("an empty DRAFTS is shown:\n%s", list)
	}
}

func TestDownGoesThroughEveryGroupAndTheSideArrowsDoNothing(t *testing.T) {
	m := grouped(t, "")
	for i, want := range []string{"alpha", "beta", "epsilon", "gamma", "zeta", "omega", "delta", "delta"} {
		if it, _ := m.home.current(m.m); it.id != want {
			t.Fatalf("after %d down: on %q, want %q", i, it.id, want)
		}
		if !strings.Contains(plain(m), "answer "+want) {
			t.Fatalf("the detail does not show %s", want)
		}
		m, _ = press(t, m, "down")
	}
	m = grouped(t, "")
	for _, k := range []string{"right", "left", "tab"} {
		before := plain(m)
		if m, _ = press(t, m, k); plain(m) != before {
			t.Fatalf("%s changed the home", k)
		}
	}
	if m, _ = press(t, m, "right", "down", "enter"); m.scr != scrLive {
		t.Fatalf("right, down, enter should open beta's live log, got screen %d", m.scr)
	}
}

func TestTheCursorFollowsItsSpecToAnotherGroup(t *testing.T) {
	m := grouped(t, "")
	m, _ = press(t, m, "down", "down", "down") // gamma, under WAITING
	next := *m.m
	next.Specs = append([]Spec{}, m.m.Specs...)
	next.Specs[2].Status = "building"
	nm, _ := m.Update(modelMsg{m: &next})
	m = nm.(model)
	if it, _ := m.home.current(m.m); it.id != "gamma" || it.group != grpBuilding {
		t.Fatalf("the cursor is on %+v", it)
	}
}

func TestALongListScrollsWithTheCursor(t *testing.T) {
	var extra strings.Builder
	for i := 0; i < 40; i++ {
		fmt.Fprintf(&extra, `, {"id": "old-%02d", "title": "old", "status": "merged"}`, i)
	}
	m := grouped(t, extra.String())
	keys := make([]string, 46)
	for i := range keys {
		keys[i] = "down"
	}
	m, _ = press(t, m, keys...)
	view := plain(m)
	if got := len(strings.Split(view, "\n")); got != 44 {
		t.Fatalf("the screen is %d lines high", got)
	}
	if !regexp.MustCompile(`❯ ✓ old-39`).MatchString(view) {
		t.Fatalf("the last spec is not on screen under the cursor:\n%s", view)
	}
}

func TestTheNarrowHomeIsTheListAlone(t *testing.T) {
	m := grouped(t, "")
	m.w = 90
	view := plain(m)
	for _, l := range strings.Split(view, "\n") {
		if n := len([]rune(l)); n > 90 {
			t.Fatalf("a line is %d cells wide: %q", n, l)
		}
	}
	if !strings.Contains(view, "waits for beta (building)") || strings.Contains(view, "ACCEPTANCE CRITERIA") {
		t.Fatalf("the narrow home should show the list alone:\n%s", view)
	}
}

// A spec is listed once: one that needs you is under NEEDS YOU alone,
// whatever its state, and a draft does not repeat a spec that has its group.
func TestASpecIsListedOnce(t *testing.T) {
	m := grouped(t, "")
	for _, id := range []string{"beta", "gamma", "delta"} {
		m.m.NeedsYou = append(m.m.NeedsYou, Need{Kind: "warning", ID: id})
	}
	m.m.Drafts = append(m.m.Drafts, Draft{ID: "omega"})
	seen := map[string]string{}
	for _, it := range m.home.items(m.m) {
		if g, ok := seen[it.id]; ok {
			t.Errorf("%s is listed twice: under %s and under %s", it.id, g, it.group)
		}
		seen[it.id] = it.group
	}
	for id, want := range map[string]string{"beta": grpNeeds, "gamma": grpNeeds, "delta": grpNeeds, "omega": grpMerged, "epsilon": grpBuilding, "zeta": grpDrafts} {
		if seen[id] != want {
			t.Errorf("%s is under %q, not %q", id, seen[id], want)
		}
	}
}
