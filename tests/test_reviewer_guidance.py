"""Seam 4: wording coverage. The reviewer's guidance on isolated sessions, standalone drafts and the copy path is
present in the operating instructions, the propose_reply tool description and the per-hand-off line. This checks
the text the relay supplies; it does not show that an existing Codex conversation has adopted it."""
import re

from support import RelayCase
from ccrelay import claude_hooks, intake, mcp_server, store


def tool(name):
    return next(t for t in mcp_server.TOOLS if t["name"] == name)


def propose_reply_tool():
    return tool("propose_reply")


class OperatingInstructions(RelayCase):
    def test_states_isolation_and_standalone_delivery(self):
        text = intake.OPS_INSTRUCTIONS.lower()
        self.assertIn("sessions are isolated", text)
        self.assertIn("must stand alone", text)
        self.assertRegex(text, r"exact files and commands")
        self.assertRegex(text, r"must not depend on (relay )?identifiers")

    def test_gives_builder_to_verifier_guidance(self):
        text = intake.OPS_INSTRUCTIONS.lower()
        self.assertIn("forward the entire closeout unchanged", text)
        self.assertIn("corrective", text)
        self.assertIn("never replace it with a summary", text)
        self.assertIn("reviewer notes", text)
        self.assertIn("with nothing material to add, forward the closeout alone", text)

    def test_gives_verifier_to_builder_guidance(self):
        text = intake.OPS_INSTRUCTIONS.lower()
        self.assertIn("accepted builder-directed instructions", text)
        self.assertIn("leave out", text)
        self.assertIn("amendments", text)
        self.assertIn("conflicting requirements", text)
        self.assertIn("explain your assessment decisions to the user separately", text)

    def test_describes_both_paths_and_forbids_mixing_them(self):
        text = intake.OPS_INSTRUCTIONS.lower()
        self.assertIn("`copy`", text)
        self.assertIn("`additions`", text)
        self.assertIn("never `draft` together with `copy`", text)

    def test_stays_generic(self):
        for text in (intake.OPS_INSTRUCTIONS, propose_reply_tool()["description"]):
            self.assertIsNone(re.search(r"\bH\d+\b", text.replace("H<n>", "")), "no concrete relay numbers")


class BuilderCloseoutInstructions(RelayCase):
    """#20: where a builder's closeout goes while another session is listed on this ticket. Wording only: whether
    Codex follows it isn't shown here."""

    def line_starting(self, start):
        found = [l for l in intake.OPS_INSTRUCTIONS.splitlines() if l.startswith(start)]
        self.assertEqual(len(found), 1, start)
        return found[0]

    def section(self, heading):
        return intake.OPS_INSTRUCTIONS.split(f"### {heading}\n", 1)[1].split("\n###", 1)[0]

    def test_states_all_three_outcomes(self):
        self.assertIn("instructions back to the builder", self.line_starting("- Unresolved implementation defect:"))
        unverified = self.line_starting("- Build ready, not yet independently verified:")
        for phrase in ('`propose_reply` with `copy: "all"`', "Reviewer notes", "only if there is something material",
                       "`recipient`", "verifier's name", "even if the closeout says there is nothing further to do",
                       "don't call `no_reply_menu`", "don't recommend Finish"):
            self.assertIn(phrase, unverified)
        self.assertIn("`no_reply_menu`", self.line_starting("- Already independently verified, with no changes since:"))

    def test_keeps_finish_for_an_already_verified_closeout_even_with_another_session_listed(self):
        line = self.line_starting("- Already independently verified, with no changes since:")
        self.assertIn("recommend Finish, even while another session is listed on this ticket", line)

    def test_applies_to_builder_closeouts_only_judged_from_name_and_content(self):
        text = " ".join(intake.OPS_INSTRUCTIONS.split())
        self.assertIn("a builder closeout is a builder's report that its work is finished", text)
        self.assertIn("judge that from the session name in the header and from the report's content", text)
        self.assertIn("any session other than the reporting one", text)
        self.assertIn("whatever its state", text)
        self.assertIn("This applies only to builder closeouts", text)

    def test_the_no_reply_rule_states_its_exception_in_both_places(self):
        for where, text in (("step 4", self.line_starting("4. ")),
                            ("When Claude needs nothing", self.section("When Claude needs nothing"))):
            self.assertIn("builder closeout", text, where)
            self.assertIn("ready but not yet independently verified", text, where)
            self.assertIn("another session is listed on this ticket", text, where)

    def test_the_reviewer_may_suggest_a_recipient_and_the_owner_chooses(self):
        text = " ".join(intake.OPS_INSTRUCTIONS.split())
        self.assertNotIn("You do not detect roles", text)
        self.assertIn("suggest it with `recipient`", text)
        self.assertIn("The relay itself detects no roles and routes nothing: the owner chooses the recipient", text)


class BuilderCloseoutPerHandoffLine(RelayCase):
    """#20: the short form on the line that reaches existing conversations. It is worded as a condition and is the
    same whether or not another session is listed."""

    def header_and_line(self, h):
        text = intake.handoff_text(h, sessions=claude_hooks.sessions_text(self.db, "thread-1"))
        return text, next(l for l in text.splitlines() if l.startswith("Reviewer instructions apply"))

    def test_carries_the_short_form_with_and_without_another_session_listed(self):
        self.conversation()
        h = store.handoff(self.db, self.handoff())
        alone, line_alone = self.header_and_line(h)
        self.handoff(session="9999999999")
        accompanied, line_accompanied = self.header_and_line(h)
        session_count = lambda text: len([l for l in text.split("Sessions on this ticket", 1)[1].split("\n\n", 1)[0]
                                          .splitlines() if l.startswith("- ")])
        self.assertEqual((session_count(alone), session_count(accompanied)), (1, 2))
        self.assertEqual(line_alone, line_accompanied)
        for phrase in (
                "recommending Finish (except as said next for a builder's closeout)",
                "A builder's closeout while another session is listed on this ticket:",
                "with an unresolved defect, draft instructions back to the builder",
                'if ready but not yet independently verified, copy the whole closeout for the verifier (copy "all"',
                "not no_reply_menu, even if it asks for nothing",
                "if already independently verified with no changes since, call no_reply_menu and recommend Finish"):
            self.assertIn(phrase, line_alone)


class BuilderCloseoutToolDescriptions(RelayCase):
    """#20: both tools that the no-reply rule names carry its exception."""

    def test_propose_reply_carries_the_short_form_and_qualifies_the_no_instruction_rule(self):
        text = propose_reply_tool()["description"]
        for phrase in (
                "call no_reply_menu instead (except as said below for a builder's closeout)",
                "A builder's closeout while another session is listed on this ticket:",
                "with an unresolved defect, draft instructions back to the builder",
                'if ready but not yet independently verified, use copy "all" for the verifier, naming it in `recipient`',
                "not no_reply_menu, even if it asks for nothing",
                "if already independently verified with no changes since, call no_reply_menu and recommend Finish"):
            self.assertIn(phrase, text)

    def test_no_reply_menu_says_it_is_not_for_an_unverified_builder_closeout(self):
        text = tool("no_reply_menu")["description"]
        self.assertIn("Not for a builder closeout that is ready but not yet independently verified while another "
                      "session is listed on this ticket", text)
        self.assertIn('call propose_reply with copy "all" for the verifier', text)
        self.assertIsNone(re.search(r"\bH\d+\b", text), "no concrete relay numbers")


class ToolDescription(RelayCase):
    def test_description_carries_the_guidance(self):
        text = propose_reply_tool()["description"]
        for phrase in ("isolated", "must stand alone", "Reviewer notes", "builder-directed",
                       "never `draft` together with `copy`", "copy \"all\""):
            self.assertIn(phrase, text)

    def test_only_handoff_is_required_and_both_paths_are_offered(self):
        schema = propose_reply_tool()["inputSchema"]
        self.assertEqual(schema["required"], ["handoff"])
        self.assertTrue({"draft", "copy", "additions", "handoff", "recipient"} <= set(schema["properties"]))


class PerHandoffLine(RelayCase):
    def test_line_names_both_paths_and_standalone(self):
        h = store.handoff(self.db, self.handoff())
        text = intake.handoff_text(h)
        line = next(l for l in text.splitlines() if l.startswith("Reviewer instructions apply"))
        self.assertIn("draft", line)
        self.assertIn("copy", line)
        self.assertIn("additions", line)
        self.assertIn("stand alone", line)
        self.assertIn(f'handoff "H{h["id"]}"', line)


class OwnerFacingMaterial(RelayCase):
    """#4: what is for the owner goes in the note or in chat, never in the draft; and Codex may draft for a linked
    session that isn't held. Said in the operating instructions, the propose_reply description and the
    per-hand-off line, so a conversation created before the change still gets the short form."""

    def texts(self):
        h = store.handoff(self.db, self.handoff())
        line = next(l for l in intake.handoff_text(h).splitlines() if l.startswith("Reviewer instructions apply"))
        return {"operating instructions": intake.OPS_INSTRUCTIONS, "propose_reply description":
                propose_reply_tool()["description"], "per-hand-off line": line}

    def test_all_three_say_owner_material_goes_in_the_note_or_chat_never_in_the_draft(self):
        for where, text in self.texts().items():
            text = " ".join(text.lower().split())
            self.assertIn("note", text, where)
            self.assertIn("assessment", text, where)
            self.assertIn("checks you ran", text, where)
            self.assertTrue(re.search(r"in (the )?`?note`? or in (your )?chat( reply)?, never in the draft", text),
                            f"{where} doesn't say where owner-facing material goes")

    def test_all_three_say_a_linked_session_that_is_not_held_can_be_drafted_for_and_gets_copy(self):
        for where, text in self.texts().items():
            text = " ".join(text.lower().split())
            self.assertRegex(text, r"draft for a linked session that isn't held", where)
            self.assertRegex(text, r"the owner (then )?gets copy", where)

    def test_the_note_is_an_optional_string_argument(self):
        schema = propose_reply_tool()["inputSchema"]
        self.assertEqual(schema["properties"]["note"]["type"], "string")
        self.assertEqual(schema["required"], ["handoff"])
        self.assertIn("never sent", schema["properties"]["note"]["description"])

    def test_the_instructions_describe_the_session_list_and_copy_only_drafts_for_a_finished_report(self):
        text = " ".join(intake.OPS_INSTRUCTIONS.split())
        self.assertIn("Sessions on this ticket", text)
        self.assertIn("finished", text)
        self.assertIn("Copy-only", text)
