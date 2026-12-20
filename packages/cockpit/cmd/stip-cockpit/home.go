package main

import (
	"fmt"
	"os"
	"path/filepath"
	"runtime"
	"strconv"
	"strings"
	"time"

	tea "github.com/charmbracelet/bubbletea"
	"github.com/charmbracelet/lipgloss"
)

var isMac = runtime.GOOS == "darwin"

func itoa(n int) string { return strconv.Itoa(n) }

// The home screen is sbx-burner's home, for specs: the logo box, then three
// joined columns. VIEW groups the specs, SPEC lists the view, and the last
// column shows the selected spec in detail.

var views = []string{"needs you", "in progress", "PR", "merged", "drafts", "all"}

type homeModel struct {
	col  int // 0: VIEW, 1: SPEC
	view int
	row  int
}

// item is one row of the SPEC column.
type item struct {
	id    string
	kind  string // the reason it needs you, in "needs you"
	draft bool
}

func (h *homeModel) items(m *Model) []item {
	var out []item
	add := func(s Spec) { out = append(out, item{id: s.ID}) }
	switch views[h.view] {
	case "needs you":
		for _, n := range m.NeedsYou {
			out = append(out, item{id: n.ID, kind: n.Kind, draft: m.draft(n.ID) != nil && m.spec(n.ID) == nil})
		}
	case "in progress":
		for _, s := range m.Specs {
			if s.Status != "pr" && s.Status != "merged" && s.Status != "rejected" {
				add(s)
			}
		}
	case "PR":
		for _, s := range m.Specs {
			if s.Status == "pr" {
				add(s)
			}
		}
	case "merged":
		for _, s := range m.Specs {
			if s.Status == "merged" {
				add(s)
			}
		}
	case "drafts":
		for _, d := range m.Drafts {
			out = append(out, item{id: d.ID, draft: true})
		}
	default:
		for _, s := range m.Specs {
			add(s)
		}
		for _, d := range m.Drafts {
			out = append(out, item{id: d.ID, draft: true})
		}
	}
	return out
}

func (h *homeModel) clamp(m *Model) {
	h.row = min(h.row, max(0, len(h.items(m))-1))
}

func (h *homeModel) current(m *Model) (item, bool) {
	its := h.items(m)
	if len(its) == 0 {
		return item{}, false
	}
	return its[min(h.row, len(its)-1)], true
}

func (m model) updateHome(msg tea.Msg) (tea.Model, tea.Cmd) {
	if m.updateNote(msg) {
		return m, nil
	}
	k, ok := msg.(tea.KeyMsg)
	if !ok {
		return m, nil
	}
	h := m.home
	switch k.String() {
	case "up", "k":
		if h.col == 0 {
			h.view, h.row = max(0, h.view-1), 0
		} else {
			h.row = max(0, h.row-1)
		}
		return m, nil
	case "down", "j":
		if h.col == 0 {
			h.view, h.row = min(len(views)-1, h.view+1), 0
		} else {
			h.row = min(max(0, len(h.items(m.m))-1), h.row+1)
		}
		return m, nil
	case "left":
		h.col = 0
		return m, nil
	case "h":
		m.help = true
		return m, nil
	case "right", "tab":
		h.col = 1
		return m, nil
	}
	it, ok := h.current(m.m)
	if !ok {
		return m, nil
	}
	s := m.m.spec(it.id)
	switch k.String() {
	case "enter":
		if h.col == 0 {
			h.col = 1
			return m, nil
		}
		return m.open(it.id, "")
	case "c":
		return m.open(it.id, "contract")
	case "p":
		return m.open(it.id, "pr")
	case "l":
		return m.open(it.id, "live")
	case "a":
		if s != nil && s.Status == "parked" {
			return m.answer(it.id, s.Question)
		}
		return m.open(it.id, "contract") // approval happens after reading, on the Spec screen
	case "d":
		if s != nil {
			return m, m.diff(s)
		}
	case "t":
		if s != nil {
			return m, m.try(s)
		}
	case "m":
		if s != nil {
			return m.merge(s)
		}
	case "r":
		if s != nil && s.Status != "merged" && s.Status != "rejected" {
			return m.reject(it.id)
		}
	}
	return m, nil
}

// open shows a spec on the screen where it is settled, or on the one asked.
func (m model) open(id, where string) (tea.Model, tea.Cmd) {
	s := m.m.spec(id)
	if where == "" {
		switch {
		case s == nil, s.Status == "approved", s.Status == "changed", s.Status == "rejected":
			where = "contract"
		case s.Status == "building", s.Status == "resume":
			where = "live"
		default:
			where = "pr"
		}
	}
	switch where {
	case "contract":
		m.spec.load(m.m, id)
		m.scr = scrSpec
		return m, nil
	case "live":
		if s == nil {
			return m, m.say(id+" is a draft: nothing has run yet.", false)
		}
		m.scr = scrLive
		return m, m.live.open(m, id)
	default:
		if s == nil {
			return m, m.say(id+" is a draft: it has no PR. c shows its contract.", false)
		}
		m.pr.load(id)
		m.scr = scrPR
		return m, nil
	}
}

// ---------- view ----------------------------------------------------------------

func tildify(p string) string {
	if home, err := os.UserHomeDir(); err == nil && strings.HasPrefix(p, home) {
		return "~" + strings.TrimPrefix(p, home)
	}
	return p
}

// headLines renders the top box: the logo left, the project right,
// vertically centred. Narrow or short terminals get one line.
func (m model) headLines() []string {
	name := sBold.Render("stip cockpit") + "  " + sDim.Render(version)
	folder := sDim.Render(tildify(m.eng.Root))
	if m.w < 100 || m.h < 32 {
		return []string{header(m.w, name+"  "+folder, m.runLine())}
	}
	const padX, gap = 3, 3
	infoW := m.w - 2 - 2*padX - logoW - gap
	line := func(k, v string) string { return ellipsis(sDim.Render(fmt.Sprintf("%-11s", k))+v, infoW) }
	run := []string{line("run", m.runLine())}
	if m.m.Tokens != nil && lipgloss.Width(m.runLine()) > infoW-11 { // too narrow for one line: the tokens get their own
		run = []string{line("run", m.runLabel()), line("tokens", tokenLine(*m.m.Tokens, " "))}
	}
	info := []string{name, ellipsis(folder, infoW), "",
		line("project", sText.Render(m.m.Project)+sDim.Render(" › ")+sText.Render(m.m.Base))}
	info = append(info, run...)
	info = append(info,
		line("needs you", m.needsLabel()),
		line("progress", meter(m.m.MergedProgress, m.m.Progress, 24)+"  "+sDim.Render(fmt.Sprintf(
			"%d %% proven  ·  %d %% merged  ·  criteria %d/%d  ·  specs %d/%d merged",
			pct(m.m.Progress), pct(m.m.MergedProgress), m.m.Passing, m.m.Total, m.m.Merged, m.m.Count))))
	logo := logoLines(m.seed, time.Since(m.start))
	top := (len(logo) - len(info)) / 2
	var rows []string
	for i, l := range logo {
		row := l
		if j := i - top; j >= 0 && j < len(info) {
			row += strings.Repeat(" ", gap) + info[j]
		}
		rows = append(rows, row)
	}
	st := lipgloss.NewStyle().Border(lipgloss.RoundedBorder()).BorderForeground(colLine).Padding(1, padX).Width(m.w - 2)
	return strings.Split(st.Render(strings.Join(rows, "\n")), "\n")
}

// runLine is the run, its cost, then the tokens of every spec.
func (m model) runLine() string {
	if m.m == nil || m.m.Tokens == nil {
		return m.runLabel()
	}
	return m.runLabel() + sDim.Render("  ·  tokens ") + tokenLine(*m.m.Tokens, " ")
}

func (m model) runLabel() string {
	if m.m == nil {
		return ""
	}
	cost := sDim.Render(fmt.Sprintf("  ·  $%.2f", m.m.Cost))
	switch m.m.Run.State {
	case "running":
		return sAmber.Render(m.spin()) + " " + sText.Render(m.m.Run.Label) + cost
	case "interrupted":
		return sRed.Render(m.m.Run.Label) + cost
	}
	return sSoft.Render(m.m.Run.Label) + cost
}

func (m model) needsLabel() string {
	n := len(m.m.NeedsYou)
	if n == 0 {
		return sSoft.Render("nothing")
	}
	count := map[string]int{}
	var order []string
	for _, x := range m.m.NeedsYou {
		if count[x.Kind] == 0 {
			order = append(order, x.Kind)
		}
		count[x.Kind]++
	}
	var parts []string
	for _, k := range order {
		part := sDim.Render(fmt.Sprintf("%d %s", count[k], needNoun(k, count[k])))
		if k == "ci" { // the engine could not fix it: red, with the mark of its row in the SPEC column
			part = sRed.Render(fmt.Sprintf("%d %s ✗", count[k], needNoun(k, count[k])))
		}
		parts = append(parts, part)
	}
	sep := sDim.Render("  ·  ")
	return sAmber.Render(fmt.Sprintf("%d", n)) + sep + strings.Join(parts, sep)
}

func needNoun(kind string, n int) string {
	noun := map[string]string{"question": "question", "review": "PR to review", "unproven": "PR not proven",
		"changed": "changed spec", "approve": "draft to approve", "error": "error", "warning": "warning", "ci": "red CI"}[kind]
	if noun == "" {
		noun = kind
	}
	if n > 1 {
		noun = strings.Replace(noun+"s", "PR to reviews", "PRs to review", 1)
		noun = strings.Replace(noun, "PR not provens", "PRs not proven", 1)
		noun = strings.Replace(noun, "draft to approves", "drafts to approve", 1)
	}
	return noun
}

func pct(f float64) int { return int(clamp(f)*100 + 0.5) }

func (m model) viewHome() string {
	h := m.home
	w := m.w
	var b strings.Builder
	b.WriteString(strings.Join(m.headLines(), "\n") + "\n")
	bodyH := m.h - lipgloss.Height(b.String()) - 1
	if m.ask != nil {
		bodyH -= 4
	}
	bodyH = max(6, bodyH)
	viewW, listW := 22, 34
	showDetail := w >= 100
	if !showDetail {
		listW = w - viewW
	}
	detW := w - viewW - listW

	var vl []string
	vl = append(vl, sDim.Render("VIEW"))
	for i, v := range views {
		h2 := *h
		h2.view = i
		n := len(h2.items(m.m))
		label := fmt.Sprintf("%-12s", v) + sDim.Render(fmt.Sprintf("%3d", n))
		if v == "needs you" && n > 0 {
			label = sAmber.Render(fmt.Sprintf("%-12s", v)) + sAmber.Render(fmt.Sprintf("%3d", n))
		}
		switch {
		case i == h.view && h.col == 0:
			vl = append(vl, sel(viewW-4, "❯ "+label))
		case i == h.view:
			vl = append(vl, sText.Render("› ")+label)
		default:
			vl = append(vl, "  "+sSoft.Render(label))
		}
	}

	var sl []string
	sl = append(sl, sDim.Render("SPEC"))
	its := h.items(m.m)
	visible := bodyH - 3
	start := 0
	if h.row >= visible {
		start = h.row - visible + 1
	}
	for i := start; i < len(its) && i < start+visible; i++ {
		it := its[i]
		mark, label := m.rowMark(it)
		name := truncate(it.id, listW-18)
		row := mark + " " + padRight(name, listW-18) + " " + label
		if i == h.row && h.col == 1 {
			sl = append(sl, sel(listW-4, "❯ "+row))
		} else {
			sl = append(sl, "  "+row)
		}
	}
	if len(its) == 0 {
		sl = append(sl, sDim.Render("  "+emptyView(views[h.view])))
	}

	cols := []string{
		col(viewW, bodyH, strings.Join(vl, "\n"), "left"),
		col(listW, bodyH, strings.Join(sl, "\n"), mid(showDetail)),
	}
	if showDetail {
		cols = append(cols, col(detW, bodyH, m.detail(detW-4), "right"))
	}
	b.WriteString(lipgloss.JoinHorizontal(lipgloss.Top, cols...) + "\n")
	if m.ask != nil {
		b.WriteString(m.askBox() + "\n")
	} else {
		// h help and q quit stay on the right, where a narrow terminal never cuts them.
		right := sSoft.Render("h") + " " + sDim.Render("help  │  ") + sSoft.Render("q") + " " + sDim.Render("quit") + " "
		b.WriteString(keyBarRight(w, right, "enter", "open", "c", "contract", "p", "PR", "l", "live", "a", "answer",
			"d", "diff", "t", "try", "m", "merge", "r", "reject", "↑↓ ←→", "move") + "\n")
	}
	b.WriteString(m.statusLine())
	return b.String()
}

func mid(detail bool) string {
	if detail {
		return "mid"
	}
	return "right"
}

func emptyView(v string) string {
	switch v {
	case "needs you":
		return "nothing waits for you"
	case "drafts":
		return "no draft: /stip-define writes them"
	}
	return "none"
}

// rowMark is a spec's glyph and short status for the SPEC column. Text
// symbols only, no emoji (sbx-burner's rule).
func (m model) rowMark(it item) (string, string) {
	if it.kind != "" {
		switch it.kind {
		case "question":
			return sAmber.Render("?"), sAmber.Render("question")
		case "review":
			return sViolet.Render("◆"), sViolet.Render("review")
		case "unproven":
			return sRed.Render("!"), sRed.Render("not proven")
		case "changed":
			return sRed.Render("!"), sRed.Render("changed")
		case "approve":
			return sBlue.Render("○"), sBlue.Render("approve")
		case "error":
			return sRed.Render("✗"), sRed.Render("error")
		case "ci":
			return sRed.Render("✗"), sRed.Render("CI red")
		case "warning":
			return sAmber.Render("!"), sAmber.Render("input")
		}
	}
	if it.draft {
		return sBlue.Render("○"), sBlue.Render("draft")
	}
	s := m.m.spec(it.id)
	if s == nil {
		return " ", ""
	}
	return statusMark(m, s)
}

func statusMark(m model, s *Spec) (string, string) {
	switch s.Status {
	case "building":
		return sAmber.Render(m.spin()), sAmber.Render("build")
	case "resume":
		return sBlue.Render("↻"), sBlue.Render("resume")
	case "parked":
		return sAmber.Render("?"), sAmber.Render("parked")
	case "error":
		return sRed.Render("✗"), sRed.Render("error")
	case "changed":
		return sRed.Render("!"), sRed.Render("changed")
	case "pr":
		if s.Proven {
			return sViolet.Render("◆"), sViolet.Render("PR")
		}
		return sRed.Render("!"), sRed.Render("PR !")
	case "approved":
		return sBlue.Render("○"), sDim.Render("ready")
	case "merged":
		return sDim.Render("✓"), sDim.Render("merged")
	case "rejected":
		return sFaint.Render("✗"), sFaint.Render("sent back")
	}
	return " ", sDim.Render(s.Status)
}

// detail is the selected spec, wrapped to the column; nothing is cut.
func (m model) detail(w int) string {
	it, ok := m.home.current(m.m)
	if !ok {
		return ""
	}
	w -= 2
	var lines []string
	add := func(l ...string) { lines = append(lines, l...) }
	if d := m.m.draft(it.id); d != nil && m.m.spec(it.id) == nil {
		add(sBold.Render(d.ID)+"  "+sBlue.Render("draft"), "")
		for _, l := range wrap(d.Title, w) {
			add(sSoft.Render(l))
		}
		add("")
		for _, c := range d.Criteria {
			add(kvMark(sFaint.Render("·"), c.ID+" "+c.Text, w)...)
		}
		for _, q := range d.Questions {
			add(kvMark(sAmber.Render("?"), q, w)...)
		}
		if len(d.Inputs) > 0 {
			add("")
			add(kv("cites", strings.Join(d.Inputs, ", "), w, sText)...)
		}
		if d.Rejected != "" {
			add(kv("sent back", d.Rejected, w, sAmber)...)
		}
		add("", sDim.Render("c reads the contract and its tests; approve there."))
		return strings.Join(lines, "\n")
	}
	s := m.m.spec(it.id)
	if s == nil {
		return ""
	}
	_, label := statusMark(m, s)
	add(sBold.Render(s.ID)+"  "+label, "")
	for _, l := range wrap(s.Title, w) {
		add(sSoft.Render(l))
	}
	add("")
	for _, n := range m.m.NeedsYou {
		if n.ID == s.ID {
			add(kv("needs you", n.Text, w, sAmber)...)
		}
	}
	add(kv("stage", stageLine(s.Stage), w, sText)...)
	tries := fmt.Sprintf("try %d/%d", s.Attempts, s.MaxAttempts)
	if s.Time != nil {
		tries += " · agents " + minutes(s.Time.Agents) + " · total " + minutes(s.Time.Total)
	} else if s.Elapsed != nil { // an older engine: one duration
		tries += " · " + minutes(*s.Elapsed)
	}
	if s.Cost > 0 {
		add(kv("COST", fmt.Sprintf("$%.2f · ", s.Cost)+tries, w, sText)...)
	} else {
		add(kv("budget", tries, w, sText)...)
	}
	if s.Tokens != nil {
		add(tokenRow(*s.Tokens, w)...)
	}
	if s.Live.Activity != "" {
		add(kv("agent", m.spin()+" "+s.Live.Activity, w, sAmber)...)
	} else if s.Detail != "" {
		add(kv("status", s.Detail, w, sText)...)
	}
	if s.Review.Verdict != "" {
		add(kv("review", s.Review.Verdict+"  ·  "+s.Findings+fixNote(s.Review), w, sText)...)
	}
	if n := len(s.Decisions); n > 0 {
		d := s.Decisions[n-1]
		add(kv("decisions", fmt.Sprintf("%d  ·  last: %s", n, d.Decision), w, sText)...)
	}
	if len(s.Inputs) > 0 {
		add(kv("cites", strings.Join(s.Inputs, ", "), w, sText)...)
	}
	if s.Warning != "" {
		add(kv("inputs", s.Warning, w, sAmber)...)
	}
	if s.PR != "" {
		add(kv("PR", s.PR, w, sBlue)...)
	}
	if v, style := ciRow(s.CI); v != "" {
		add(kv("CI", v, w, style)...)
	}
	add(tryRow(s.Try, w)...)
	if len(s.Criteria) > 0 {
		add("", sDim.Render(fmt.Sprintf("ACCEPTANCE CRITERIA  %d/%d  ", s.Passing, s.Total))+dots(s.Passing, s.Total, 20))
		for _, c := range s.Criteria {
			add(kvMark(critSign(c), c.ID+" "+c.name(), w)...)
		}
	}
	return strings.Join(lines, "\n")
}

// tryRow is where the manual try of the PR stands, from the engine's
// checklist: nothing tried, a failure, or every check ok. A spec without
// checks (no scenario, or an older engine) has no try row.
func tryRow(t TryKit, w int) []string {
	n := len(t.Checks)
	if n == 0 {
		return nil
	}
	ok, failed := t.tally()
	const open = " · p opens the checklist"
	sign, text := sFaint.Render("·"), fmt.Sprintf("not tried 0/%d checks", n)+open
	switch {
	case failed > 0:
		sign, text = sRed.Render("✗"), fmt.Sprintf("%d failed · %d/%d ok", failed, ok, n)+open
	case ok == n:
		sign, text = sGreen.Render("✓"), fmt.Sprintf("tried %d/%d ok", ok, n)
	case ok > 0:
		text = fmt.Sprintf("tried %d/%d checks", ok, n) + open
	}
	var out []string
	for i, l := range wrap(text, max(10, w-12)) {
		key, lead := "", "  "
		if i == 0 {
			key, lead = "try", sign+" "
		}
		out = append(out, sDim.Render(padRight(key, 10))+lead+sText.Render(l))
	}
	return out
}

// tokenRow is the detail's TOKENS row: one line, or one figure per line
// when the column is too narrow for the three.
func tokenRow(t Tokens, w int) []string {
	key := sDim.Render(padRight("TOKENS", 10))
	for _, sep := range []string{" · ", " "} {
		if line := tokenLine(t, sep); lipgloss.Width(line) <= w-10 {
			return []string{key + line}
		}
	}
	blank := strings.Repeat(" ", 10)
	return []string{key + tokenPart(t.In, "in"), blank + tokenPart(t.Out, "out"), blank + tokenPart(t.Cache, "cache")}
}

// tokenLine is "<in> in <out> out <cache> cache": numbers in soft, words in dim.
func tokenLine(t Tokens, sep string) string {
	return tokenPart(t.In, "in") + sDim.Render(sep) + tokenPart(t.Out, "out") + sDim.Render(sep) + tokenPart(t.Cache, "cache")
}

func tokenPart(n float64, word string) string {
	return sSoft.Render(tokens(n)) + sDim.Render(" "+word)
}

// tokens writes a token count as DESIGN.md#typography says: the plain number
// under 1,000, rounded thousands under a million (186k), then millions with
// two decimals and no trailing zero (2.41M, 1.1M).
func tokens(n float64) string {
	if n < 0 {
		n = 0
	}
	if n < 999.5 {
		return strconv.Itoa(int(n + 0.5))
	}
	if k := int(n/1000 + 0.5); k < 1000 {
		return strconv.Itoa(k) + "k"
	}
	return strconv.FormatFloat(float64(int(n/10000+0.5))/100, 'f', -1, 64) + "M"
}

// minutes is a duration in a detail: "28 min", "2 h 05 min".
func minutes(seconds float64) string {
	min := int(seconds/60 + 0.5)
	if min >= 60 {
		return fmt.Sprintf("%d h %02d min", min/60, min%60)
	}
	return fmt.Sprintf("%d min", min)
}

// ciRow is the value of the detail's CI row and its colour; "" when the PR
// has no CI to show. The engine decides the state; the row only says which
// checks stand behind it.
func ciRow(ci CI) (string, lipgloss.Style) {
	var counted, done, passing int
	var failed, optional []string
	for _, c := range ci.Checks {
		if !ci.counts(c) {
			if c.red() {
				optional = append(optional, checkName(c.Name)+" (optional)")
			}
			continue
		}
		counted++
		if c.Bucket != "pending" {
			done++
		}
		switch {
		case c.red():
			failed = append(failed, checkName(c.Name))
		case c.Bucket != "pending":
			passing++
		}
	}
	var parts []string
	style := sSoft
	switch ci.State {
	case "pass":
		parts = append(parts, fmt.Sprintf("✓ %d/%d", passing, counted))
		if len(optional) > 0 {
			parts = append(parts, "failed: "+shortList(optional))
		}
	case "pending":
		style = sAmber
		parts = append(parts, fmt.Sprintf("pending %d/%d", done, counted))
	case "fail":
		style = sRed
		parts = append(parts, strings.TrimSpace("✗ "+shortList(failed)))
	default:
		return "", style
	}
	if ci.State == "fail" || ci.Reruns > 0 {
		parts = append(parts, fmt.Sprintf("rerun %d", ci.Reruns))
	}
	if ci.State == "fail" || ci.Fixes > 0 {
		parts = append(parts, fmt.Sprintf("fix %d", ci.Fixes))
	}
	return strings.Join(parts, "  ·  "), style
}

// checkName keeps a check's name readable in a list: its first 32 cells.
func checkName(name string) string { return truncate(strings.Join(strings.Fields(name), " "), 32) }

// shortList joins the first four names and counts the rest.
func shortList(names []string) string {
	const keep = 4
	if len(names) <= keep {
		return strings.Join(names, ", ")
	}
	return strings.Join(names[:keep], ", ") + fmt.Sprintf(", +%d more", len(names)-keep)
}

// kvMark is a criterion or a question: a mark, then the text wrapped under itself.
func kvMark(mark, text string, w int) []string {
	var out []string
	for i, l := range wrap(text, max(10, w-2)) {
		if i == 0 {
			out = append(out, mark+" "+sSoft.Render(l))
		} else {
			out = append(out, "  "+sSoft.Render(l))
		}
	}
	return out
}

func critMark(c Criterion) string {
	switch {
	case c.OK:
		return sViolet.Render("✓")
	case c.Known:
		return sRed.Render("✗")
	}
	return sFaint.Render("·")
}

// critSign is a criterion's sign on the home: ✓ proven in green, ✗ failed
// in red, · not run yet.
func critSign(c Criterion) string {
	switch {
	case c.OK:
		return sGreen.Render("✓")
	case c.Known:
		return sRed.Render("✗")
	}
	return sFaint.Render("·")
}

// name is the criterion's title, or its text when it has none.
func (c Criterion) name() string {
	if strings.TrimSpace(c.Title) != "" {
		return c.Title
	}
	return c.Text
}

func stageLine(stage int) string {
	names := []string{"approved", "build", "review", "PR", "merged"}
	var parts []string
	for i, n := range names {
		if i <= stage {
			parts = append(parts, sText.Render(n))
		} else {
			parts = append(parts, sFaint.Render(n))
		}
	}
	return strings.Join(parts, sDim.Render(" › "))
}

func fixNote(r Review) string {
	if r.Fixed {
		return "  ·  fixed in one round"
	}
	if r.Undone != "" {
		return "  ·  fix undone, " + r.Undone
	}
	return ""
}

// clock is a duration as m:ss or h:mm:ss.
func clock(d time.Duration) string {
	s := int(d.Seconds())
	if s >= 3600 {
		return fmt.Sprintf("%d:%02d:%02d", s/3600, s%3600/60, s%60)
	}
	return fmt.Sprintf("%d:%02d", s/60, s%60)
}

// basename for titles.
func basename(p string) string { return filepath.Base(p) }
