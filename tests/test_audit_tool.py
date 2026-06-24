import unittest

import audit_tool


def parse_page(html: str) -> audit_tool.ParsedPage:
    parser = audit_tool.AuditHTMLParser()
    parser.feed(html)
    return parser.page


class AuditHTMLParserTests(unittest.TestCase):
    def test_non_anchor_text_after_link_does_not_contaminate_cta_detection(self) -> None:
        page = parse_page(
            """
            <!doctype html>
            <html lang="en">
            <head>
              <title>Example Service Website Title</title>
              <meta name="viewport" content="width=device-width, initial-scale=1">
              <meta name="description" content="Trusted local service team with clear pricing, friendly technicians, and fast repair help for nearby homeowners today.">
            </head>
            <body>
              <h1>Example Service</h1>
              <a href="/about">Learn more</a>
              <p>Schedule a visit by calling (555) 123-4567.</p>
              <img src="team.jpg" alt="Service team">
              <script type="application/ld+json">{"@type":"LocalBusiness"}</script>
            </body>
            </html>
            """
        )

        self.assertEqual(page.links, [{"href": "/about", "text": "Learn more"}])
        score_value, checks, quick_wins = audit_tool.score(page)
        check_status = {name: status for name, status, _points in checks}
        self.assertEqual(check_status["Call to action"], "FIX")
        self.assertIn("Add a prominent CTA button/link", "\n".join(quick_wins))
        self.assertLess(score_value, 100)

    def test_anchor_text_with_cta_word_counts_as_cta(self) -> None:
        page = parse_page(
            """
            <!doctype html>
            <html lang="en">
            <head>
              <title>Example Service Website Title</title>
              <meta name="viewport" content="width=device-width, initial-scale=1">
              <meta name="description" content="Trusted local service team with clear pricing, friendly technicians, and fast repair help for nearby homeowners today.">
            </head>
            <body>
              <h1>Example Service</h1>
              <a href="/booking"><span>Book</span> now</a>
              <p>Call (555) 123-4567 for details.</p>
              <img src="team.jpg" alt="Service team">
              <script type="application/ld+json">{"@type":"LocalBusiness"}</script>
            </body>
            </html>
            """
        )

        self.assertEqual(page.links, [{"href": "/booking", "text": "Book now"}])
        _score_value, checks, quick_wins = audit_tool.score(page)
        check_status = {name: status for name, status, _points in checks}
        self.assertEqual(check_status["Call to action"], "PASS")
        self.assertNotIn("Add a prominent CTA button/link", "\n".join(quick_wins))


if __name__ == "__main__":
    unittest.main()
