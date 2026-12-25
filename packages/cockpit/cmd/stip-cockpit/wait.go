package main

import (
	"fmt"
	"strings"
	"time"

	tea "github.com/charmbracelet/bubbletea"
)

// waitModel is the screen shown while a decision runs: what the engine is
// doing and for how long. Home comes back by itself when it succeeds; on a
// failure the screen stays, with the engine's reasons, until you go back.
type waitModel struct {
	run     bgRunMsg
	started time.Time
	done    bool
	reasons []string
}

// why tells, in a sentence, what the engine does for this decision.
func (w *waitModel) why() []string {
	switch w.verb() {
	case "approve":
		return []string{
			"The engine runs the draft's acceptance tests first. They must fail:",
			"a test that already passes means there is nothing to build.",
			"Then it locks the contract and its tests under one hash.",
		}
	case "answer":
		if len(w.run.argv) > 4 && w.run.argv[4] == "--as-is" {
			return []string{"The engine records your answer; the next run checks the criteria again, with no builder."}
		}
		return []string{"The engine records your answer; the next run resumes the spec."}
	case "open":
		return []string{"The engine pushes the branch and opens a draft PR, NOT PROVEN, with your reason."}
	case "reject":
		return []string{"The engine sends the spec back to its contract, with your reason."}
	case "accept":
		return []string{"The engine merges the PR and removes its worktree."}
	case "revise":
		if w.undo() {
			return []string{"The engine puts the contract and its tests back as they were before the revision."}
		}
		return []string{
			"stip-define reads the contract and your comments, then rewrites the draft",
			"and its tests. This is an LLM run: it can take a few minutes.",
			"The contract comes back as a diff: what changed, and what became of each comment.",
		}
	case "comment":
		return []string{"The engine keeps your comment with the draft, until s sends it to the LLM."}
	}
	return nil
}

// undo: the decision is `revise <id> --undo`.
func (w *waitModel) undo() bool {
	return w.verb() == "revise" && len(w.run.argv) > 4 && w.run.argv[4] == "--undo"
}

// home names the screen that comes back when the decision ends.
func (w *waitModel) home() string {
	switch w.run.back {
	case scrSpec:
		return "the contract"
	case scrPR:
		return "the PR"
	}
	return "Home"
}

func (w *waitModel) verb() string {
	if len(w.run.argv) > 2 {
		return w.run.argv[2]
	}
	return ""
}

func (w *waitModel) id() string {
	if len(w.run.argv) > 3 {
		return w.run.argv[3]
	}
	return ""
}

// title is the decision as a heading: "Approving events-log".
func (w *waitModel) title() string {
	verbs := map[string]string{"approve": "Approving", "answer": "Answering", "reject": "Sending back", "accept": "Merging",
		"open": "Opening the PR of"}
	if v, ok := verbs[w.verb()]; ok {
		return v + " " + w.id()
	}
	if w.verb() == "revise" || w.verb() == "comment" {
		return w.run.busy // "the LLM revises <id> from your N comments"
	}
	return w.run.line
}

// failure is the heading of a failed decision.
func (w *waitModel) failure() string {
	switch {
	case w.verb() == "approve":
		return "Approval of " + w.id() + " refused"
	case w.undo():
		return "The revision of " + w.id() + " was not undone"
	case w.verb() == "revise":
		return "The revision of " + w.id() + " failed"
	case w.verb() == "comment":
		return "The comment on " + w.id() + " was not saved"
	}
	return w.run.line + " failed"
}

func (m model) updateWait(msg tea.Msg) (tea.Model, tea.Cmd) {
	if k, ok := msg.(tea.KeyMsg); ok {
		switch k.String() {
		case "esc", "enter", "left", "h":
			if m.wait != nil && !m.wait.done && k.String() != "esc" {
				return m, nil // while it runs, only esc leaves (and it keeps running)
			}
			back := scrHome
			if m.wait != nil {
				back = m.wait.run.back
			}
			m.scr, m.wait = back, nil
		}
	}
	return m, nil
}

func (m model) viewWait() string {
	w := m.wait
	var b strings.Builder
	if w == nil {
		return header(m.w, crumb("stip"), "") + "\n" + keyBar(m.w, "quit", "esc", "back") + "\n" + m.statusLine()
	}
	secs := int(time.Since(w.started).Seconds())
	right := sViolet.Render(m.spin()) + sDim.Render(fmt.Sprintf(" %d s", secs))
	if w.done {
		right = sRed.Render("✗ refused")
		if w.verb() != "approve" {
			right = sRed.Render("✗ failed")
		}
	}
	b.WriteString(header(m.w, crumb("stip", w.id(), w.verb()), right) + "\n")
	var body []string
	if !w.done {
		body = append(body, "", "  "+sViolet.Render(m.spin())+" "+sBold.Render(w.title()), "")
		for _, l := range w.why() {
			body = append(body, "  "+sSoft.Render(l))
		}
		body = append(body, "", "  "+sDim.Render(fmt.Sprintf("Running for %d s. %s comes back by itself when it ends.", secs,
			strings.ToUpper(w.home()[:1])+w.home()[1:])))
	} else {
		body = append(body, "", "  "+sRed.Render("✗ ")+sBold.Render(w.failure()), "")
		for _, r := range w.reasons {
			for i, l := range wrap(r, max(20, m.w-12)) {
				lead := "  " + sDim.Render("- ")
				if i > 0 {
					lead = "    "
				}
				body = append(body, lead+sText.Render(l))
			}
		}
		body = append(body, "", "  "+sDim.Render("Nothing changed. Fix the draft, then approve it again."))
		switch {
		case w.verb() == "revise" && !w.undo():
			body[len(body)-1] = "  " + sDim.Render("Your comments are kept and the draft is unchanged. s sends them again.")
		case w.verb() != "approve":
			body[len(body)-1] = "  " + sDim.Render("The engine stopped at the step above. Fix the cause, then try again.")
		}
	}
	bodyH := max(6, m.h-3)
	b.WriteString(col(m.w, bodyH, strings.Join(body, "\n"), "only") + "\n")
	if w.done {
		b.WriteString(keyBar(m.w, "back", "enter", "back to "+w.home()) + "\n")
	} else {
		b.WriteString(keyBar(m.w, "back", "esc", "back to "+w.home()+" (it keeps running)") + "\n")
	}
	b.WriteString(m.statusLine())
	return b.String()
}

// reasonLines are a failed command's reasons: its output, one item per line,
// without the "Approval refused:" lead the heading already says.
func reasonLines(out string, err error) []string {
	var lines []string
	for _, l := range strings.Split(out, "\n") {
		l = strings.TrimSpace(l)
		if l == "" || strings.HasSuffix(l, "refused:") {
			continue
		}
		lines = append(lines, strings.TrimPrefix(l, "- "))
	}
	if len(lines) == 0 && err != nil {
		lines = []string{err.Error()}
	}
	return lines
}
