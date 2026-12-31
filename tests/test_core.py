import csv
from datetime import date, timedelta
from http.server import ThreadingHTTPServer
import io
import json
import os
from pathlib import Path
import sqlite3
import tempfile
import threading
import unittest
import urllib.error
import urllib.request

from recruit_bot.admin import _connectors, make_handler
from recruit_bot.config import AdminSettings, BotSettings
from recruit_bot.db import (
    connect,
    create_job,
    get_job_description,
    import_people,
    init_db,
    list_jobs,
    migrate_answers,
    set_job_description,
    update_job,
    update_job_faq,
)
from recruit_bot.handlers.faq import _build_faq_context
from recruit_bot.formatting import export_csv_bytes, md_to_html, report_text, screen_block


class CoreTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.tmp_dir = Path(self.tmp.name)
        self.db_path = self.tmp_dir / "test.db"
        init_db(self.db_path)

    def tearDown(self):
        self.tmp.cleanup()

    def test_job_description_roundtrip_and_default(self):
        self.assertEqual(get_job_description(self.db_path, fallback_default=False), "")
        self.assertIn("ARC Solopreneurship Program", get_job_description(self.db_path))
        set_job_description("Updated JD", self.db_path)
        self.assertEqual(get_job_description(self.db_path), "Updated JD")

    def test_migrate_legacy_list_answers(self):
        with connect(self.db_path) as conn:
            conn.execute(
                "INSERT INTO apps(chat_id, name, source, answers, status, created) VALUES(?,?,?,?,?,?)",
                (1, "Sokha", "telegram", json.dumps(["Sokha", "telegram", "Idea", "Now", "App"]), "new", "2026-12-30"),
            )
        self.assertEqual(migrate_answers(self.db_path), 1)
        self.assertEqual(migrate_answers(self.db_path), 0)
        with connect(self.db_path) as conn:
            answers = json.loads(conn.execute("SELECT answers FROM apps WHERE id=1").fetchone()["answers"])
        self.assertEqual(answers["full_name"], "Sokha")
        self.assertEqual(answers["idea"], "Idea")
        self.assertEqual(answers["past_projects"], "App")

    def test_import_people_deduplicates_email(self):
        csv_path = self.tmp_dir / "people.csv"
        csv_path.write_text("name,email,source\nA,a@example.com,fb\nB,A@EXAMPLE.COM,tg\n", encoding="utf-8-sig")
        self.assertEqual(import_people(csv_path, self.db_path), 1)

    def test_email_outbox_queue_claim_finish(self):
        from recruit_bot.db import (
            claim_pending_email,
            finish_queued_email,
            get_queued_email,
            queue_email,
            reset_stale_emails,
        )

        email_id = queue_email("a@example.com", "Subject", "Body", self.db_path)
        self.assertEqual(get_queued_email(email_id, self.db_path)["status"], "pending")
        claimed = claim_pending_email(self.db_path)
        self.assertEqual(claimed["id"], email_id)
        self.assertEqual(claimed["recipient"], "a@example.com")
        self.assertEqual(get_queued_email(email_id, self.db_path)["status"], "sending")
        self.assertIsNone(claim_pending_email(self.db_path))
        self.assertEqual(reset_stale_emails(self.db_path), 1)
        self.assertEqual(get_queued_email(email_id, self.db_path)["status"], "pending")
        finish_queued_email(email_id, True, "", self.db_path)
        self.assertEqual(get_queued_email(email_id, self.db_path)["status"], "sent")
        self.assertIsNone(claim_pending_email(self.db_path))

    def test_formatting_and_csv_injection_neutralization(self):
        self.assertEqual(md_to_html("**Bold** <tag>"), "<b>Bold</b> &lt;tag&gt;")
        block = screen_block(7, {"full_name": "Dara", "idea": "EdTech"}, "SUMMARY\n- Good")
        self.assertIn("Application #7", block)
        self.assertIn("<blockquote expandable>", block)
        with connect(self.db_path) as conn:
            conn.execute(
                "INSERT INTO apps(chat_id, name, source, answers, review, status, created) VALUES(?,?,?,?,?,?,?)",
                (2, "=cmd", "web", json.dumps({"full_name": "=cmd", "source": "web"}), "ok", "shortlisted", "2026-12-30"),
            )
        text = export_csv_bytes(self.db_path).decode("utf-8-sig")
        rows = list(csv.reader(io.StringIO(text)))
        self.assertEqual(rows[1][5], "'=cmd")
        self.assertIn("Shortlisted: 1", report_text(self.db_path))

    def test_admin_phase1_endpoints(self):
        dist = self.tmp_dir / "dist"
        dist.mkdir()
        (dist / "index.html").write_text("<h1>OK</h1>", encoding="utf-8")
        faq_path = self.tmp_dir / "faq.md"
        faq_path.write_text("Replace with the official FAQ.\nContact:\n", encoding="utf-8")

        with connect(self.db_path) as conn:
            conn.execute(
                "INSERT INTO apps(chat_id, name, source, answers, review, status, created) VALUES(?,?,?,?,?,?,?)",
                (101, "Dara Sok", "Telegram", json.dumps({"full_name": "Dara Sok", "email": "dara@example.com", "source": "Telegram", "idea": "AI tutoring"}), "SUMMARY\n- Strong", "new", "2026-12-30"),
            )
            conn.execute(
                "INSERT INTO apps(chat_id, name, source, answers, review, status, created) VALUES(?,?,?,?,?,?,?)",
                (102, "Malis", "Facebook", json.dumps({"full_name": "Malis", "source": "Facebook"}), "ok", "rejected", "2026-12-29"),
            )
            future_slot = (date.today() + timedelta(days=5)).isoformat() + " 14:00"
            conn.execute("INSERT INTO slots(at) VALUES(?)", (future_slot,))

        settings = AdminSettings(
            password="secret",
            admin_email="admin@example.com",
            port=0,
            db_path=self.db_path,
            dist_dir=dist,
            faq_path=faq_path,
            open_date=date.today() - timedelta(days=1),
            deadline=date.today() + timedelta(days=10),
        )
        server = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(settings))
        port = server.server_address[1]
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        headers = {"X-Admin-Key": "secret", "X-Admin-Email": "admin@example.com"}

        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{port}/") as resp:
                self.assertEqual(resp.status, 200)
                self.assertIn(b"<h1>OK</h1>", resp.read())

            with self.assertRaises(urllib.error.HTTPError) as ctx:
                urllib.request.urlopen(f"http://127.0.0.1:{port}/api/job")
            self.assertEqual(ctx.exception.code, 401)
            ctx.exception.close()

            # Password without the configured admin email is rejected
            for bad_headers in (
                {"X-Admin-Key": "secret"},
                {"X-Admin-Key": "secret", "X-Admin-Email": "other@example.com"},
                {"X-Admin-Key": "wrong", "X-Admin-Email": "admin@example.com"},
            ):
                req = urllib.request.Request(f"http://127.0.0.1:{port}/api/overview", headers=bad_headers)
                with self.assertRaises(urllib.error.HTTPError) as ctx:
                    urllib.request.urlopen(req)
                self.assertEqual(ctx.exception.code, 401)
                ctx.exception.close()

            # Overview
            req = urllib.request.Request(f"http://127.0.0.1:{port}/api/overview", headers=headers)
            with urllib.request.urlopen(req) as resp:
                ov = json.loads(resp.read())
            self.assertEqual(ov["counts"]["total"], 2)
            self.assertEqual(ov["counts"]["new"], 1)
            self.assertEqual(ov["counts"]["open_slots"], 1)
            self.assertEqual(ov["window"]["state"], "open")
            self.assertTrue(ov["faq_warnings"])

            # Apps filter & search
            req = urllib.request.Request(f"http://127.0.0.1:{port}/api/apps?status=new&q=tutoring", headers=headers)
            with urllib.request.urlopen(req) as resp:
                data = json.loads(resp.read())
            self.assertEqual(len(data["apps"]), 1)
            self.assertEqual(data["apps"][0]["name"], "Dara Sok")

            # Decide shortlist (bot_token empty -> saves status without sending Telegram)
            req = urllib.request.Request(
                f"http://127.0.0.1:{port}/api/apps/1/decide",
                data=json.dumps({"choice": "yes"}).encode("utf-8"),
                method="POST",
                headers={**headers, "Content-Type": "application/json"},
            )
            with urllib.request.urlopen(req) as resp:
                dec = json.loads(resp.read())
            self.assertEqual(dec["app"]["status"], "shortlisted")
            self.assertFalse(dec["notified"])

            # Double decision rejected with 409
            req2 = urllib.request.Request(
                f"http://127.0.0.1:{port}/api/apps/1/decide",
                data=json.dumps({"choice": "no"}).encode("utf-8"),
                method="POST",
                headers={**headers, "Content-Type": "application/json"},
            )
            with self.assertRaises(urllib.error.HTTPError) as ctx2:
                urllib.request.urlopen(req2)
            self.assertEqual(ctx2.exception.code, 409)
            ctx2.exception.close()

            # Export CSV
            req = urllib.request.Request(f"http://127.0.0.1:{port}/api/apps/export", headers=headers)
            with urllib.request.urlopen(req) as resp:
                self.assertIn("text/csv", resp.headers.get("Content-Type", ""))
                self.assertIn("applications.csv", resp.headers.get("Content-Disposition", ""))
                csv_text = resp.read().decode("utf-8-sig")
            self.assertIn("Dara Sok", csv_text)

            # FAQ update (raw mode) clears warnings
            req = urllib.request.Request(
                f"http://127.0.0.1:{port}/api/faq",
                data=json.dumps({"mode": "raw", "content": "Cost: Free\nContact: hello@example.com"}).encode("utf-8"),
                method="PUT",
                headers={**headers, "Content-Type": "application/json"},
            )
            with urllib.request.urlopen(req) as resp:
                faq_res = json.loads(resp.read())
            self.assertEqual(faq_res["warnings"], [])
            self.assertIn("hello@example.com", faq_path.read_text(encoding="utf-8"))

            # FAQ update (structured mode) compiles Markdown + persists Q&A items
            req = urllib.request.Request(
                f"http://127.0.0.1:{port}/api/faq",
                data=json.dumps({
                    "mode": "structured",
                    "fields": {
                        "cost": "Free to join",
                        "location": "Phnom Penh",
                        "phone": "+855 12 345 678",
                        "email": "info@example.com",
                    },
                    "items": [
                        {"q": "Do I need a co-founder?", "a": "No, solo founders are welcome."},
                    ],
                }).encode("utf-8"),
                method="PUT",
                headers={**headers, "Content-Type": "application/json"},
            )
            with urllib.request.urlopen(req) as resp:
                sfaq = json.loads(resp.read())
            self.assertEqual(sfaq["mode"], "structured")
            self.assertTrue(sfaq["has_fields"])
            self.assertEqual(sfaq["warnings"], [])
            md = faq_path.read_text(encoding="utf-8")
            self.assertIn("## Quick Facts", md)
            self.assertIn("- Phone: +855 12 345 678", md)
            self.assertIn("### Do I need a co-founder?", md)
            req = urllib.request.Request(f"http://127.0.0.1:{port}/api/faq", headers=headers)
            with urllib.request.urlopen(req) as resp:
                fetched_faq = json.loads(resp.read())
            self.assertEqual(fetched_faq["fields"]["phone"], "+855 12 345 678")
            self.assertEqual(len(fetched_faq["items"]), 1)

            # Job description update (raw mode)
            req = urllib.request.Request(
                f"http://127.0.0.1:{port}/api/job",
                data=json.dumps({"mode": "raw", "description": "New Role"}).encode("utf-8"),
                method="PUT",
                headers={**headers, "Content-Type": "application/json"},
            )
            with urllib.request.urlopen(req) as resp:
                raw_res = json.loads(resp.read())
            self.assertEqual(raw_res["description"], "New Role")
            self.assertEqual(raw_res["mode"], "raw")
            self.assertEqual(get_job_description(self.db_path), "New Role")

            # Structured job fields compile cleanly into Telegram job_description
            req = urllib.request.Request(
                f"http://127.0.0.1:{port}/api/job",
                data=json.dumps({
                    "mode": "structured",
                    "fields": {
                        "title": "Backend Engineer",
                        "company": "ARC Labs",
                        "salary": "$900-$1,200/month",
                        "experience": "2 years",
                        "location": "Phnom Penh",
                        "employment_type": "Full-time",
                        "description": "Build recruitment tooling.",
                        "requirements": "• Python\n• SQLite",
                        "contact": "hr@example.com",
                    },
                }).encode("utf-8"),
                method="PUT",
                headers={**headers, "Content-Type": "application/json"},
            )
            with urllib.request.urlopen(req) as resp:
                struct_res = json.loads(resp.read())
            self.assertEqual(struct_res["mode"], "structured")
            self.assertTrue(struct_res["has_fields"])
            compiled = get_job_description(self.db_path)
            self.assertIn("Backend Engineer", compiled)
            self.assertIn("$900-$1,200/month", compiled)
            self.assertIn("2 years", compiled)
            self.assertIn("Requirements", compiled)
            self.assertIn("hr@example.com", compiled)

            req = urllib.request.Request(f"http://127.0.0.1:{port}/api/job", headers=headers)
            with urllib.request.urlopen(req) as resp:
                fetched = json.loads(resp.read())
            self.assertEqual(fetched["fields"]["title"], "Backend Engineer")
            self.assertEqual(fetched["fields"]["salary"], "$900-$1,200/month")
        finally:
            server.shutdown()
            server.server_close()

    def test_multi_job_api_and_per_job_faq(self):
        dist = self.tmp_dir / "dist"
        dist.mkdir()
        (dist / "index.html").write_text("<h1>OK</h1>", encoding="utf-8")
        faq_path = self.tmp_dir / "faq.md"
        settings = AdminSettings(
            password="secret",
            port=0,
            db_path=self.db_path,
            dist_dir=dist,
            faq_path=faq_path,
            open_date=date.today() - timedelta(days=1),
            deadline=date.today() + timedelta(days=10),
        )
        server = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(settings))
        port = server.server_address[1]
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        headers = {"X-Admin-Key": "secret", "Content-Type": "application/json"}
        base = f"http://127.0.0.1:{port}"

        def call(path, method="GET", body=None):
            data = json.dumps(body).encode("utf-8") if body is not None else None
            req = urllib.request.Request(f"{base}{path}", data=data, method=method, headers=headers)
            try:
                with urllib.request.urlopen(req) as resp:
                    return resp.status, json.loads(resp.read() or b"{}")
            except urllib.error.HTTPError as exc:
                payload = json.loads(exc.read() or b"{}")
                exc.close()
                return exc.code, payload

        try:
            # Create two jobs
            code, job_a = call(
                "/api/jobs",
                "POST",
                {
                    "mode": "structured",
                    "title": "Backend Engineer",
                    "fields": {"title": "Backend Engineer", "description": "Build APIs."},
                },
            )
            self.assertEqual(code, 201)
            code, job_b = call(
                "/api/jobs",
                "POST",
                {
                    "mode": "structured",
                    "title": "Designer",
                    "fields": {"title": "Designer", "description": "Design screens."},
                },
            )
            self.assertEqual(code, 201)
            self.assertNotEqual(job_a["id"], job_b["id"])

            code, listing = call("/api/jobs")
            self.assertEqual(code, 200)
            self.assertEqual([j["id"] for j in listing["jobs"]], [job_a["id"], job_b["id"]])

            # Each job gets its own FAQ
            code, _ = call(
                f"/api/jobs/{job_a['id']}/faq",
                "PUT",
                {
                    "mode": "structured",
                    "fields": {"cost": "Free for engineers", "email": "eng@example.com"},
                    "items": [{"q": "Stack?", "a": "Python and SQLite."}],
                },
            )
            self.assertEqual(code, 200)
            code, _ = call(
                f"/api/jobs/{job_b['id']}/faq",
                "PUT",
                {
                    "mode": "structured",
                    "fields": {"cost": "Paid course", "email": "design@example.com"},
                },
            )
            self.assertEqual(code, 200)
            code, fa = call(f"/api/jobs/{job_a['id']}")
            code, fb = call(f"/api/jobs/{job_b['id']}")
            self.assertIn("Free for engineers", fa["faq_content"])
            self.assertNotIn("Paid course", fa["faq_content"])
            self.assertIn("Paid course", fb["faq_content"])
            self.assertNotIn("Free for engineers", fb["faq_content"])
            self.assertEqual(fa["faq_fields"]["email"], "eng@example.com")
            self.assertEqual(fb["faq_fields"]["email"], "design@example.com")

            # FAQ context for the bot is per job
            bot_settings = BotSettings(
                bot_token="x",
                admin_chat_id=1,
                open_date=date.today(),
                deadline=date.today() + timedelta(days=5),
                cohorts_url="",
                groq_api_key="x",
                groq_model="m",
                smtp_host="",
                smtp_user="",
                smtp_pass="",
                db_path=self.db_path,
                faq_path=faq_path,
                prereg_path=self.tmp_dir / "people.csv",
            )
            knowledge_a, label_a = _build_faq_context(bot_settings, job_a["id"])
            self.assertEqual(label_a, "Backend Engineer")
            self.assertIn("Free for engineers", knowledge_a)
            self.assertNotIn("Paid course", knowledge_a)
            knowledge_b, label_b = _build_faq_context(bot_settings, job_b["id"])
            self.assertEqual(label_b, "Designer")
            self.assertIn("Paid course", knowledge_b)
            self.assertNotIn("Free for engineers", knowledge_b)

            # Applications are linked to jobs and filterable per job
            with connect(self.db_path) as conn:
                conn.execute(
                    "INSERT INTO apps(chat_id, job_id, job_title, name, source, answers, status, created) VALUES(?,?,?,?,?,?,?,?)",
                    (201, job_a["id"], "Backend Engineer", "Dara", "Telegram", json.dumps({"full_name": "Dara"}), "new", "2026-12-30"),
                )
                conn.execute(
                    "INSERT INTO apps(chat_id, job_id, job_title, name, source, answers, status, created) VALUES(?,?,?,?,?,?,?,?)",
                    (202, job_b["id"], "Designer", "Malis", "Facebook", json.dumps({"full_name": "Malis"}), "new", "2026-12-30"),
                )
            code, filtered = call(f"/api/apps?job_id={job_a['id']}")
            self.assertEqual(code, 200)
            self.assertEqual([a["name"] for a in filtered["apps"]], ["Dara"])
            self.assertEqual(filtered["apps"][0]["job_title"], "Backend Engineer")

            # Update job content per job
            code, updated = call(
                f"/api/jobs/{job_b['id']}",
                "PUT",
                {
                    "mode": "structured",
                    "fields": {"title": "Product Designer", "description": "Design screens."},
                },
            )
            self.assertEqual(code, 200)
            self.assertEqual(updated["title"], "Product Designer")
            self.assertIn("Product Designer", updated["description"])
            code, other = call(f"/api/jobs/{job_a['id']}")
            self.assertEqual(other["title"], "Backend Engineer")
            self.assertNotIn("Product Designer", other["description"])

            # Close and reopen a job without changing its content
            code, closed = call(f"/api/jobs/{job_b['id']}", "PUT", {"is_active": False})
            self.assertEqual(code, 200)
            self.assertFalse(closed["is_active"])
            self.assertEqual(closed["title"], "Product Designer")
            code, reopened = call(f"/api/jobs/{job_b['id']}", "PUT", {"is_active": True})
            self.assertEqual(code, 200)
            self.assertTrue(reopened["is_active"])

            # Deleting a job with applications is blocked
            code, err = call(f"/api/jobs/{job_a['id']}", "DELETE")
            self.assertEqual(code, 409)
            self.assertIn("applications", err["error"])

            # A job without applications can be deleted; its FAQ goes with it
            code, job_c = call(
                "/api/jobs",
                "POST",
                {"mode": "raw", "description": "Temporary role", "title": "Temp"},
            )
            self.assertEqual(code, 201)
            code, deleted = call(f"/api/jobs/{job_c['id']}", "DELETE")
            self.assertEqual(code, 200)
            self.assertEqual(deleted["deleted"], job_c["id"])
            code, _ = call(f"/api/jobs/{job_c['id']}")
            self.assertEqual(code, 404)
        finally:
            server.shutdown()
            server.server_close()

    def test_slots_api_timetable_add_book_delete(self):
        dist = self.tmp_dir / "dist"
        dist.mkdir()
        (dist / "index.html").write_text("<h1>OK</h1>", encoding="utf-8")
        faq_path = self.tmp_dir / "faq.md"
        settings = AdminSettings(
            password="secret",
            port=0,
            db_path=self.db_path,
            dist_dir=dist,
            faq_path=faq_path,
            open_date=date.today() - timedelta(days=1),
            deadline=date.today() + timedelta(days=10),
        )
        server = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(settings))
        port = server.server_address[1]
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        headers = {"X-Admin-Key": "secret", "Content-Type": "application/json"}
        base = f"http://127.0.0.1:{port}"

        def call(path, method="GET", body=None):
            data = json.dumps(body).encode("utf-8") if body is not None else None
            req = urllib.request.Request(f"{base}{path}", data=data, method=method, headers=headers)
            try:
                with urllib.request.urlopen(req) as resp:
                    return resp.status, json.loads(resp.read() or b"{}")
            except urllib.error.HTTPError as exc:
                payload = json.loads(exc.read() or b"{}")
                exc.close()
                return exc.code, payload

        try:
            code, created = call("/api/slots", "POST", {"at": "2027-01-22 14:00"})
            self.assertEqual(code, 201)
            self.assertEqual(created["at"], "2027-01-22 14:00")
            code, second = call("/api/slots", "POST", {"at": "2027-01-23 10:30"})
            self.assertEqual(code, 201)
            code, dup = call("/api/slots", "POST", {"at": "2027-01-22 14:00"})
            self.assertEqual(code, 409)
            code, bad = call("/api/slots", "POST", {"at": "tomorrow"})
            self.assertEqual(code, 400)

            # Book the first slot for an applicant on job A
            with connect(self.db_path) as conn:
                job_id = conn.execute(
                    "INSERT INTO jobs(title, created_at, updated_at) VALUES('Role A', '', '')"
                ).lastrowid
                conn.execute(
                    "INSERT INTO apps(chat_id, job_id, job_title, name, source, answers, status, created) VALUES(?,?,?,?,?,?,?,?)",
                    (501, job_id, "Role A", "Sokha", "Telegram", json.dumps({"full_name": "Sokha"}), "shortlisted", "2026-12-30"),
                )
                conn.execute("UPDATE slots SET chat_id=? WHERE id=?", (501, created["id"]))

            code, listing = call("/api/slots")
            self.assertEqual(code, 200)
            self.assertIn("now", listing)
            by_id = {s["id"]: s for s in listing["slots"]}
            self.assertTrue(by_id[created["id"]]["booked"])
            self.assertEqual(by_id[created["id"]]["applicant"], "Sokha")
            self.assertEqual(by_id[created["id"]]["job_title"], "Role A")
            self.assertFalse(by_id[second["id"]]["booked"])

            # Booked slots cannot be deleted; free slots can
            code, err = call(f"/api/slots/{created['id']}", "DELETE")
            self.assertEqual(code, 409)
            self.assertIn("booked", err["error"])
            code, _ = call(f"/api/slots/{second['id']}", "DELETE")
            self.assertEqual(code, 200)
            code, _ = call(f"/api/slots/{second['id']}", "DELETE")
            self.assertEqual(code, 404)
        finally:
            server.shutdown()
            server.server_close()

    def test_duplicate_job_title_rejected(self):
        job_a, err = create_job(
            self.db_path,
            title="Role A",
            mode="structured",
            fields={"title": "Role A", "description": "Do A"},
        )
        self.assertEqual(err, "")
        dup, err = create_job(
            self.db_path,
            title="role a",
            mode="structured",
            fields={"title": "role a", "description": "Do A again"},
        )
        self.assertIsNone(dup)
        self.assertIn("already uses", err)

        job_b, err = create_job(
            self.db_path,
            title="Role B",
            mode="structured",
            fields={"title": "Role B", "description": "Do B"},
        )
        self.assertEqual(err, "")
        updated, err = update_job(
            job_b["id"],
            db_path=self.db_path,
            mode="structured",
            fields={"title": "Role A", "description": "Do B"},
        )
        self.assertIsNone(updated)
        self.assertIn("already uses", err)
        # Saving the same job with its own title still works
        same, err = update_job(
            job_a["id"],
            db_path=self.db_path,
            mode="structured",
            fields={"title": "Role A", "description": "Do A updated"},
        )
        self.assertEqual(err, "")
        self.assertIn("Do A updated", same["description"])
        self.assertEqual(len(list_jobs(self.db_path)), 2)

    def test_schedule_interviews_for_multiple_applicants(self):
        dist = self.tmp_dir / "dist"
        dist.mkdir()
        (dist / "index.html").write_text("<h1>OK</h1>", encoding="utf-8")
        faq_path = self.tmp_dir / "faq.md"
        settings = AdminSettings(
            password="secret",
            port=0,
            db_path=self.db_path,
            dist_dir=dist,
            faq_path=faq_path,
            open_date=date.today() - timedelta(days=1),
            deadline=date.today() + timedelta(days=10),
        )
        with connect(self.db_path) as conn:
            job_id = conn.execute(
                "INSERT INTO jobs(title, created_at, updated_at) VALUES('Role A', '', '')"
            ).lastrowid
            conn.execute(
                "INSERT INTO apps(chat_id, job_id, job_title, name, source, answers, status, created) VALUES(?,?,?,?,?,?,?,?)",
                (501, job_id, "Role A", "Sokha", "Telegram", json.dumps({"full_name": "Sokha", "email": "sokha@example.com"}), "new", "2026-12-30"),
            )
            sokha_id = conn.execute("SELECT id FROM apps WHERE chat_id=501").fetchone()["id"]
            conn.execute(
                "INSERT INTO apps(chat_id, job_id, job_title, name, source, answers, status, created) VALUES(?,?,?,?,?,?,?,?)",
                (502, job_id, "Role A", "Dara", "Facebook", json.dumps({"full_name": "Dara", "email": "dara@example.com"}), "new", "2026-12-30"),
            )
            dara_id = conn.execute("SELECT id FROM apps WHERE chat_id=502").fetchone()["id"]

        server = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(settings))
        port = server.server_address[1]
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        headers = {"X-Admin-Key": "secret", "Content-Type": "application/json"}
        base = f"http://127.0.0.1:{port}"

        def call(path, method="GET", body=None):
            data = json.dumps(body).encode("utf-8") if body is not None else None
            req = urllib.request.Request(f"{base}{path}", data=data, method=method, headers=headers)
            try:
                with urllib.request.urlopen(req) as resp:
                    return resp.status, json.loads(resp.read() or b"{}")
            except urllib.error.HTTPError as exc:
                payload = json.loads(exc.read() or b"{}")
                exc.close()
                return exc.code, payload

        try:
            # Two applicants at the same date and time
            code, res = call(
                "/api/interviews",
                "POST",
                {"at": "2027-01-22 14:00", "app_ids": [sokha_id, dara_id]},
            )
            self.assertEqual(code, 200)
            self.assertEqual(len(res["results"]), 2)
            for r in res["results"]:
                self.assertTrue(r["ok"])
                # No bot token and no SMTP in tests, so alerts report clear errors
                self.assertFalse(r["telegram_sent"])
                self.assertIn("BOT_TOKEN", r["telegram_error"])
                self.assertFalse(r["email_sent"])
                self.assertIn("SMTP", r["email_error"])

            code, listing = call("/api/slots")
            self.assertEqual(code, 200)
            self.assertEqual(len(listing["slots"]), 2)
            ats = {s["at"] for s in listing["slots"]}
            self.assertEqual(ats, {"2027-01-22 14:00"})
            booked = {s["applicant"] for s in listing["slots"] if s["booked"]}
            self.assertEqual(booked, {"Sokha", "Dara"})
            candidates = {a["name"]: a for a in listing["applicants"]}
            self.assertEqual(candidates["Sokha"]["email"], "sokha@example.com")
            self.assertEqual(candidates["Sokha"]["slot_at"], "2027-01-22 14:00")

            # Rescheduling moves the same slot
            code, res = call(
                "/api/interviews",
                "POST",
                {"at": "2027-01-23 10:00", "app_ids": [sokha_id]},
            )
            self.assertEqual(code, 200)
            self.assertTrue(res["results"][0]["ok"])
            code, listing = call("/api/slots")
            self.assertEqual(len(listing["slots"]), 2)
            sokha_slots = [s for s in listing["slots"] if s["applicant"] == "Sokha"]
            self.assertEqual(len(sokha_slots), 1)
            self.assertEqual(sokha_slots[0]["at"], "2027-01-23 10:00")

            # Validation
            code, _ = call("/api/interviews", "POST", {"at": "2027-01-22 14:00", "app_ids": []})
            self.assertEqual(code, 400)
            code, _ = call("/api/interviews", "POST", {"at": "bad", "app_ids": [sokha_id]})
            self.assertEqual(code, 400)
            code, res = call("/api/interviews", "POST", {"at": "2027-01-22 14:00", "app_ids": [9999]})
            self.assertEqual(code, 200)
            self.assertFalse(res["results"][0]["ok"])
        finally:
            server.shutdown()
            server.server_close()

    def test_connectors_status(self):
        settings = AdminSettings(
            password="secret",
            port=0,
            bot_token="bot-token",
            smtp_host="smtp.example.com",
            smtp_user="hr@example.com",
            smtp_pass="pw",
        )
        saved = {k: os.environ.pop(k, None) for k in (
            "FACEBOOK_ACCESS_TOKEN",
            "FACEBOOK_PAGE_ID",
            "LINKEDIN_ACCESS_TOKEN",
            "LINKEDIN_ORGANIZATION_ID",
        )}
        try:
            items = {c["id"]: c for c in _connectors(settings)}
            self.assertTrue(items["telegram"]["connected"])
            self.assertTrue(items["email"]["connected"])
            self.assertIn("hr@example.com", items["email"]["account"])
            self.assertFalse(items["facebook"]["connected"])
            self.assertFalse(items["linkedin"]["connected"])
            self.assertNotIn("pw", str(items))

            os.environ["FACEBOOK_ACCESS_TOKEN"] = "fb-token"
            os.environ["FACEBOOK_PAGE_ID"] = "123"
            os.environ["LINKEDIN_ACCESS_TOKEN"] = "li-token"
            items = {c["id"]: c for c in _connectors(settings)}
            self.assertTrue(items["facebook"]["connected"])
            self.assertIn("123", items["facebook"]["account"])
            self.assertTrue(items["linkedin"]["connected"])
        finally:
            for k, v in saved.items():
                if v is None:
                    os.environ.pop(k, None)
                else:
                    os.environ[k] = v

    def test_connect_connector_saves_env(self):
        dist = self.tmp_dir / "dist"
        dist.mkdir()
        (dist / "index.html").write_text("<h1>OK</h1>", encoding="utf-8")
        env_path = self.tmp_dir / ".env"
        env_path.write_text("BOT_TOKEN=old-token\nADMIN_PASSWORD=secret\n", encoding="utf-8")
        settings = AdminSettings(
            password="secret",
            port=0,
            db_path=self.db_path,
            dist_dir=dist,
            faq_path=self.tmp_dir / "faq.md",
            env_path=env_path,
        )
        saved_fb = {k: os.environ.pop(k, None) for k in ("FACEBOOK_ACCESS_TOKEN", "FACEBOOK_PAGE_ID")}
        server = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(settings))
        port = server.server_address[1]
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        headers = {"X-Admin-Key": "secret", "Content-Type": "application/json"}
        base = f"http://127.0.0.1:{port}"

        def call(path, method="GET", body=None):
            data = json.dumps(body).encode("utf-8") if body is not None else None
            req = urllib.request.Request(f"{base}{path}", data=data, method=method, headers=headers)
            try:
                with urllib.request.urlopen(req) as resp:
                    return resp.status, json.loads(resp.read() or b"{}")
            except urllib.error.HTTPError as exc:
                payload = json.loads(exc.read() or b"{}")
                exc.close()
                return exc.code, payload

        try:
            # Required field missing
            code, err = call("/api/connectors/facebook", "POST", {"fields": {"FACEBOOK_ACCESS_TOKEN": ""}})
            self.assertEqual(code, 400)
            self.assertIn("required", err["error"])

            # Fill in credentials -> saved to .env and connector becomes connected
            code, res = call(
                "/api/connectors/facebook",
                "POST",
                {"fields": {"FACEBOOK_ACCESS_TOKEN": "fb-token", "FACEBOOK_PAGE_ID": "12345"}},
            )
            self.assertEqual(code, 200)
            by_id = {c["id"]: c for c in res["connectors"]}
            self.assertTrue(by_id["facebook"]["connected"])
            self.assertIn("12345", by_id["facebook"]["account"])
            # The token is never sent back to the browser
            self.assertNotIn("fb-token", json.dumps(res))
            text = env_path.read_text(encoding="utf-8")
            self.assertIn("FACEBOOK_ACCESS_TOKEN=fb-token", text)
            self.assertIn("FACEBOOK_PAGE_ID=12345", text)
            self.assertIn("BOT_TOKEN=old-token", text)
            self.assertIn("ADMIN_PASSWORD=secret", text)
            self.assertEqual(sorted(c["key"] for c in by_id["facebook"]["fields"]), ["FACEBOOK_ACCESS_TOKEN", "FACEBOOK_PAGE_ID"])

            # Empty optional field clears only that key; saved required token stays
            code, res = call(
                "/api/connectors/facebook",
                "POST",
                {"fields": {"FACEBOOK_ACCESS_TOKEN": "", "FACEBOOK_PAGE_ID": ""}},
            )
            self.assertEqual(code, 200)
            by_id = {c["id"]: c for c in res["connectors"]}
            self.assertTrue(by_id["facebook"]["connected"])
            text = env_path.read_text(encoding="utf-8")
            self.assertIn("FACEBOOK_ACCESS_TOKEN=fb-token", text)
            self.assertIn("FACEBOOK_PAGE_ID=\n", text)
        finally:
            server.shutdown()
            server.server_close()
            for k, v in saved_fb.items():
                if v is None:
                    os.environ.pop(k, None)
                else:
                    os.environ[k] = v

    def test_legacy_slots_schema_is_migrated(self):
        legacy_db = self.tmp_dir / "legacy_slots.db"
        raw = sqlite3.connect(legacy_db)
        try:
            raw.execute(
                "CREATE TABLE slots(id INTEGER PRIMARY KEY, at TEXT UNIQUE, chat_id INTEGER UNIQUE, reminded INTEGER DEFAULT 0)"
            )
            raw.execute("INSERT INTO slots(at) VALUES('2027-01-22 14:00')")
            raw.commit()
        finally:
            raw.close()
        init_db(legacy_db)
        with connect(legacy_db) as conn:
            conn.execute("INSERT INTO slots(at, chat_id) VALUES('2027-01-22 14:00', 1)")
            conn.execute("INSERT INTO slots(at, chat_id) VALUES('2027-01-22 14:00', 2)")
            count = conn.execute(
                "SELECT COUNT(*) FROM slots WHERE at='2027-01-22 14:00'"
            ).fetchone()[0]
        self.assertEqual(count, 3)

    def test_db_create_job_and_faq_isolation(self):
        job_a, err = create_job(
            self.db_path,
            title="Role A",
            mode="structured",
            fields={"title": "Role A", "description": "Do A"},
        )
        self.assertEqual(err, "")
        job_b, err = create_job(
            self.db_path,
            title="Role B",
            mode="structured",
            fields={"title": "Role B", "description": "Do B"},
        )
        self.assertEqual(err, "")
        self.assertEqual(len(list_jobs(self.db_path)), 2)
        update_job_faq(
            job_a["id"],
            db_path=self.db_path,
            mode="structured",
            fields={"cost": "Free"},
            items=[{"q": "Q A", "a": "A A"}],
        )
        update_job_faq(
            job_b["id"],
            db_path=self.db_path,
            mode="structured",
            fields={"cost": "Ten dollars"},
            items=[{"q": "Q B", "a": "A B"}],
        )
        jobs = {j["id"]: j for j in list_jobs(self.db_path)}
        self.assertIn("Q A", jobs[job_a["id"]]["faq_content"])
        self.assertNotIn("Q B", jobs[job_a["id"]]["faq_content"])
        self.assertIn("Q B", jobs[job_b["id"]]["faq_content"])
        self.assertNotIn("Q A", jobs[job_b["id"]]["faq_content"])


if __name__ == "__main__":
    unittest.main()
