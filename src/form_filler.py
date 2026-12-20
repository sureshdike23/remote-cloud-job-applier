"""Maps screening questions to answers from config.yaml."""


class FormFiller:
    def __init__(self, cfg):
        self.cfg = cfg
        self.c = cfg["candidate"]
        self.s = cfg["screening"]

    def answer_for(self, question):
        """Return an answer string, or None if we do not know."""
        q = (question or "").lower().strip()
        if not q:
            return None
        s, c = self.s, self.c
        if "email" in q:
            return c["email"]
        if "secondary" in q or "alternate" in q:
            return c["phone_secondary"]
        if any(k in q for k in ("phone", "mobile", "contact number")):
            return c["phone"]
        if "expected" in q and ("ctc" in q or "salary" in q or "compensation" in q):
            return s["expected_ctc"]
        if "current" in q and ("ctc" in q or "salary" in q or "compensation" in q):
            return s["current_ctc"]
        if "notice" in q:
            return s["notice_period"]
        if "relocat" in q:  # before 'location' / 'remote' so "open to relocation?" never gets "Remote"
            return s.get("willing_relocate", "No")
        if any(k in q for k in ("remote", "work from home", "wfh", "work from anywhere")):
            return s["willing_remote"]
        if any(k in q for k in ("authorized", "authorised", "legally", "work permit", "visa")):
            return s["authorized"]
        if "location" in q or "city" in q:
            return s["location"]
        if "year" in q or "experience" in q:
            for kw, val in s["keyword_answers"].items():
                if kw in q:
                    return val
            return s["years_experience"]
        return None

    def fill_inputs(self, container):
        """Fill text/number inputs inside a Playwright locator. Returns list of unanswered questions."""
        unknown = []
        fields = container.locator("input[type='text'], input[type='number'], input[type='tel'], textarea")
        for i in range(fields.count()):
            f = fields.nth(i)
            try:
                if not f.is_visible() or f.input_value().strip():
                    continue
                label = f.get_attribute("aria-label") or f.get_attribute("placeholder") or ""
                fid = f.get_attribute("id")
                if not label and fid:
                    lab = container.locator(f"label[for='{fid}']")
                    if lab.count():
                        label = lab.first.inner_text()
                ans = self.answer_for(label)
                if ans is None:
                    unknown.append(label or "(unlabelled field)")
                else:
                    f.fill(str(ans))
            except Exception:
                continue
        return unknown

    def fill_yes_no(self, container):
        """Pick Yes for radio groups asking about remote/authorization."""
        unknown = []
        groups = container.locator("fieldset")
        for i in range(groups.count()):
            g = groups.nth(i)
            try:
                q = g.inner_text().split("\n")[0]
                ans = self.answer_for(q)
                if ans is None:
                    unknown.append(q)
                    continue
                opt = g.locator(f"label:text-is('{ans}')")
                if opt.count():
                    opt.first.click()
            except Exception:
                continue
        return unknown

    # ---------- <select> dropdowns ----------
    @staticmethod
    def _nums(text):
        import re
        return [float(x) for x in re.findall(r"\d+(?:\.\d+)?", text or "")]

    def best_option(self, question, options):
        """Pick the option text that best matches our answer for this question."""
        import re
        ans = self.answer_for(question)
        if ans is None:
            return None
        q = question.lower()
        cands = [str(ans)]
        if "notice" in q:
            cands.insert(0, self.s.get("notice_period_text", ""))
        real = [o for o in options if o.strip() and not re.match(
            r"^\s*(select|choose|please select|--)", o.strip(), re.I)]
        low = {o: o.strip().lower() for o in real}
        for c in cands:  # 1) exact, 2) contains
            c = c.strip().lower()
            for o, l in low.items():
                if l == c:
                    return o
            for o, l in low.items():
                if c and (c in l or l in c) and len(l) > 1:
                    return o
        # 3) numeric: ranges like "10-15 years" / "10+ years" / nearest number
        n = self._nums(str(ans))
        if n:
            target = n[0]
            if "notice" in q and "month" in " ".join(low.values()) and target >= 15:
                target = target / 30.0  # days -> months when options are in months
            best, best_d = None, 1e9
            for o, l in low.items():
                nums = self._nums(l)
                if not nums:
                    continue
                if len(nums) >= 2 and nums[0] <= target <= nums[1]:
                    return o
                if "+" in l or "more than" in l or "above" in l or "over" in l:
                    if target >= nums[0]:
                        return o
                d = abs(nums[0] - target)
                if d < best_d:
                    best, best_d = o, d
            if best is not None:
                return best
        # 4) yes/no style
        yn = str(ans).strip().lower()
        for o, l in low.items():
            if yn in ("yes", "no") and l.startswith(yn):
                return o
        return None

    def fill_selects(self, container):
        """Handle <select> dropdowns. Returns list of unanswered questions."""
        unknown = []
        sels = container.locator("select")
        for i in range(sels.count()):
            sel = sels.nth(i)
            try:
                if not sel.is_visible():
                    continue
                label = sel.get_attribute("aria-label") or ""
                sid = sel.get_attribute("id")
                if not label and sid:
                    lab = container.locator(f"label[for='{sid}']")
                    if lab.count():
                        label = lab.first.inner_text()
                if not label:
                    label = sel.evaluate(
                        "e => (e.closest('div,fieldset,label')||{}).innerText || ''").split("\n")[0]
                options = [o.strip() for o in sel.locator("option").all_text_contents()]
                cur = sel.evaluate("e => e.options[e.selectedIndex] ? e.options[e.selectedIndex].text : ''")
                if cur.strip() and not cur.strip().lower().startswith(("select", "choose", "please", "--")):
                    continue  # already answered
                pick = self.best_option(label, options)
                if pick is None:
                    unknown.append(label or "(unlabelled dropdown)")
                else:
                    sel.select_option(label=pick)
            except Exception:
                continue
        return unknown

    def fill_all(self, container):
        """Text inputs + dropdowns + yes/no radios. Returns unanswered questions."""
        return self.fill_inputs(container) + self.fill_selects(container) + self.fill_yes_no(container)
