package main

import (
	"fmt"
	"strings"

	"github.com/charmbracelet/lipgloss"
)

// ---------- the check of the criteria: its block on the PR screen, and a held spec ----------

// CriteriaCheck is what an agent that used the product saw of each criterion,
// as the engine left it; nil when no check was made.
type CriteriaCheck struct {
	Head         string    `json:"head"`   // the checked commit, "" when the tests held the spec back before any check
	Reason       string    `json:"reason"` // what is not held in a few words, or why the tests are red
	Criteria     []Verdict `json:"criteria"`
	Notes        []string  `json:"notes"`
	HeldBack     string    `json:"held_back"`     // "criteria", "tests", or "" when the spec is not held back
	OpenedAnyway string    `json:"opened_anyway"` // the tech lead's reason
}

// Verdict is the check of one criterion: held, not held, unclear or not proven.
type Verdict struct {
	ID       string   `json:"id"`
	Verdict  string   `json:"verdict"`
	Quote    string   `json:"quote"`
	Readings []string `json:"readings"`
	Evidence string   `json:"evidence"`
}

func (v Verdict) held() bool { return v.Verdict == "held" }

// heldBack is what keeps a parked spec from its pull request: "criteria",
// "tests", or "" for any other spec.
func (s *Spec) heldBack() string {
	if s.Status != "parked" || s.Check == nil {
		return ""
	}
	return s.Check.HeldBack
}

// notHeld names the criteria that are not held: `AC-2 is not held, AC-3 is
// unclear`; "" when all are, or without a check.
func (c *CriteriaCheck) notHeld() string {
	if c == nil {
		return ""
	}
	var out []string
	for _, v := range c.Criteria {
		if !v.held() {
			out = append(out, v.ID+" is "+v.Verdict)
		}
	}
	return strings.Join(out, ", ")
}

// toExcuse is what a merge has to give a reason for: the criteria that are not
// held, unless the tech lead said why when they opened the pull request anyway.
func (c *CriteriaCheck) toExcuse() string {
	if c == nil || c.OpenedAnyway != "" {
		return ""
	}
	return c.notHeld()
}

// checkLines is the CRITERIA CHECK block, w cells wide: the checked commit, one
// line per criterion with what the tech lead needs to decide under each one
// that is not held, the notes, then why there is no pull request, or why there
// is one anyway.
func checkLines(c *CriteriaCheck, w int) []string {
	if c == nil {
		return nil
	}
	note := ""
	if head := []rune(strings.TrimSpace(c.Head)); len(head) > 0 {
		note = "on " + string(head[:min(10, len(head))])
	}
	out := []string{section("CRITERIA CHECK", note)}
	para := func(lead, text string, st lipgloss.Style) {
		in := lipgloss.Width(lead)
		for i, l := range wrap(strings.Join(strings.Fields(text), " "), w-in) {
			if i > 0 {
				lead = strings.Repeat(" ", in)
			}
			out = append(out, lead+st.Render(l))
		}
	}
	for _, v := range c.Criteria {
		sign := sAmber.Render("?")
		switch v.Verdict {
		case "held":
			sign = sGreen.Render("✓")
		case "not held":
			sign = sRed.Render("✗")
		}
		line := v.ID + " " + v.Verdict
		if v.Quote != "" {
			line += " · “" + v.Quote + "”"
		}
		para(sign+" ", line, sText)
		if v.held() {
			continue
		}
		for i, r := range v.Readings {
			lead := "or as: "
			if i == 0 {
				lead = "reads as: "
			}
			para("  ", lead+r, sSoft)
		}
		if v.Evidence != "" {
			para("  ", v.Evidence, sDim)
		}
	}
	if len(c.Criteria) == 0 {
		out = append(out, sFaint.Render("· ")+sDim.Render("no verdict"))
	}
	for _, n := range c.Notes {
		para(sFaint.Render("· "), "note: "+n, sDim)
	}
	if c.HeldBack == "tests" || len(c.Criteria) == 0 && c.Reason != "" {
		para(sRed.Render("✗ "), "the tests are red: "+c.Reason, sSoft)
	}
	if c.OpenedAnyway != "" {
		para(sAmber.Render("! "), "you opened the PR anyway: "+c.OpenedAnyway, sAmber)
	}
	return out
}

// answer asks what a parked spec needs: the builder's question, or, for a spec
// that is held back, what a builder should correct. The verdicts are on the PR
// screen: the prompt only names them.
func (m model) answer(s *Spec) model {
	prompt := s.Question
	switch s.heldBack() {
	case "criteria":
		prompt = s.Check.notHeld() + ". What should a builder change? Every criterion is checked again after it."
	case "tests":
		prompt = "The tests of " + s.ID + " are red. What should a builder change?"
	}
	m.ask = newAsk("answer", s.ID, prompt)
	return m
}

// asIs asks why a spec held back by its criteria is fine as it is. Red tests
// cannot be: the engine refuses it.
func (m model) asIs(s *Spec) model {
	if s.heldBack() == "criteria" {
		m.ask = newAsk("as-is", s.ID, "Why is "+s.ID+" fine as it is? Its criteria are checked again with your answer, and no builder changes it.")
	}
	return m
}

// openAnyway asks why the pull request of a held spec opens.
func (m model) openAnyway(s *Spec) model {
	m.ask = newAsk("open", s.ID, "Why open the pull request of "+s.ID+" anyway? It opens as a draft, NOT PROVEN, and your reason is public in it.")
	return m
}

// heldKeys is what the key bar shows first on a held spec.
func heldKeys(s *Spec) []string {
	keys := []string{"a", "answer"}
	if s.heldBack() == "criteria" {
		keys = append(keys, "s", "fine as it is")
	}
	return append(keys, "o", "open anyway")
}

// heldDecide is DECIDE on a held spec, w cells wide: there is no pull request
// to merge, but a way out for each key.
func heldDecide(s *Spec, w int) []string {
	var out []string
	add := func(k, title, what string) {
		out = append(out, sSoft.Render(k)+"  "+sBold.Render(title))
		for _, l := range wrap(what, w-3) {
			out = append(out, "   "+sDim.Render(l))
		}
		out = append(out, "")
	}
	add("a", "answer", "a builder corrects it, then every criterion is checked again")
	if s.heldBack() == "criteria" {
		add("s", "fine as it is", "you say why; its criteria are checked again, with no builder")
	}
	add("o", "open the PR anyway", "as a draft, NOT PROVEN, with your reason")
	add("r", "send it back", "to its contract, with your reason")
	return append(out, sSoft.Render("d")+"  "+sDim.Render("read the diff"))
}

// mergeRule says when m merges, under its line in DECIDE.
func mergeRule(s *Spec, n int) string {
	switch {
	case s.Check.toExcuse() != "":
		return "with a reason: not every criterion is held"
	case n == 0:
		return "at once: there is no scenario to check"
	}
	return fmt.Sprintf("when all %d are ok, or with a reason", n)
}
