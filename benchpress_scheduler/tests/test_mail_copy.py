"""T-22: the words and the type of every mail (ux spec §8, plan 40 §8.6 copy rules, EML-05).

Run: bench --site scheduler.localhost run-tests --app benchpress_scheduler --module benchpress_scheduler.tests.test_mail_copy

No em or en dash, no emoji, no middle-dot row in the templates, in the rendered parts or in the subjects that
notify/mail.py subject_for builds; labels in sentence case, at least 14 px, never tracked or set in capitals; the
footer at least 13 px. The host subject "Please answer:" stays (plan 40 §10.2 R-17).
"""

import inspect
import os
import re

import frappe
from frappe.tests import IntegrationTestCase

from benchpress_scheduler.notify import mail
from benchpress_scheduler.tests.test_mail_brand import formatted, variants
from benchpress_scheduler.tests.test_mail_layout import EMAILS, body_of, sample

DASHES = re.compile(r"[‒–—―]|&[mn]dash;|&#821[12];|&#x201[34];", re.I)
MIDDLE_DOT = re.compile(r"[·•‧⋅]|&middot;|&#183;|&#xb7;|&bull;", re.I)
EMOJI = re.compile("[\U0001f000-\U0001faff☀-➿⬀-⯿️‍]")
BUZZWORDS = re.compile(
	r"\b(seamless(ly)?|robust|empower\w*|unlock\w*|effortless(ly)?|supercharge\w*|leverage\w*|streamline\w*|elevate\w*|"
	r"cutting-edge|game-changing|oops|sorry|invalid|click here)\b", re.I,
)
INK_2 = "#5C574F"  # notify/tokens.py MAIL["ink-2"], read below and checked equal


def sources():
	for root, _dirs, files in os.walk(EMAILS):
		for name in sorted(files):
			if name.endswith((".html", ".txt")):
				yield os.path.join(root, name)


def without_comments(src):
	"""The template with its Jinja comments and CSS comments taken out: what can reach a mail."""
	src = re.sub(r"(?s){#.*?#}", "", src)
	return re.sub(r"(?s)/\*.*?\*/", "", src)


def visible_text(html):
	"""The words a reader sees: head, the hidden preheader, comments and tags left out."""
	html = re.sub(r"(?s)<!--.*?-->", "", body_of(html))
	return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html))


def subjects():
	out = []
	for kind in mail.KIND_BY_ACTION.values():
		for aud in ("invitee", "host"):
			ctx = sample(kind, aud)
			out.append((kind, aud, mail.subject_for(kind, aud, ctx)))
			out.append((kind, aud, mail.subject_for(kind, aud, {**ctx, "pending": True})))
			out.append((kind, aud, mail.subject_for(kind, aud, {**ctx, "link_update": True})))
	return out


class TestMailCopy(IntegrationTestCase):
	def assertClean(self, text, where):
		self.assertIsNone(DASHES.search(text), f"{where}: dash")
		self.assertIsNone(MIDDLE_DOT.search(text), f"{where}: middle dot")
		self.assertIsNone(EMOJI.search(text), f"{where}: emoji")

	def test_templates_hold_no_dash_no_emoji_and_no_middle_dot(self):
		seen = 0
		for path in sources():
			self.assertClean(without_comments(open(path).read()), os.path.relpath(path, EMAILS))
			seen += 1
		self.assertGreaterEqual(seen, 15)  # 6 kinds x 2 parts, the two layouts, the partials, the wrapper

	def test_subjects_hold_no_dash_no_emoji_and_no_middle_dot(self):
		source = inspect.getsource(mail.subject_for)  # the subjects as written (notify/mail.py subject_for)
		self.assertClean(source, "mail.subject_for")
		for kind, aud, subject in subjects():
			self.assertClean(subject, f"{kind}/{aud}: {subject}")
			self.assertIsNone(BUZZWORDS.search(subject), subject)
		host_request = mail.subject_for("request_received", "host", sample("request_received", "host"))
		self.assertTrue(host_request.startswith("Please answer: "), host_request)  # R-17

	def test_every_rendered_part_reads_clean(self):
		for kind, aud, over in variants():
			where = f"{kind}/{aud}/{sorted(over)}"
			html = formatted(kind, aud, **over)
			text = mail.render_text(kind, sample(kind, aud, **over))
			for part, value in (("html", visible_text(html)), ("text", text)):
				self.assertClean(value, f"{where} {part}")
				self.assertIsNone(BUZZWORDS.search(value), f"{where} {part}: {BUZZWORDS.search(value)}")
				self.assertNotIn("Hallmark", value)
				self.assertNotIn("Calendly", value)
			pre = re.search(r'<div style="display:none;[^>]*>(.*?)</div>', html, re.S).group(1)
			self.assertClean(pre, f"{where} preheader")

	def test_labels_are_sentence_case_14_px_untracked_and_the_footer_13_px(self):
		from benchpress_scheduler.notify.tokens import MAIL

		self.assertEqual(MAIL["ink-2"], INK_2)
		labels = set()
		for kind, aud, over in variants():
			html = mail.render(kind, sample(kind, aud, **over))
			body = body_of(html)
			where = f"{kind}/{aud}"
			for found in re.findall(r'<p style="margin:0;font-size:(\d+)px;line-height:20px;font-weight:600;color:' + INK_2 + r';">([^<]+)</p>', body):
				size, label = int(found[0]), found[1]
				labels.add(label)
				self.assertGreaterEqual(size, 14, f"{where}: {label}")
				self.assertEqual(label, label[0].upper() + label[1:].lower(), f"{where}: {label} is not sentence case")
			sizes = [int(s) for s in re.findall(r"font-size:\s*(\d+)px", body)]
			self.assertTrue(sizes)
			self.assertGreaterEqual(min(sizes), 13, where)
			footer = re.search(r'(?s)<div style="border-top:[^"]*font-size:13px[^"]*">(.*?)</div>', body)
			self.assertIsNotNone(footer, where)
			self.assertIn("Sent by ", footer.group(1))
			# 13 px is the footer's size and nobody else's
			self.assertEqual(body.count("font-size:13px"), 1, where)
			for word in ("letter-spacing", "text-transform", "uppercase", "font-variant"):
				self.assertNotIn(word, html, f"{where}: {word}")
			# the status line of the time well is a sentence too
			for status in re.findall(r'<p style="margin:0 0 4px 0;font-size:(\d+)px;[^"]*font-weight:600;[^"]*">([^<]+)</p>', body):
				self.assertGreaterEqual(int(status[0]), 14)
				self.assertEqual(status[1], status[1][0].upper() + status[1][1:].lower())
		self.assertTrue({"Where", "Invitee", "Answers", "Reason"} <= labels, labels)
		for path in sources():
			src = without_comments(open(path).read())
			self.assertNotIn("letter-spacing", src, path)
			self.assertNotIn("text-transform", src, path)

	def test_the_text_twins_keep_their_words(self):
		# the plain part is written, not derived: the same words as the HTML for the parts both have
		for kind, aud, over in variants():
			ctx = sample(kind, aud, **over)
			text = mail.render_text(kind, ctx)
			html = visible_text(mail.render(kind, ctx))
			heading = text.split("\n", 1)[0]
			self.assertIn(heading, html, f"{kind}/{aud}")
			self.assertIn(f"Sent by {ctx['brand']['name']}.", text)
